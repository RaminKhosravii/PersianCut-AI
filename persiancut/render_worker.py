"""Qt worker for non-blocking, cancellable render jobs."""
import threading

from PySide6.QtCore import QThread, Signal

from app.application.render_executor import RenderExecutor, RenderExecutionResult
from app.application.render_service import prepare_render_plan
from app.domain.project import Project
from app.engine.ffmpeg.discovery import discover_ffmpeg
from app.engine.ffmpeg.probe import FFprobeAdapter


class RenderJobWorker(QThread):
    progress = Signal(object)
    log_message = Signal(str)
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, project: Project, output_path: str, parent=None):
        super().__init__(parent)
        self._project = project
        self._output_path = output_path
        self._cancel_event = threading.Event()

    def cancel(self) -> None:
        """Request cooperative cancellation of the active FFmpeg process."""
        self._cancel_event.set()

    def run(self) -> None:
        try:
            binaries = discover_ffmpeg()
            probe = FFprobeAdapter(binaries)
            self.log_message.emit(f"FFmpeg: {binaries.ffmpeg_version}")
            self.log_message.emit("در حال بررسی رسانه‌های استفاده‌شده در تایم‌لاین...")
            plan = prepare_render_plan(self._project, probe=probe)
            for warning in plan.warnings:
                self.log_message.emit(f"هشدار: {warning}")
            if self._cancel_event.is_set():
                self.failed.emit("Render cancelled before execution.")
                return

            executor = RenderExecutor(binaries=binaries)
            result: RenderExecutionResult = executor.execute(
                plan,
                self._output_path,
                cancel_event=self._cancel_event,
                progress_callback=self.progress.emit,
                log_callback=self.log_message.emit,
            )
            self.succeeded.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc) or exc.__class__.__name__)
