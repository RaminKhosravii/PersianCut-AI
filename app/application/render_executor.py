"""Application-level orchestration for safe FFmpeg renders.

The executor connects a validated RenderPlan to the filter-graph builder,
FFmpegRunner, and FFprobeAdapter. It writes to a temporary file in the target
directory, validates the result, and publishes it without overwriting an
existing destination.
"""
from dataclasses import dataclass
from fractions import Fraction
import os
from pathlib import Path
import tempfile
import threading
import time
from typing import Callable
from urllib.parse import unquote, urlsplit
from urllib.request import url2pathname

from app.application.render_plan import RenderPlan
from app.domain.errors import UnsupportedOperationError, ValidationError
from app.engine.ffmpeg.discovery import FFmpegBinaries
from app.engine.ffmpeg.filter_graph import FFmpegFilterGraphBuilder
from app.engine.ffmpeg.probe import FFprobeAdapter, MediaInfo
from app.engine.ffmpeg.runner import FFmpegRunner, RenderProgress


@dataclass(frozen=True, slots=True)
class RenderExecutionResult:
    """Details about a successfully rendered and validated output."""

    output_path: str
    duration_seconds: str
    size_bytes: int
    elapsed_seconds: float
    command: tuple[str, ...]
    warnings: tuple[str, ...]


def _local_input_path(uri: str) -> Path:
    """Resolve a local path or file URI; reject remote schemes explicitly."""
    parsed = urlsplit(uri)
    if parsed.scheme.lower() == "file":
        raw_path = url2pathname(unquote(parsed.path))
        if parsed.netloc and parsed.netloc.lower() != "localhost":
            raw_path = f"//{parsed.netloc}{raw_path}"
        path = Path(raw_path)
    elif len(parsed.scheme) == 1 and len(uri) > 2 and uri[1] == ":":
        # urlsplit interprets a Windows drive letter as a URI scheme.
        path = Path(uri)
    elif parsed.scheme:
        raise UnsupportedOperationError(
            f"Remote media URI schemes are not supported by the local renderer: {parsed.scheme}"
        )
    else:
        path = Path(uri)
    try:
        resolved = path.expanduser().resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise FileNotFoundError(f"Render input does not exist: {uri}") from exc
    if not resolved.is_file():
        raise FileNotFoundError(f"Render input is not a file: {resolved}")
    return resolved


class RenderExecutor:
    """Execute and validate a RenderPlan without touching existing user files.

    The output directory must already exist. Publication uses an atomic
    same-volume hard link, which fails if the destination already exists.
    """

    def __init__(
        self,
        *,
        runner: FFmpegRunner | None = None,
        probe: FFprobeAdapter | None = None,
        graph_builder: FFmpegFilterGraphBuilder | None = None,
        binaries: FFmpegBinaries | None = None,
    ) -> None:
        if binaries is not None and (runner is not None or probe is not None):
            raise ValueError("Pass binaries or injected runner/probe adapters, not both")
        self._runner = runner or FFmpegRunner(binaries)
        self._probe = probe or FFprobeAdapter(binaries)
        self._graph_builder = graph_builder or FFmpegFilterGraphBuilder()

    def execute(
        self,
        plan: RenderPlan,
        output_path: str | Path,
        *,
        cancel_event: threading.Event | None = None,
        progress_callback: Callable[[RenderProgress], None] | None = None,
        log_callback: Callable[[str], None] | None = None,
    ) -> RenderExecutionResult:
        """Render to output_path; an existing destination is never replaced."""
        if not isinstance(plan, RenderPlan):
            raise TypeError("plan must be a RenderPlan")
        if plan.duration_frames <= 0:
            raise ValidationError("Cannot render an empty timeline")

        destination = Path(output_path).expanduser().resolve()
        if not destination.suffix:
            raise ValidationError("Output path must include a container extension")
        if not destination.parent.is_dir():
            raise FileNotFoundError(f"Output directory does not exist: {destination.parent}")
        if destination.exists():
            raise FileExistsError(f"Output already exists: {destination}")

        graph = self._graph_builder.build(plan)
        if not graph.filter_complex or (
            graph.video_output_label is None and graph.audio_output_label is None
        ):
            raise UnsupportedOperationError("Render plan produced no output streams")

        input_paths = [_local_input_path(item.uri) for item in plan.inputs]
        arguments: list[str] = ["-nostdin"]
        for path in input_paths:
            arguments.extend(("-i", str(path)))
        arguments.extend(("-filter_complex", graph.filter_complex))
        if graph.video_output_label is not None:
            arguments.extend(("-map", f"[{graph.video_output_label}]"))
            profile = plan.profile
            arguments.extend((
                "-c:v", profile.video_codec,
                "-preset", profile.video_preset,
                "-crf", str(profile.video_crf),
                "-pix_fmt", profile.pixel_format,
            ))
        if graph.audio_output_label is not None:
            profile = plan.profile
            arguments.extend((
                "-map", f"[{graph.audio_output_label}]",
                "-c:a", profile.audio_codec,
                "-ar", str(profile.audio_sample_rate),
                "-ac", str(profile.audio_channels),
            ))
        arguments.extend(("-t", graph.duration_seconds))

        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{destination.stem}.",
            suffix=destination.suffix,
            dir=str(destination.parent),
        )
        os.close(descriptor)
        temporary_path = Path(temporary_name)
        started = time.monotonic()
        try:
            # -y is safe here: this randomly named temporary file was created
            # exclusively by this executor, never supplied by the user.
            arguments.extend(("-y", str(temporary_path)))
            run_result = self._runner.run(
                arguments,
                duration_seconds=float(Fraction(plan.duration_frames * plan.profile.frame_rate_den,
                                                plan.profile.frame_rate_num)),
                cancel_event=cancel_event,
                progress_callback=progress_callback,
                log_callback=log_callback,
            )
            if not temporary_path.is_file() or temporary_path.stat().st_size <= 0:
                raise RuntimeError("FFmpeg completed without producing a non-empty output file")

            media_info = self._probe.probe(temporary_path)
            self._validate_output(plan, graph.video_output_label is not None,
                                  graph.audio_output_label is not None, media_info)

            size_bytes = temporary_path.stat().st_size
            # os.link is atomic and refuses to replace an existing destination.
            # Both files are in the same directory, so they are on one volume.
            os.link(temporary_path, destination)
            temporary_path.unlink()
            return RenderExecutionResult(
                output_path=str(destination),
                duration_seconds=graph.duration_seconds,
                size_bytes=size_bytes,
                elapsed_seconds=time.monotonic() - started,
                command=tuple(run_result.command),
                warnings=plan.warnings,
            )
        finally:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                # Preserve the primary render/validation exception. A stale
                # uniquely named temp file can be removed by normal cleanup.
                pass

    @staticmethod
    def _validate_output(
        plan: RenderPlan,
        expects_video: bool,
        expects_audio: bool,
        media_info: MediaInfo,
    ) -> None:
        """Fail closed if FFprobe does not confirm the requested streams/profile."""
        stream_kinds = {stream.kind for stream in media_info.streams}
        if expects_video and "video" not in stream_kinds:
            raise RuntimeError("Rendered output is missing its video stream")
        if expects_audio and "audio" not in stream_kinds:
            raise RuntimeError("Rendered output is missing its audio stream")
        if not expects_video and "video" in stream_kinds:
            raise RuntimeError("Rendered output contains an unexpected video stream")
        if not expects_audio and "audio" in stream_kinds:
            raise RuntimeError("Rendered output contains an unexpected audio stream")

        if expects_video:
            video_stream = next(stream for stream in media_info.streams if stream.kind == "video")
            if (video_stream.width, video_stream.height) != (plan.profile.width, plan.profile.height):
                raise RuntimeError(
                    "Rendered video dimensions do not match the project profile "
                    f"({video_stream.width}x{video_stream.height} != "
                    f"{plan.profile.width}x{plan.profile.height})"
                )

        if media_info.duration_seconds is None:
            raise RuntimeError("FFprobe did not report an output duration")
        expected = Fraction(
            plan.duration_frames * plan.profile.frame_rate_den,
            plan.profile.frame_rate_num,
        )
        tolerance = max(
            Fraction(2 * plan.profile.frame_rate_den, plan.profile.frame_rate_num),
            Fraction(1, 10),
        )
        if abs(media_info.duration_seconds - expected) > tolerance:
            raise RuntimeError(
                "Rendered duration is outside the allowed tolerance "
                f"({float(media_info.duration_seconds):.3f}s vs {float(expected):.3f}s)"
            )
