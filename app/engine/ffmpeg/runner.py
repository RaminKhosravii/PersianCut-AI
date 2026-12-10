"""Safe FFmpeg process runner with progress parsing and cooperative cancellation."""
from dataclasses import dataclass
import queue
import subprocess
import threading
import time
from typing import Callable, Sequence
from .discovery import FFmpegBinaries, discover_ffmpeg


@dataclass(frozen=True, slots=True)
class RenderProgress:
    out_time_seconds: float | None
    percent: float | None
    speed: str | None
    stage: str = "rendering"


@dataclass(frozen=True, slots=True)
class RenderResult:
    return_code: int
    command: tuple[str, ...]
    elapsed_seconds: float
    cancelled: bool
    log_tail: tuple[str, ...]


class RenderCancelled(RuntimeError):
    """Raised after the child process has been stopped on cancellation."""


class FFmpegRunner:
    def __init__(self, binaries: FFmpegBinaries | None = None, *, terminate_timeout: float = 5.0, log_lines: int = 250) -> None:
        if terminate_timeout <= 0 or log_lines <= 0:
            raise ValueError("terminate_timeout and log_lines must be positive")
        self._binaries = binaries or discover_ffmpeg()
        self._terminate_timeout = terminate_timeout
        self._log_limit = log_lines

    def run(
        self,
        arguments: Sequence[str],
        *,
        duration_seconds: float | None = None,
        cancel_event: threading.Event | None = None,
        progress_callback: Callable[[RenderProgress], None] | None = None,
        log_callback: Callable[[str], None] | None = None,
    ) -> RenderResult:
        """Run FFmpeg with argv (never shell=True).

        The caller owns output-path policy and must validate the resulting file.
        This low-level runner never deletes or replaces user files.
        """
        if not arguments:
            raise ValueError("FFmpeg arguments cannot be empty")
        args = [str(value) for value in arguments]
        if any("\x00" in value for value in args):
            raise ValueError("NUL byte in FFmpeg argument")
        if duration_seconds is not None and duration_seconds <= 0:
            raise ValueError("duration_seconds must be positive when provided")

        command = [self._binaries.ffmpeg, "-hide_banner", "-nostats", "-progress", "pipe:1", *args]
        started = time.monotonic()
        logs: list[str] = []
        events: queue.Queue[tuple[str, str | None]] = queue.Queue()
        process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            encoding="utf-8", errors="replace", bufsize=1, shell=False,
        )

        def read_stream(stream, kind: str) -> None:
            try:
                for line in iter(stream.readline, ""):
                    events.put((kind, line.rstrip("\r\n")))
            finally:
                events.put((kind + "_done", None))
                stream.close()

        threads = [
            threading.Thread(target=read_stream, args=(process.stdout, "progress"), daemon=True),
            threading.Thread(target=read_stream, args=(process.stderr, "log"), daemon=True),
        ]
        for thread in threads:
            thread.start()

        progress_values: dict[str, str] = {}
        done_streams = 0
        cancelled = False
        try:
            while process.poll() is None or done_streams < 2:
                if cancel_event is not None and cancel_event.is_set() and process.poll() is None:
                    cancelled = True
                    process.terminate()
                    try:
                        process.wait(timeout=self._terminate_timeout)
                    except subprocess.TimeoutExpired:
                        process.kill()
                try:
                    kind, line = events.get(timeout=0.1)
                except queue.Empty:
                    continue
                if kind.endswith("_done"):
                    done_streams += 1
                    continue
                if line is None:
                    continue
                if kind == "log":
                    logs.append(line)
                    if len(logs) > self._log_limit:
                        del logs[:-self._log_limit]
                    if log_callback:
                        log_callback(line)
                    continue
                if "=" not in line:
                    continue
                key, value = line.split("=", 1)
                progress_values[key] = value
                if key == "progress":
                    raw_time = progress_values.get("out_time_us") or progress_values.get("out_time_ms")
                    out_time = int(raw_time) / 1_000_000 if raw_time and raw_time.isdigit() else None
                    percent = (
                        min(1.0, max(0.0, out_time / duration_seconds))
                        if out_time is not None and duration_seconds is not None
                        else None
                    )
                    if progress_callback:
                        progress_callback(RenderProgress(out_time, percent, progress_values.get("speed")))
                    progress_values.clear()
            return_code = process.wait()
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            for thread in threads:
                thread.join(timeout=1.0)

        result = RenderResult(return_code, tuple(command), time.monotonic() - started, cancelled, tuple(logs))
        if cancelled:
            raise RenderCancelled("FFmpeg operation was cancelled")
        if return_code != 0:
            detail = "\n".join(logs[-30:])
            raise RuntimeError(f"FFmpeg exited with code {return_code}.\n{detail}")
        return result
