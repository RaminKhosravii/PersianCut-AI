"""Deterministic FFmpeg filter-graph compilation for the current RenderPlan MVP.

This adapter builds filter_complex only. Input opening, output policy, codec
selection, execution, and post-render validation remain orchestration duties.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext
from fractions import Fraction
import re

from app.application.render_plan import RenderClip, RenderLayer, RenderPlan
from app.domain.errors import UnsupportedOperationError, ValidationError
from app.domain.media import AssetKind
from app.domain.timeline import TrackKind


@dataclass(frozen=True, slots=True)
class FilterGraph:
    """Compiled filter graph and the output labels to map in FFmpeg."""

    filter_complex: str
    video_output_label: str | None
    audio_output_label: str | None
    duration_seconds: str


def _seconds(frames: int, fps_num: int, fps_den: int) -> str:
    value = Fraction(frames * fps_den, fps_num)
    with localcontext() as context:
        context.prec = 28
        decimal_value = Decimal(value.numerator) / Decimal(value.denominator)
        rounded = decimal_value.quantize(Decimal("0.000000001"), rounding=ROUND_HALF_UP)
    return format(rounded, "f").rstrip("0").rstrip(".") or "0"


def _sample_count(frames: int, fps_num: int, fps_den: int, sample_rate: int) -> int:
    value = Fraction(frames * fps_den * sample_rate, fps_num)
    quotient, remainder = divmod(value.numerator, value.denominator)
    return quotient + (1 if 2 * remainder >= value.denominator else 0)


def _channel_layout(channels: int) -> str:
    if channels == 1:
        return "mono"
    if channels == 2:
        return "stereo"
    raise UnsupportedOperationError(
        "Only mono and stereo audio layouts are supported by this filter graph MVP"
    )


def _ordered_clips(layers: tuple[RenderLayer, ...], *, kind: TrackKind):
    for layer in sorted(layers, key=lambda item: (item.track_order, item.track_id)):
        if layer.kind is not kind and not (
            kind is TrackKind.VIDEO and layer.kind is TrackKind.OVERLAY
        ):
            raise ValidationError(f"Unexpected layer kind in {kind.value} group")
        if layer.hidden or (kind is TrackKind.AUDIO and layer.muted):
            continue
        for clip in sorted(layer.clips, key=lambda item: (item.start_frame, item.clip_id)):
            yield layer, clip


class FFmpegFilterGraphBuilder:
    """Compile supported video/audio clips into a deterministic filter graph.

    MVP constraints are explicit: still-image looping, subtitles, clip opacity,
    transitions, playback-rate changes, and per-clip audio gain are unsupported.
    """

    def build(self, plan: RenderPlan) -> FilterGraph:
        if not isinstance(plan, RenderPlan):
            raise TypeError("plan must be a RenderPlan")

        fps_num = plan.profile.frame_rate_num
        fps_den = plan.profile.frame_rate_den
        fps = f"{fps_num}/{fps_den}"
        duration = _seconds(plan.duration_frames, fps_num, fps_den)
        if plan.duration_frames == 0:
            return FilterGraph("", None, None, "0")

        pixel_format = plan.profile.pixel_format
        if not re.fullmatch(r"[A-Za-z0-9_]+", pixel_format):
            raise ValidationError("Unsupported pixel format token")

        inputs = {item.asset_id: index for index, item in enumerate(plan.inputs)}
        input_by_id = {item.asset_id: item for item in plan.inputs}
        video_clips = list(_ordered_clips(plan.video_layers, kind=TrackKind.VIDEO))
        audio_clips = list(_ordered_clips(plan.audio_layers, kind=TrackKind.AUDIO))

        for _layer, clip in video_clips:
            source = input_by_id[clip.asset_id]
            if source.kind is AssetKind.IMAGE:
                raise UnsupportedOperationError(
                    "Still-image inputs require input-loop orchestration and are not supported by this graph builder"
                )
            if source.kind is not AssetKind.VIDEO:
                raise ValidationError("Video clips must reference video inputs")
        for _layer, clip in audio_clips:
            source = input_by_id[clip.asset_id]
            if source.kind is not AssetKind.AUDIO and not (
                source.kind is AssetKind.VIDEO and source.audio_codec is not None
            ):
                raise ValidationError(
                    "Audio clips require an audio input or a video input with an audio stream"
                )

        video_counts: dict[str, int] = {}
        audio_counts: dict[str, int] = {}
        for _layer, clip in video_clips:
            video_counts[clip.asset_id] = video_counts.get(clip.asset_id, 0) + 1
        for _layer, clip in audio_clips:
            audio_counts[clip.asset_id] = audio_counts.get(clip.asset_id, 0) + 1

        graph: list[str] = []
        video_labels: dict[str, list[str]] = {}
        audio_labels: dict[str, list[str]] = {}

        for asset_id, count in video_counts.items():
            index = inputs[asset_id]
            labels = [f"vsrc{index}_{n}" for n in range(count)]
            video_labels[asset_id] = labels
            if count == 1:
                graph.append(f"[{index}:v:0]null[{labels[0]}]")
            else:
                graph.append(
                    f"[{index}:v:0]split={count}" + "".join(f"[{label}]" for label in labels)
                )

        for asset_id, count in audio_counts.items():
            index = inputs[asset_id]
            labels = [f"asrc{index}_{n}" for n in range(count)]
            audio_labels[asset_id] = labels
            if count == 1:
                graph.append(f"[{index}:a:0]anull[{labels[0]}]")
            else:
                graph.append(
                    f"[{index}:a:0]asplit={count}" + "".join(f"[{label}]" for label in labels)
                )

        video_output = None
        if plan.video_layers:
            profile = plan.profile
            graph.append(
                f"color=c=black:s={profile.width}x{profile.height}:r={fps}:d={duration},"
                f"format=pix_fmts=rgba[vbase]"
            )
            current = "vbase"
            source_positions: dict[str, int] = {}
            for index, (_layer, clip) in enumerate(video_clips):
                # Clip frame positions use the project Timebase. Native source
                # timestamps (including VFR) need a richer source-time mapping.
                source_start = _seconds(clip.source_in_frame, fps_num, fps_den)
                clip_duration = _seconds(clip.duration_frames, fps_num, fps_den)
                start = _seconds(clip.start_frame, fps_num, fps_den)
                end = _seconds(clip.end_frame, fps_num, fps_den)
                position = source_positions.get(clip.asset_id, 0)
                source_positions[clip.asset_id] = position + 1
                source_label = video_labels[clip.asset_id][position]
                clip_label = f"vclip{index}"
                composed_label = f"vcomp{index}"
                graph.append(
                    f"[{source_label}]trim=start={source_start}:duration={clip_duration},"
                    f"setpts=PTS-STARTPTS+{start}/TB,"
                    f"scale=w={profile.width}:h={profile.height}:"
                    f"force_original_aspect_ratio=decrease,"
                    f"pad={profile.width}:{profile.height}:(ow-iw)/2:(oh-ih)/2:color=black,"
                    f"setsar=1,fps={fps},format=pix_fmts=rgba[{clip_label}]"
                )
                graph.append(
                    f"[{current}][{clip_label}]overlay=x=0:y=0:eof_action=pass:"
                    f"shortest=0:repeatlast=0:enable='between(t,{start},{end})'"
                    f"[{composed_label}]"
                )
                current = composed_label
            graph.append(
                f"[{current}]trim=duration={duration},setpts=PTS-STARTPTS,"
                f"format=pix_fmts={pixel_format}[vout]"
            )
            video_output = "vout"

        audio_output = None
        if audio_clips:
            profile = plan.profile
            channel_layout = _channel_layout(profile.audio_channels)
            source_positions: dict[str, int] = {}
            clip_labels: list[str] = []
            for index, (_layer, clip) in enumerate(audio_clips):
                # The domain model expresses source_in_frame in project frames.
                source_start = _seconds(clip.source_in_frame, fps_num, fps_den)
                clip_duration = _seconds(clip.duration_frames, fps_num, fps_den)
                delay_samples = _sample_count(
                    clip.start_frame, fps_num, fps_den, profile.audio_sample_rate
                )
                position = source_positions.get(clip.asset_id, 0)
                source_positions[clip.asset_id] = position + 1
                source_label = audio_labels[clip.asset_id][position]
                clip_label = f"aclip{index}"
                clip_labels.append(clip_label)
                graph.append(
                    f"[{source_label}]atrim=start={source_start}:duration={clip_duration},"
                    f"asetpts=PTS-STARTPTS,aresample={profile.audio_sample_rate},"
                    f"aformat=sample_rates={profile.audio_sample_rate}:"
                    f"channel_layouts={channel_layout},"
                    f"adelay=delays={delay_samples}S:all=1[{clip_label}]"
                )
            mix_inputs = "".join(f"[{label}]" for label in clip_labels)
            graph.append(
                f"{mix_inputs}amix=inputs={len(clip_labels)}:duration=longest:"
                f"dropout_transition=0:normalize=0,"
                f"atrim=duration={duration},asetpts=PTS-STARTPTS[aout]"
            )
            audio_output = "aout"

        if video_output is None and audio_output is None:
            raise UnsupportedOperationError(
                "Render plan has no visible video or audible audio streams"
            )

        return FilterGraph(";".join(graph), video_output, audio_output, duration)
