from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QBrush, QFont
from PySide6.QtWidgets import QWidget
from uuid import uuid4

class Timeline(QWidget):
    TRACKS = [("VIDEO", "#7654bd"), ("MEMES", "#a56bd4"), ("SFX", "#348f9a"),
              ("SUBTITLES", "#bd8b42"), ("MUSIC", "#4d8d67")]
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(245)
        self.setMouseTracking(True)
        self.duration = 60.0
        self.zoom = 1.0
        self.clips = []
        self.selected = None
        self.setToolTip("Timeline preview: clip editing interactions are planned for a later release.")

    def add_clip(self, name, track=0, start=0, duration=10, asset_path=None):
        if not 0 <= track < len(self.TRACKS):
            raise ValueError("Invalid timeline track")
        self.clips.append({"id": str(uuid4()), "name": name, "asset_path": asset_path, "track": track, "start": start, "duration": duration})
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#101116"))
        left, top, labelw, rowh = 92, 35, 86, 37
        p.setPen(QPen(QColor("#343642"), 1))
        for sec in range(0, int(self.duration)+1, 5):
            x = left + sec * 8 * self.zoom
            p.drawLine(int(x), top-16, int(x), self.height()-8)
            p.setPen(QColor("#9698a5"))
            p.drawText(int(x+3), 17, f"{sec//60:02d}:{sec%60:02d}")
            p.setPen(QPen(QColor("#343642"), 1))
        for i, (name, color) in enumerate(self.TRACKS):
            y = top + i*rowh
            p.fillRect(0, y, labelw, rowh-3, QColor("#1b1d26"))
            p.setPen(QColor("#bfc0ca"))
            p.drawText(10, y+22, name)
            p.setPen(QPen(QColor("#292c37"), 1))
            p.drawLine(labelw, y+rowh-3, self.width(), y+rowh-3)
        for c in self.clips:
            x = left + c["start"]*8*self.zoom
            y = top + c["track"]*rowh + 4
            w = max(35, c["duration"]*8*self.zoom)
            color = QColor(self.TRACKS[c["track"]][1])
            p.setPen(QPen(color.lighter(135), 1))
            p.setBrush(QBrush(color))
            p.drawRoundedRect(QRectF(x,y,w,rowh-11),4,4)
            p.setPen(QColor("#ffffff"))
            p.setFont(QFont("Segoe UI", 8))
            p.drawText(QRectF(x+6,y,w-12,rowh-11), Qt.AlignmentFlag.AlignVCenter|Qt.AlignmentFlag.AlignLeft, c["name"])
        p.end()
