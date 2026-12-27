from __future__ import annotations
import os, shutil, json, time
from pathlib import Path
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QDockWidget, QVBoxLayout,
    QHBoxLayout, QLabel, QPushButton, QListWidget, QTreeWidget, QTreeWidgetItem, QTabWidget,
    QTextEdit, QTableWidget, QTableWidgetItem, QFileDialog, QFrame, QComboBox,
    QMessageBox, QToolBar, QHeaderView)
from .timeline import Timeline
from .processes import ProcessRunner, Task
from uuid import uuid4
from app.infrastructure.project_store import ProjectFileStore
from app.application.ui_project_bridge import project_from_timeline_state, timeline_state_from_project
from app.domain.project import ProjectProfile
from .render_worker import RenderJobWorker

STYLE = """
QMainWindow,QWidget { background:#17181f; color:#e8e7ef; font-family:'Segoe UI'; font-size:9pt; }
QDockWidget::title { background:#22232d; padding:8px; border:1px solid #343541; }
QToolBar { background:#20212a; border:0; spacing:8px; padding:6px; }
QPushButton { background:#292a36; border:1px solid #414252; border-radius:5px; padding:7px 12px; }
QPushButton:hover { background:#383247; border-color:#9669dc; }
QListWidget,QTreeWidget,QTextEdit,QTableWidget { background:#111218; border:1px solid #30313c; alternate-background-color:#191a23; }
QHeaderView::section { background:#252631; color:#c9c7d2; padding:6px; border:0; }
QTabWidget::pane { border:1px solid #353642; }
QTabBar::tab { background:#22232c; padding:8px 14px; margin-right:2px; }
QTabBar::tab:selected { background:#392b50; border-bottom:2px solid #a276e6; }
QComboBox { background:#242530; padding:6px; border:1px solid #3a3b48; }
"""

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PersianCut AI — Professional Editing Workspace")
        self.resize(1500, 920)
        self.setMinimumSize(1100, 700)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.media_files = []
        self.project_id = str(uuid4())
        self.project_store = ProjectFileStore()
        self.project_path = None
        self.runner = ProcessRunner(self.on_task_update, self.log)
        self.tasks = {}
        self.worker = None
        self._build_ui()
        self._resource_timer = QTimer(self)
        self._resource_timer.timeout.connect(self.update_resources)
        self._resource_timer.start(1500)
        self.statusBar().showMessage("آماده | موتور تدوین پس از شناسایی FFmpeg فعال می‌شود")

    def _build_ui(self):
        bar = QToolBar("Main")
        self.addToolBar(bar)
        for label, slot in [("پروژه جدید", self.new_project), ("باز کردن پروژه", self.open_project),
                            ("افزودن رسانه", self.import_media), ("ذخیره پروژه", self.save_project), ("تحلیل رسانه", self.analyze_media),
                            ("خروجی گرفتن", self.export_dialog)]:
            action = QAction(label, self)
            action.triggered.connect(slot)
            bar.addAction(action)
        bar.addSeparator()
        self.profile = QComboBox()
        self.profile.addItems(["Professional Gaming / Balanced", "Cinematic", "Fast & Lightweight"])
        bar.addWidget(QLabel("  پروفایل: "))
        bar.addWidget(self.profile)

        self.media = QTreeWidget()
        self.media.setHeaderLabels(["نام رسانه", "نوع"])
        self.media.setColumnWidth(0, 220)
        self._dock("رسانه و پروژه", self.media, Qt.DockWidgetArea.LeftDockWidgetArea)

        center = QWidget()
        cv = QVBoxLayout(center)
        cv.setContentsMargins(4, 4, 4, 4)
        preview = QFrame()
        preview.setObjectName("preview")
        preview.setStyleSheet("QFrame#preview{background:#08090d;border:1px solid #343541;border-radius:5px;}")
        pv = QVBoxLayout(preview)
        pv.addStretch()
        self.preview_label = QLabel("PERSIANCUT AI\n\nبرای شروع، فایل ویدیویی را وارد کن")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setStyleSheet("color:#8f8d9c;font-size:18pt;font-weight:600;")
        pv.addWidget(self.preview_label)
        pv.addStretch()
        controls = QHBoxLayout()
        for label in ["⏮", "▶", "Ⅱ", "⏭", "00:00:00:00"]:
            button = QPushButton(label)
            button.setMaximumWidth(90)
            controls.addWidget(button)
        controls.addStretch()
        controls.addWidget(QLabel("Program Monitor"))
        cv.addWidget(preview, 5)
        cv.addLayout(controls)
        self.timeline = Timeline()
        cv.addWidget(self.timeline, 2)
        self.setCentralWidget(center)

        inspector = QTabWidget()
        general = QWidget()
        gl = QVBoxLayout(general)
        gl.addWidget(QLabel("تنظیمات کلیپ انتخاب‌شده"))
        for label, values in [("سرعت", ["100%", "75%", "50%", "125%", "150%"]),
                              ("ترکیب", ["Normal", "Screen", "Multiply"]),
                              ("کیفیت پیش‌نمایش", ["1/4", "1/2", "Full"])]:
            gl.addWidget(QLabel(label))
            combo = QComboBox()
            combo.addItems(values)
            gl.addWidget(combo)
        gl.addStretch()
        effects = QListWidget()
        effects.addItems(["Color Correction", "Transform", "Fade In / Out", "Sharpen", "Blur", "Audio Gain"])
        inspector.addTab(general, "اصلی")
        inspector.addTab(effects, "افکت‌ها")
        self._dock("کنترل‌ها و افکت‌ها", inspector, Qt.DockWidgetArea.RightDockWidgetArea)

        self.process_table = QTableWidget(0, 6)
        self.process_table.setHorizontalHeaderLabels(["مرحله", "وضعیت", "پیشرفت", "زمان", "جزئیات", "خطا"])
        self.process_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.logs = QTextEdit()
        self.logs.setReadOnly(True)
        self.logs.setMaximumHeight(125)
        process_panel = QWidget()
        pl = QVBoxLayout(process_panel)
        pl.setContentsMargins(4, 4, 4, 4)
        pl.addWidget(self.process_table)
        log_head = QHBoxLayout()
        log_head.addWidget(QLabel("گزارش زنده"))
        log_head.addStretch()
        cancel = QPushButton("توقف پردازش جاری")
        cancel.clicked.connect(self.cancel_active_process)
        log_head.addWidget(cancel)
        pl.addLayout(log_head)
        pl.addWidget(self.logs)
        self._dock("مرکز پردازش — Process Center", process_panel, Qt.DockWidgetArea.BottomDockWidgetArea)
        self.resource_label = QLabel("CPU: -- | RAM: -- | FFmpeg: بررسی...")
        self.statusBar().addPermanentWidget(self.resource_label)

    def _dock(self, title, widget, area):
        dock = QDockWidget(title, self)
        dock.setWidget(widget)
        dock.setAllowedAreas(Qt.DockWidgetArea.AllDockWidgetAreas)
        self.addDockWidget(area, dock)
        return dock

    def log(self, message):
        self.logs.append(f"[{time.strftime('%H:%M:%S')}] {message}")

    def on_task_update(self, task: Task):
        key = task.name
        if key not in self.tasks:
            row = self.process_table.rowCount()
            self.process_table.insertRow(row)
            self.tasks[key] = row
        row = self.tasks[key]
        values = [task.name, task.status, f"{task.progress:.1f}%",
                  f"{task.elapsed:.1f}s", task.detail, task.error]
        for col, value in enumerate(values):
            self.process_table.setItem(row, col, QTableWidgetItem(str(value)))

    def cancel_active_process(self):
        if self.worker is None:
            return
        cancel = getattr(self.worker, "cancel", None)
        if callable(cancel):
            cancel()
            self.log("Cancellation requested.")
        else:
            active = getattr(self.worker, "runner", None)
            if active is not None:
                active.cancel()
            else:
                self.runner.cancel()

    def update_resources(self):
        try:
            import psutil
            cpu = psutil.cpu_percent()
            mem = psutil.virtual_memory()
            self.resource_label.setText(
                f"CPU: {cpu:.0f}% | RAM: {mem.percent:.0f}% ({mem.used/1024**3:.1f} GB) | "
                f"FFmpeg: {'OK' if shutil.which('ffmpeg') else 'Missing'}"
            )
        except Exception:
            self.resource_label.setText(
                f"FFmpeg: {'OK' if shutil.which('ffmpeg') else 'Missing'} | psutil نصب نیست"
            )

    def import_media(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "افزودن فایل رسانه", str(Path.home()),
            "Media (*.mp4 *.mkv *.mov *.avi *.webm *.m4v *.mp3 *.wav *.m4a *.aac *.flac *.ogg *.png *.jpg *.jpeg *.webp *.bmp);;All files (*.*)"
        )
        for path in paths:
            if path not in self.media_files:
                self.media_files.append(path)
                item = QTreeWidgetItem([Path(path).name, Path(path).suffix.upper().lstrip(".")])
                item.setData(0, Qt.ItemDataRole.UserRole, path)
                self.media.addTopLevelItem(item)
                suffix = Path(path).suffix.lower()
                track_index = 2 if suffix in {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"} else (
                    1 if suffix in {".png", ".jpg", ".jpeg", ".webp", ".bmp"} else 0
                )
                self.timeline.add_clip(Path(path).stem[:20], track_index, 0, 12, path)
                self.log(f"Imported: {path}")
        if paths:
            self.preview_label.setText(Path(paths[0]).name + "\n\nPreview playback integration is pending.")

    def new_project(self):
        self.media.clear()
        self.media_files.clear()
        self.timeline.clips.clear()
        self.timeline.update()
        self.project_id = str(uuid4())
        self.project_path = None
        self.log("New project created.")

    def save_project(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "ذخیره پروژه", self.project_path or str(Path.home() / "Untitled.pcut"),
            "PersianCut Project (*.pcut)"
        )
        if not path:
            return
        if not Path(path).suffix:
            path += ".pcut"
        try:
            project = project_from_timeline_state(
                name=Path(path).stem, media_paths=self.media_files,
                clips=self.timeline.clips, project_id=self.project_id,
            )
            saved_path = self.project_store.save(project, path)
            self.project_id = project.id
            self.project_path = str(saved_path)
            self.log(f"Project saved atomically: {saved_path}")
            self.statusBar().showMessage(f"پروژه ذخیره شد: {saved_path}", 5000)
        except (ValueError, OSError) as exc:
            QMessageBox.critical(self, "خطا در ذخیره پروژه", str(exc))

    def open_project(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "باز کردن پروژه", str(Path.home()),
            "PersianCut Project (*.pcut *.json)"
        )
        if not path:
            return
        try:
            project = self.project_store.load(path)
            media_paths, clips = timeline_state_from_project(project)
            self.media.clear()
            self.timeline.clips = clips
            self.media_files = media_paths
            for media_path in media_paths:
                suffix = Path(media_path).suffix.upper().lstrip(".")
                item = QTreeWidgetItem([Path(media_path).name, suffix])
                item.setData(0, Qt.ItemDataRole.UserRole, media_path)
                self.media.addTopLevelItem(item)
            self.project_id = project.id
            self.project_path = str(Path(path).resolve())
            self.timeline.update()
            self.preview_label.setText(
                f"{project.name}\\n\\nپروژه بارگذاری شد؛ برای پیش‌نمایش باید موتور پخش متصل شود."
            )
            self.log(f"Project loaded: {self.project_path}")
            self.statusBar().showMessage(f"پروژه بارگذاری شد: {self.project_path}", 5000)
        except (ValueError, OSError) as exc:
            QMessageBox.critical(self, "خطا در باز کردن پروژه", str(exc))

    def analyze_media(self):
        if not self.media_files:
            QMessageBox.information(self, "رسانه‌ای وجود ندارد", "ابتدا یک ویدیو وارد کن.")
            return
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            QMessageBox.warning(self, "FFmpeg پیدا نشد", "برای تحلیل و رندر باید FFmpeg نصب یا همراه برنامه بسته‌بندی شود.")
            return
        source = self.media_files[0]
        command = [ffmpeg, "-hide_banner", "-i", source, "-progress", "pipe:1", "-f", "null", "-"]
        self.log("Decode-check task queued. Full scene/audio analysis is not connected.")
        from PySide6.QtCore import QThread, Signal
        class Worker(QThread):
            updated = Signal(object)
            logged = Signal(str)
            def run(worker):
                worker.runner = ProcessRunner(worker.updated.emit, worker.logged.emit)
                worker.runner.run("Media Probe / Decode Check", command, 0)
        self.worker = Worker()
        self.worker.updated.connect(self.on_task_update)
        self.worker.logged.connect(self.log)
        self.worker.start()

    def export_dialog(self):
        if self.worker is not None and self.worker.isRunning():
            QMessageBox.information(self, "رندر فعال است", "تا پایان یا توقف رندر فعلی، خروجی جدیدی شروع نمی‌شود.")
            return
        if not self.media_files or not self.timeline.clips:
            QMessageBox.information(self, "خروجی", "ابتدا رسانه را وارد تایم‌لاین کن.")
            return

        destination, selected_filter = QFileDialog.getSaveFileName(
            self, "خروجی ویدیو", str(Path.home() / "PersianCut_Output.mkv"),
            "Matroska (*.mkv);;MP4 (*.mp4)"
        )
        if not destination:
            return
        destination_path = Path(destination).expanduser()
        if not destination_path.suffix:
            destination_path = destination_path.with_suffix(
                ".mp4" if "MP4" in selected_filter else ".mkv"
            )
        if destination_path.suffix.lower() not in {".mkv", ".mp4"}:
            QMessageBox.warning(self, "فرمت نامعتبر", "در نسخه فعلی فقط خروجی MKV و MP4 پشتیبانی می‌شود.")
            return
        if destination_path.exists():
            QMessageBox.warning(self, "فایل موجود است", "برای جلوگیری از بازنویسی، مسیر خروجی دیگری انتخاب کن.")
            return

        selected_profile = self.profile.currentText()
        if selected_profile == "Cinematic":
            profile = ProjectProfile(video_crf=18, video_preset="medium")
        elif selected_profile == "Fast & Lightweight":
            profile = ProjectProfile(
                width=1280, height=720, video_crf=24, video_preset="ultrafast"
            )
        else:
            profile = ProjectProfile(video_crf=22, video_preset="veryfast")

        try:
            project = project_from_timeline_state(
                name=Path(self.project_path).stem if self.project_path else "Untitled",
                media_paths=self.media_files,
                clips=self.timeline.clips,
                project_id=self.project_id,
                profile=profile,
            )
        except (ValueError, OSError) as exc:
            QMessageBox.critical(self, "پروژه قابل رندر نیست", str(exc))
            return

        self._render_started_at = time.monotonic()
        self._render_task_name = "Render Export"
        self.log(f"Render queued: {destination_path}")
        self.statusBar().showMessage("در حال آماده‌سازی رسانه‌ها برای رندر...")
        self.worker = RenderJobWorker(project, str(destination_path), self)
        self.worker.progress.connect(self.on_render_progress)
        self.worker.log_message.connect(self.log)
        self.worker.succeeded.connect(self.on_render_completed)
        self.worker.failed.connect(self.on_render_failed)
        self.worker.finished.connect(self.on_render_worker_finished)
        self.worker.start()

    def on_render_progress(self, progress):
        from app.engine.ffmpeg.runner import RenderProgress
        if not isinstance(progress, RenderProgress):
            return
        percent = (progress.percent or 0.0) * 100.0
        elapsed = time.monotonic() - getattr(self, "_render_started_at", time.monotonic())
        detail = f"{progress.out_time_seconds or 0:.1f}s | speed {progress.speed or '—'}"
        self.on_task_update(Task(
            name=getattr(self, "_render_task_name", "Render Export"),
            status="Running",
            progress=percent,
            started=getattr(self, "_render_started_at", time.monotonic()),
            elapsed=elapsed,
            detail=detail,
        ))

    def on_render_completed(self, result):
        elapsed = time.monotonic() - getattr(self, "_render_started_at", time.monotonic())
        self.on_task_update(Task(
            name=getattr(self, "_render_task_name", "Render Export"),
            status="Completed",
            progress=100.0,
            started=getattr(self, "_render_started_at", time.monotonic()),
            elapsed=elapsed,
            detail=f"{result.size_bytes / (1024 * 1024):.1f} MB",
        ))
        self.log(f"Render completed: {result.output_path}")
        self.statusBar().showMessage(f"خروجی آماده شد: {result.output_path}", 10000)
        QMessageBox.information(
            self, "رندر موفق",
            f"فایل خروجی با موفقیت ساخته شد.\n\n{result.output_path}\n"
            f"حجم: {result.size_bytes / (1024 * 1024):.1f} MB"
        )

    def on_render_failed(self, message):
        elapsed = time.monotonic() - getattr(self, "_render_started_at", time.monotonic())
        cancelled = "cancel" in message.lower() or "cancel" in message
        self.on_task_update(Task(
            name=getattr(self, "_render_task_name", "Render Export"),
            status="Cancelled" if cancelled else "Failed",
            progress=0.0,
            started=getattr(self, "_render_started_at", time.monotonic()),
            elapsed=elapsed,
            detail="",
            error=message,
        ))
        self.log(f"Render {'cancelled' if cancelled else 'failed'}: {message}")
        self.statusBar().showMessage("رندر متوقف شد" if cancelled else "رندر با خطا مواجه شد", 8000)
        if not cancelled:
            QMessageBox.critical(self, "خطا در رندر", message)

    def on_render_worker_finished(self):
        worker = self.sender()
        if worker is self.worker:
            self.worker = None

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            QMessageBox.warning(self, "پردازش فعال", "ابتدا پردازش جاری را متوقف کن.")
            event.ignore()
        else:
            event.accept()

def main():
    app = QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    window = MainWindow()
    window.show()
    app.exec()
