from __future__ import annotations
import time, re, shutil, subprocess
from dataclasses import dataclass
from typing import Callable, Optional

@dataclass
class Task:
    name: str
    status: str = "Queued"
    progress: float = 0.0
    started: float = 0.0
    elapsed: float = 0.0
    detail: str = ""
    error: str = ""

class ProcessRunner:
    """Runs external commands and parses FFmpeg progress output."""
    def __init__(self, on_update: Callable[[Task], None], on_log: Callable[[str], None]):
        self.on_update, self.on_log = on_update, on_log
        self.proc: Optional[subprocess.Popen] = None
        self.task: Optional[Task] = None
        self.cancel_requested = False

    @staticmethod
    def ffmpeg_path():
        return shutil.which("ffmpeg")

    def run(self, name: str, command: list[str], duration: float = 0.0):
        if self.proc and self.proc.poll() is None:
            raise RuntimeError("Another process is already running.")
        self.task = Task(name=name, status="Running", started=time.time())
        self.cancel_requested = False
        self.on_update(self.task)
        self.on_log("$ " + subprocess.list2cmdline(command))
        try:
            self.proc = subprocess.Popen(command, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                errors="replace", bufsize=1)
            for line in self.proc.stdout:
                line = line.rstrip()
                if line:
                    self.task.detail = line
                                        m = re.search("out_time_ms=([0-9]+)", line)
                    if m and duration > 0:
                        self.task.progress = min(99.0, int(m.group(1))/1_000_000/duration*100)
                    if line.startswith("progress=") and line.endswith("end"):
                        self.task.progress = 100.0
                    self.on_log(line)
                    self.task.elapsed = time.time() - self.task.started
                    self.on_update(self.task)
                if self.cancel_requested:
                    self.proc.terminate()
                    break
            code = self.proc.wait()
            self.task.elapsed = time.time() - self.task.started
            if self.cancel_requested:
                self.task.status = "Cancelled"
            elif code == 0:
                self.task.status, self.task.progress = "Completed", 100.0
            else:
                self.task.status, self.task.error = "Failed", f"Process exited with code {code}"
            self.on_update(self.task)
            return code
        except Exception as exc:
            self.task.status, self.task.error = "Failed", str(exc)
            self.on_update(self.task)
            self.on_log(f"ERROR: {exc}")
            raise

    def cancel(self):
        self.cancel_requested = True
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
