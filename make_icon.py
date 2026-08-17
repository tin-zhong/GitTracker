import os
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtGui import QGuiApplication

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap


def draw_icon(size: int) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#1e2127"))
    p.drawRoundedRect(QRectF(2, 2, size - 4, size - 4), size * 0.18, size * 0.18)

    s = size / 256.0
    x0, y0 = 56 * s, 196 * s
    x1, y1 = 116 * s, 116 * s
    x2, y2 = 190 * s, 64 * s
    x3, y3 = 200 * s, 150 * s

    p.setPen(QPen(QColor("#61afef"), 6 * s))
    p.drawLine(QPointF(x0, y0), QPointF(x1, y1))
    p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
    p.drawLine(QPointF(x1, y1), QPointF(x3, y3))

    colors = ["#e06c75", "#98c379", "#e5c07b"]
    for (cx, cy), color in zip([(x0, y0), (x2, y2), (x3, y3)], colors):
        p.setBrush(QColor(color))
        p.setPen(QPen(QColor(color).darker(150), 2 * s))
        p.drawEllipse(QPointF(cx, cy), 14 * s, 14 * s)
    p.end()
    return pm


def main():
    app = QGuiApplication([])
    out = Path(__file__).resolve().parent / "assets"
    out.mkdir(exist_ok=True)
    pixmap = draw_icon(256)
    ok = pixmap.save(str(out / "icon.ico"), "ICO")
    if not ok:
        raise SystemExit("保存 ico 失败")
    print("icon written:", out / "icon.ico")


if __name__ == "__main__":
    main()
