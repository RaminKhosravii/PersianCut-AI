from __future__ import annotations

import queue
import re
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass
from typing import Callable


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
    """Run a child process without blocking cancellation on an idle stdout pipe."""

    _PROGRESS_PATTERN = re.compile(r"out_time_ms=(\d+)")

    def __init__(
        self,
        on_update: Callable[[Task], None],
        on_log: Callable[[str], None],
        *,
        terminate_timeout: float = 2.0,
        log_lines: int = 500,
    ):
        if terminate_timeout <= 0 or log_lines <= 0:
            raise ValueError("terminate_timeout and log_lines must be positive")
        self.on_update = on_update
        self.on_log = on_log
        self.proc: subprocess.Popen[str] | None = None
        self.task: Task | None = None
        self._cancel_event = threading.Event()
        self._terminate_timeout = terminate_timeout
        self._log_limit = log_lines

    @staticmethod
    def ffmpeg_path():
        return shutil.which("ffmpeg")

    def _terminate_process(self, process: subprocess.Popen[str]) -> None:
        if process.poll() is not None:
            return
        try:
            process.terminate()
        except OSError:
            if process.poll() is not None:
                return
            raise
        try:
            process.wait(timeout=self._terminate_timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    def run(self, name: str, command: list[str], duration: float = 0.0):
        if self.proc and self.proc.poll() is None:
            raise RuntimeError("Another process is already running.")
        if not isinstance(command, (list, tuple)) or not command:
            raise ValueError("command must be a non-empty argument sequence")
        argv = [str(argument) for argument in command]
        if any("\x00" in argument for argument in argv):
            raise ValueError("command arguments cannot contain NUL bytes")
        if duration < 0:
            raise ValueError("duration cannot be negative")

        self._cancel_event.clear()
        self.task = Task(name=name, status="Running", started=time.monotonic())
        self.on_update(self.task)
        self.on_log("$ " + subprocess.list2cmdline(argv))
        output: queue.Queue[str | None] = queue.Queue(maxsize=1000)
        process: subprocess.Popen[str] | None = None
        reader: threading.Thread | None = None
        log_tail: list[str] = []

        try:
            process = subprocess.Popen(
                argv,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                shell=False,
            )
            self.proc = process

            def read_output() -> None:
                try:
                    assert process is not None and process.stdout is not None
                    for line in process.stdout:
                        output.put(line.rstrip("\r\n"))
                finally:
                    output.put(None)

            reader = threading.Thread(
                target=read_output, name=f"{name}-output-reader", daemon=True
            )
            reader.start()
            output_finished = False

            while not output_finished:
                if self._cancel_event.is_set() and process.poll() is None:
                    self._terminate_process(process)
                try:
                    line = output.get(timeout=0.1)
                except queue.Empty:
                    if process.poll() is not None and reader is not None and not reader.is_alive():
                        output_finished = True
                    continue
                if line is None:
                    output_finished = True
                    continue
                if not line:
                    continue

                self.task.detail = line
                log_tail.append(line)
                if len(log_tail) > self._log_limit:
                    del log_tail[:-self._log_limit]
                match = self._PROGRESS_PATTERN.search(line)
                if match and duration > 0:
                    elapsed_media = int(match.group(1)) / 1_000_000
                    self.task.progress = min(99.0, elapsed_media / duration * 100)
                if line.startswith("progress=") and line.endswith("end"):
                    self.task.progress = 100.0
                self.on_log(line)
                self.task.elapsed = time.monotonic() - self.task.started
                self.on_update(self.task)

            code = process.wait()
            self.task.elapsed = time.monotonic() - self.task.started
            if self._cancel_event.is_set():
                self.task.status = "Cancelled"
            elif code == 0:
                self.task.status = "Completed"
                self.task.progress = 100.0
            else:
                self.task.status = "Failed"
                self.task.error = f"Process exited with code {code}"
            self.on_update(self.task)
            return code
        except Exception as exc:
            if process is not None:
                self._terminate_process(process)
            if self.task is not None:
                self.task.status = "Failed"
                self.task.error = str(exc)
                self.task.elapsed = time.monotonic() - self.task.started
                self.on_update(self.task)
            self.on_log(f"ERROR: {exc}")
            raise
        finally:
            if process is not None and process.stdout is not None:
                process.stdout.close()
            if reader is not None:
                reader.join(timeout=1.0)
            self.proc = None

    def cancel(self):
        """Request cancellation; the run loop observes it even if the child is silent."""
        self._cancel_event.set()
        # Do not wait in the caller (often the Qt UI thread). The worker loop
        # observes this event and performs terminate/kill with a bounded timeout.
