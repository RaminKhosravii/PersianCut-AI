"""FFprobe JSON adapter with typed, dependency-free result objects."""
from dataclasses import dataclass
from fractions import Fraction
import json
from pathlib import Path
import subprocess
from .discovery import FFmpegBinaries, discover_ffmpeg

@dataclass(frozen=True, slots=True)
class MediaStream:
    index: int
    kind: str
    codec: str | None
    duration_seconds: Fraction | None
    width: int | None = None
    height: int | None = None
    frame_rate: Fraction | None = None
    sample_rate: int | None = None
    channels: int | None = None
    time_base: Fraction | None = None

@dataclass(frozen=True, slots=True)
class MediaInfo:
    path: str
    format_name: str | None
    duration_seconds: Fraction | None
    size_bytes: int | None
    streams: tuple[MediaStream, ...]


def _fraction(value: object) -> Fraction | None:
    if not isinstance(value, str) or value in ("", "N/A", "0/0"): return None
    try: return Fraction(value)
    except (ValueError, ZeroDivisionError): return None

def _integer(value: object) -> int | None:
    try: return int(value) if value not in (None, "", "N/A") else None
    except (TypeError, ValueError): return None

class FFprobeAdapter:
    def __init__(self, binaries: FFmpegBinaries | None = None, *, timeout_seconds: int = 60) -> None:
        self._binaries = binaries or discover_ffmpeg()
        self._timeout = timeout_seconds

    def probe(self, path: str | Path) -> MediaInfo:
        source = Path(path).expanduser().resolve()
        if not source.is_file(): raise FileNotFoundError(f"Media file not found: {source}")
        command = [self._binaries.ffprobe, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(source)]
        completed = subprocess.run(command, capture_output=True, text=True, timeout=self._timeout, check=False, shell=False)
        if completed.returncode != 0:
            raise RuntimeError(f"FFprobe failed ({completed.returncode}): {completed.stderr.strip()[-4000:]}")
        try: payload = json.loads(completed.stdout)
        except json.JSONDecodeError as exc: raise RuntimeError("FFprobe returned invalid JSON") from exc
        fmt = payload.get("format") or {}
        streams: list[MediaStream] = []
        for item in payload.get("streams") or []:
            streams.append(MediaStream(
                index=int(item.get("index", -1)), kind=str(item.get("codec_type", "unknown")),
                codec=item.get("codec_name"), duration_seconds=_fraction(item.get("duration")),
                width=_integer(item.get("width")), height=_integer(item.get("height")),
                frame_rate=_fraction(item.get("avg_frame_rate")) or _fraction(item.get("r_frame_rate")),
                sample_rate=_integer(item.get("sample_rate")), channels=_integer(item.get("channels")),
                time_base=_fraction(item.get("time_base")),
            ))
        return MediaInfo(str(source), fmt.get("format_name"), _fraction(fmt.get("duration")),
                         _integer(fmt.get("size")) or source.stat().st_size, tuple(streams))
