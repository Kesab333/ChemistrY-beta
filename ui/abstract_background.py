"""
ui/abstract_background.py
===========================
Reusable QPainter-based background renderers.

Two rendering systems
---------------------
WaveBackground
    Draws smooth multi-layer Bezier wave curves for the main app screens.
    Respects the current DS theme (dark or light) automatically.
    Resize-aware: waves always fill the widget regardless of window size.

GradientBackground
    Draws the warm diagonal gradient with abstract blob shapes used on
    Splash and About screens.
    Uses the SplashPalette colour stops.
"""



import math
from typing import List, Tuple

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QRadialGradient,
)
from PyQt6.QtWidgets import QWidget

from core.design_system import DS
from ui.theme import SplashPalette


# ===========================================================================
# WaveBackground — abstract wave renderer for main app screens
# ===========================================================================

class WaveBackground(QWidget):
    """
    A QWidget that paints a multi-layer abstract wave background.

    Intended use
    ------------
    Sub-class your page or frame from WaveBackground, or embed it as a
    full-size background child widget.  Call ``update()`` after a theme
    switch to trigger a repaint with the new colours.

    Wave layers (bottom → top)
    --------------------------
    layer 3  BG_WAVE_3  deepest / largest wave
    layer 2  BG_WAVE_2
    layer 1  BG_WAVE_1  topmost / most subtle
    """

    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._draw(painter)
        painter.end()

    # ── Internal drawing ──────────────────────────────────────────────────

    def _draw(self, painter: QPainter) -> None:
        w = self.width()
        h = self.height()

        # Solid base fill
        painter.fillRect(0, 0, w, h, QColor(DS.BG_BASE))

        # Wave layers — each successive wave is shorter (higher on the canvas)
        self._draw_wave(
            painter, w, h,
            y_start=0.75, y_mid_ctrl=0.55, y_end=0.80,
            colour=DS.BG_WAVE_3,
        )
        self._draw_wave(
            painter, w, h,
            y_start=0.82, y_mid_ctrl=0.65, y_end=0.88,
            colour=DS.BG_WAVE_2,
        )
        self._draw_wave(
            painter, w, h,
            y_start=0.90, y_mid_ctrl=0.78, y_end=0.93,
            colour=DS.BG_WAVE_1,
        )

        # Subtle top accent strip
        self._draw_accent_strip(painter, w, h)

    def _draw_wave(
        self,
        painter: QPainter,
        w: int,
        h: int,
        y_start: float,
        y_mid_ctrl: float,
        y_end: float,
        colour: str,
    ) -> None:
        """
        Draw a single wave shape that spans the full width and fills
        down to the bottom of the widget.
        """
        path = QPainterPath()
        path.moveTo(0.0, h * y_start)

        # Cubic Bezier: left anchor → two control points → right anchor
        ctrl1 = QPointF(w * 0.25, h * y_mid_ctrl)
        ctrl2 = QPointF(w * 0.75, h * (y_mid_ctrl + 0.12))
        end   = QPointF(float(w), h * y_end)
        path.cubicTo(ctrl1, ctrl2, end)

        # Close down to bottom-right, bottom-left, and back to start
        path.lineTo(float(w), float(h))
        path.lineTo(0.0,      float(h))
        path.closeSubpath()

        painter.fillPath(path, QColor(colour))

    def _draw_accent_strip(self, painter: QPainter, w: int, h: int) -> None:
        """Draw a thin glowing accent gradient at the very top."""
        grad = QLinearGradient(0, 0, w, 0)
        grad.setColorAt(0.0, QColor(DS.BG_BASE))
        c = QColor(DS.ACCENT)
        c.setAlpha(60)
        grad.setColorAt(0.4, c)
        grad.setColorAt(0.6, c)
        grad.setColorAt(1.0, QColor(DS.BG_BASE))

        path = QPainterPath()
        path.addRect(QRectF(0, 0, w, 3))
        painter.fillPath(path, grad)


# ===========================================================================
# GradientBackground — warm gradient renderer for Splash / About
# ===========================================================================

class GradientBackground(QWidget):
    """
    A QWidget that paints the warm diagonal gradient background used on
    the Splash and About screens.

    Layers (bottom → top)
    ----------------------
    1. Diagonal linear gradient  (full canvas)
    2. Three large radial blobs  (soft circular glows)
    3. Two medium radial blobs   (extra depth)
    """

    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._draw(painter)
        painter.end()

    # ── Internal drawing ──────────────────────────────────────────────────

    def _draw(self, painter: QPainter) -> None:
        w = self.width()
        h = self.height()

        # 1 ── Base diagonal linear gradient
        base_grad = QLinearGradient(0, 0, w, h)
        for stop, colour in SplashPalette.STOPS:
            base_grad.setColorAt(stop, QColor(colour))
        painter.fillRect(0, 0, w, h, base_grad)

        # 2 ── Large radial blob — top-left (yellow/orange glow)
        self._radial_blob(
            painter,
            cx=w * 0.15, cy=h * 0.20,
            radius=min(w, h) * 0.55,
            inner="#FFD200", inner_alpha=80,
            outer="#FF8A00", outer_alpha=0,
        )

        # 3 ── Large radial blob — bottom-right (magenta glow)
        self._radial_blob(
            painter,
            cx=w * 0.88, cy=h * 0.80,
            radius=min(w, h) * 0.60,
            inner="#E60073", inner_alpha=90,
            outer="#FF2E63", outer_alpha=0,
        )

        # 4 ── Medium blob — centre (warm red)
        self._radial_blob(
            painter,
            cx=w * 0.50, cy=h * 0.45,
            radius=min(w, h) * 0.35,
            inner="#FF4D3D", inner_alpha=50,
            outer="#FF8A00", outer_alpha=0,
        )

        # 5 ── Small accent blob — top-right
        self._radial_blob(
            painter,
            cx=w * 0.85, cy=h * 0.12,
            radius=min(w, h) * 0.25,
            inner="#FF2E63", inner_alpha=60,
            outer="#E60073", outer_alpha=0,
        )

        # 6 ── Abstract curved wave overlay (semi-transparent white)
        self._draw_abstract_wave(painter, w, h)

    def _radial_blob(
        self,
        painter: QPainter,
        cx: float, cy: float,
        radius: float,
        inner: str, inner_alpha: int,
        outer: str, outer_alpha: int,
    ) -> None:
        grad = QRadialGradient(cx, cy, radius)
        c_in  = QColor(inner);  c_in.setAlpha(inner_alpha)
        c_out = QColor(outer);  c_out.setAlpha(outer_alpha)
        grad.setColorAt(0.0, c_in)
        grad.setColorAt(1.0, c_out)

        path = QPainterPath()
        path.addEllipse(
            QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
        )
        painter.fillPath(path, grad)

    def _draw_abstract_wave(
        self, painter: QPainter, w: int, h: int
    ) -> None:
        """Soft white curved shape for visual depth."""
        white = QColor(255, 255, 255, 18)

        path = QPainterPath()
        path.moveTo(0.0, h * 0.60)
        path.cubicTo(
            QPointF(w * 0.30, h * 0.40),
            QPointF(w * 0.65, h * 0.75),
            QPointF(float(w), h * 0.50),
        )
        path.lineTo(float(w), float(h))
        path.lineTo(0.0, float(h))
        path.closeSubpath()
        painter.fillPath(path, white)

        # Second wave, slightly offset
        white2 = QColor(255, 255, 255, 10)
        path2 = QPainterPath()
        path2.moveTo(0.0, h * 0.80)
        path2.cubicTo(
            QPointF(w * 0.40, h * 0.62),
            QPointF(w * 0.70, h * 0.90),
            QPointF(float(w), h * 0.72),
        )
        path2.lineTo(float(w), float(h))
        path2.lineTo(0.0, float(h))
        path2.closeSubpath()
        painter.fillPath(path2, white2)
