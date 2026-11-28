"""Vector glyphs painted at runtime – no image assets, crisp on every DPI."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

from frontend.ui import palette

__all__ = ["make_app_icon", "make_badge", "make_icon", "paint_glyph"]


def _pen(color: str, width: float) -> QPen:
    pen = QPen(QColor(color))
    pen.setWidthF(width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def paint_glyph(painter: QPainter, name: str, rect: QRectF, color: str) -> None:
    """Draw a 1-colour glyph inside ``rect``."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    stroke = max(1.1, rect.width() / 11.0)
    painter.setPen(_pen(color, stroke))
    painter.setBrush(Qt.BrushStyle.NoBrush)

    w, h = rect.width(), rect.height()
    left, top = rect.left(), rect.top()
    cx, cy = rect.center().x(), rect.center().y()

    if name == "wait":
        painter.drawEllipse(rect)
        painter.drawLine(QPointF(cx, cy), QPointF(cx, top + h * 0.24))
        painter.drawLine(QPointF(cx, cy), QPointF(left + w * 0.76, cy))
    elif name == "launch":
        painter.drawRoundedRect(rect, w * 0.28, h * 0.28)
        path = QPainterPath()
        path.moveTo(cx - w * 0.12, cy - h * 0.2)
        path.lineTo(cx + w * 0.22, cy)
        path.lineTo(cx - w * 0.12, cy + h * 0.2)
        path.closeSubpath()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        painter.drawPath(path)
    elif name == "notify":
        painter.drawRoundedRect(
            QRectF(left, top + h * 0.06, w, h * 0.66), w * 0.22, h * 0.22
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        for step in (0.0, 0.26, 0.52):
            painter.drawEllipse(QPointF(left + w * (0.24 + step), top + h * 0.39), w * 0.06, w * 0.06)
    elif name == "url":
        painter.drawEllipse(rect)
        painter.drawLine(QPointF(left, cy), QPointF(rect.right(), cy))
        painter.drawEllipse(QRectF(cx - w * 0.22, top, w * 0.44, h))
    elif name == "chevron_up":
        painter.drawPolyline(
            [QPointF(cx - w * 0.3, cy + h * 0.14), QPointF(cx, cy - h * 0.18), QPointF(cx + w * 0.3, cy + h * 0.14)]
        )
    elif name == "chevron_down":
        painter.drawPolyline(
            [QPointF(cx - w * 0.3, cy - h * 0.14), QPointF(cx, cy + h * 0.18), QPointF(cx + w * 0.3, cy - h * 0.14)]
        )
    elif name == "close":
        painter.drawLine(QPointF(left + w * 0.26, top + h * 0.26), QPointF(rect.right() - w * 0.26, rect.bottom() - h * 0.26))
        painter.drawLine(QPointF(rect.right() - w * 0.26, top + h * 0.26), QPointF(left + w * 0.26, rect.bottom() - h * 0.26))
    elif name == "plus":
        painter.drawLine(QPointF(cx, top + h * 0.18), QPointF(cx, rect.bottom() - h * 0.18))
        painter.drawLine(QPointF(left + w * 0.18, cy), QPointF(rect.right() - w * 0.18, cy))
    elif name == "check":
        painter.drawPolyline(
            [
                QPointF(left + w * 0.18, cy),
                QPointF(cx - w * 0.04, rect.bottom() - h * 0.24),
                QPointF(rect.right() - w * 0.16, top + h * 0.26),
            ]
        )
    elif name == "alert":
        path = QPainterPath()
        path.moveTo(cx, top + h * 0.12)
        path.lineTo(rect.right() - w * 0.1, rect.bottom() - h * 0.16)
        path.lineTo(left + w * 0.1, rect.bottom() - h * 0.16)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(cx, cy - h * 0.1), QPointF(cx, cy + h * 0.14))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        painter.drawEllipse(QPointF(cx, rect.bottom() - h * 0.26), w * 0.05, w * 0.05)
    elif name == "play":
        path = QPainterPath()
        path.moveTo(left + w * 0.2, top + h * 0.12)
        path.lineTo(rect.right() - w * 0.14, cy)
        path.lineTo(left + w * 0.2, rect.bottom() - h * 0.12)
        path.closeSubpath()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        painter.drawPath(path)
    elif name == "stop":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        painter.drawRoundedRect(rect.adjusted(w * 0.12, h * 0.12, -w * 0.12, -h * 0.12), w * 0.14, h * 0.14)
    elif name == "dot":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        painter.drawEllipse(QPointF(cx, cy), w * 0.36, h * 0.36)
    else:  # unknown glyph – draw a neutral dot so nothing breaks
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        painter.drawEllipse(QPointF(cx, cy), w * 0.24, h * 0.24)

    painter.restore()


def _new_pixmap(size: int, dpr: float = 2.0) -> tuple[QPixmap, QPainter]:
    pixmap = QPixmap(int(size * dpr), int(size * dpr))
    pixmap.setDevicePixelRatio(dpr)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    return pixmap, painter


def make_icon(name: str, color: str = palette.TEXT_MUTED, size: int = 16) -> QIcon:
    pixmap, painter = _new_pixmap(size)
    inset = size * 0.1
    paint_glyph(painter, name, QRectF(inset, inset, size - 2 * inset, size - 2 * inset), color)
    painter.end()
    return QIcon(pixmap)


def make_badge(name: str, size: int = 38, background: str = "#232A33", color: str = palette.ACCENT) -> QPixmap:
    """Rounded icon badge used in the action library and on editor cards."""
    pixmap, painter = _new_pixmap(size)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(background))
    painter.drawRoundedRect(QRectF(0, 0, size, size), size * 0.3, size * 0.3)
    inset = size * 0.28
    paint_glyph(painter, name, QRectF(inset, inset, size - 2 * inset, size - 2 * inset), color)
    painter.end()
    return pixmap


def make_app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128):
        pixmap, painter = _new_pixmap(size)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#1B222A"))
        painter.drawRoundedRect(QRectF(0, 0, size, size), size * 0.24, size * 0.24)

        stroke = max(1.4, size / 16.0)
        painter.setPen(_pen(palette.ACCENT, stroke))
        painter.drawRoundedRect(
            QRectF(size * 0.2, size * 0.18, size * 0.6, size * 0.64),
            size * 0.14,
            size * 0.14,
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(palette.ACCENT))
        for row in range(3):
            painter.drawEllipse(
                QPointF(size * 0.5, size * (0.33 + row * 0.17)), size * 0.055, size * 0.055
            )
        painter.end()
        icon.addPixmap(pixmap)
    return icon
