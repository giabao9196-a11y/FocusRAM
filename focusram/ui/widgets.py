"""Custom-painted Fluent widgets: CircularRamGauge, RamSparklineChart, StatCard, AppIcon."""

from __future__ import annotations

from collections import deque
from typing import Deque

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


def build_app_icon(size: int = 64) -> QIcon:
    """Programmatically draw a crisp FocusRAM icon for window & system tray."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    # Rounded gradient badge
    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0.0, QColor("#2563EB"))
    grad.setColorAt(1.0, QColor("#06B6D4"))
    p.setBrush(grad)
    p.setPen(Qt.PenStyle.NoPen)
    radius = size * 0.24
    p.drawRoundedRect(QRectF(2, 2, size - 4, size - 4), radius, radius)

    # Stylized RAM arc + lightning bar
    pen = QPen(QColor("#FFFFFF"), max(2.5, size * 0.09))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    margin = size * 0.24
    arc_rect = QRectF(margin, margin, size - 2 * margin, size - 2 * margin)
    p.drawArc(arc_rect, -45 * 16, 270 * 16)

    # Center dot
    p.setBrush(QColor("#FFFFFF"))
    p.setPen(Qt.PenStyle.NoPen)
    dot_r = size * 0.11
    p.drawEllipse(QPointF(size / 2, size / 2), dot_r, dot_r)
    p.end()
    return QIcon(pix)


class CircularRamGauge(QWidget):
    """Smooth antialiased circular RAM usage meter."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._percent: float = 0.0
        self._subtitle: str = "0.0 / 0.0 GB"
        self.setMinimumSize(176, 176)
        self.setMaximumSize(200, 200)

    def set_values(self, percent: float, used_gb: float, total_gb: float) -> None:
        self._percent = max(0.0, min(100.0, percent))
        self._subtitle = f"{used_gb:.1f} / {total_gb:.1f} GB"
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        side = min(self.width(), self.height())
        thickness = 14
        rect = QRectF(
            (self.width() - side) / 2 + thickness,
            (self.height() - side) / 2 + thickness,
            side - 2 * thickness,
            side - 2 * thickness,
        )

        # Background track
        track_pen = QPen(QColor("#1E293B"), thickness)
        track_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(track_pen)
        p.drawArc(rect, 0, 360 * 16)

        # Color based on RAM pressure
        if self._percent >= 85:
            color_start, color_end = QColor("#F97316"), QColor("#EF4444")
        elif self._percent >= 65:
            color_start, color_end = QColor("#38BDF8"), QColor("#F59E0B")
        else:
            color_start, color_end = QColor("#38BDF8"), QColor("#10B981")

        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        grad.setColorAt(0.0, color_start)
        grad.setColorAt(1.0, color_end)
        prog_pen = QPen(grad, thickness)
        prog_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(prog_pen)
        span_angle = int(-self._percent / 100.0 * 360 * 16)
        p.drawArc(rect, 90 * 16, span_angle)

        # Center percentage text
        p.setPen(QColor("#F8FAFC"))
        font_big = QFont("Segoe UI", 24, QFont.Weight.Bold)
        p.setFont(font_big)
        p.drawText(
            QRectF(0, self.height() * 0.28, self.width(), 42),
            Qt.AlignmentFlag.AlignCenter,
            f"{self._percent:.0f}%",
        )

        # Subtitle
        p.setPen(QColor("#94A3B8"))
        font_small = QFont("Segoe UI", 10)
        p.setFont(font_small)
        p.drawText(
            QRectF(0, self.height() * 0.56, self.width(), 24),
            Qt.AlignmentFlag.AlignCenter,
            self._subtitle,
        )
        p.end()


class RamSparklineChart(QWidget):
    """Real-time area sparkline for RAM utilization history."""

    def __init__(self, max_points: int = 60, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._points: Deque[float] = deque([0.0] * max_points, maxlen=max_points)
        self._max_points = max_points
        self.setMinimumHeight(110)

    def push(self, percent: float) -> None:
        self._points.append(max(0.0, min(100.0, percent)))
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        pad_x, pad_y = 8, 10
        chart_w = max(1, w - 2 * pad_x)
        chart_h = max(1, h - 2 * pad_y)

        # Subtle horizontal grid lines (25%, 50%, 75%)
        grid_pen = QPen(QColor("#1E293B"), 1, Qt.PenStyle.DashLine)
        p.setPen(grid_pen)
        for frac in (0.25, 0.5, 0.75):
            y = pad_y + chart_h * frac
            p.drawLine(QPointF(pad_x, y), QPointF(w - pad_x, y))

        pts = list(self._points)
        if len(pts) < 2:
            p.end()
            return

        step_x = chart_w / (self._max_points - 1)
        line_path = QPainterPath()
        fill_path = QPainterPath()

        for i, val in enumerate(pts):
            x = pad_x + i * step_x
            y = pad_y + chart_h * (1.0 - val / 100.0)
            if i == 0:
                line_path.moveTo(x, y)
                fill_path.moveTo(x, pad_y + chart_h)
                fill_path.lineTo(x, y)
            else:
                line_path.lineTo(x, y)
                fill_path.lineTo(x, y)

        fill_path.lineTo(pad_x + (len(pts) - 1) * step_x, pad_y + chart_h)
        fill_path.closeSubpath()

        fill_grad = QLinearGradient(0, pad_y, 0, pad_y + chart_h)
        fill_grad.setColorAt(0.0, QColor(56, 189, 248, 95))
        fill_grad.setColorAt(1.0, QColor(56, 189, 248, 5))
        p.fillPath(fill_path, fill_grad)

        p.setPen(QPen(QColor("#38BDF8"), 2.2))
        p.drawPath(line_path)
        p.end()


class StatCard(QFrame):
    """Compact Fluent metric card."""

    def __init__(self, title: str, value: str = "--", accent: str = "#38BDF8", parent=None) -> None:
        super().__init__(parent)
        self.setProperty("class", "Card")
        self.setObjectName("StatCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)

        self.title_label = QLabel(title)
        self.title_label.setStyleSheet("color: #94A3B8; font-size: 12px; font-weight: 500;")
        self.value_label = QLabel(value)
        self.value_label.setStyleSheet(f"color: {accent}; font-size: 19px; font-weight: 700;")

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)

    def set_title(self, title: str) -> None:
        self.title_label.setText(title)

    def set_value(self, value: str, accent: str | None = None) -> None:
        self.value_label.setText(value)
        if accent:
            self.value_label.setStyleSheet(f"color: {accent}; font-size: 19px; font-weight: 700;")
