"""Locate FFmpeg executables without modifying the user's system PATH."""
from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess

@dataclass(frozen=True, slots=True)
class FFmpegBinaries:
    ffmpeg: str
    ffprobe: str
    ffmpeg_version: str

def _version(executable: str) -> str:
    completed = subprocess.run([executable, "-version"], capture_output=True, text=True, timeout=10, check=False, shell=False)
    if completed.returncode != 0: raise RuntimeError(f"Cannot execute {executable}: {completed.stderr.strip()}")
    return completed.stdout.splitlines()[0] if completed.stdout else "unknown version"

def discover_ffmpeg(ffmpeg_path: str | None = None, ffprobe_path: str | None = None) -> FFmpegBinaries:
    """Find binaries from explicit paths or PATH; does not install FFmpeg."""
    ffmpeg = str(Path(ffmpeg_path).expanduser()) if ffmpeg_path else shutil.which("ffmpeg")
    ffprobe = str(Path(ffprobe_path).expanduser()) if ffprobe_path else shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise FileNotFoundError("FFmpeg/FFprobe not found. Install FFmpeg and add its bin folder to PATH, or pass explicit executable paths.")
    ffmpeg, ffprobe = str(Path(ffmpeg).resolve()), str(Path(ffprobe).resolve())
    return FFmpegBinaries(ffmpeg=ffmpeg, ffprobe=ffprobe, ffmpeg_version=_version(ffmpeg))
