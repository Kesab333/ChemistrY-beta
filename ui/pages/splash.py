"""
ui/pages/splash.py
===================
ChemistrY Splash Screen

Visual design:
  â€¢ Full-window warm diagonal gradient (yellow â†’ orange â†’ red â†’ magenta)
  â€¢ Abstract Bezier blob shapes for depth
  â€¢ Radial glow blobs for a modern macOS/iOS feel
  â€¢ Centered card with title, subtitle, institution, and CTA button
  â€¢ Fade-in animation on all content
  â€¢ Auto-advances after a configurable duration (default 2.5 s) or on
    button click

The background is rendered via GradientBackground from abstract_background.py.
"""



from typing import Optional

from PyQt6.QtCore import (
    QEasingCurve,
    QPropertyAnimation,
    Qt,
    QTimer,
    pyqtSignal,
)
from PyQt6.QtGui import QColor, QFont, QPixmap
from PyQt6.QtWidgets import QGraphicsDropShadowEffect
from PyQt6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.application_context import get_active_module
from ui.abstract_background import GradientBackground
from core.design_system import DS
from ui.theme import SplashPalette

# Duration in milliseconds before the splash auto-advances
SPLASH_DURATION_MS = 2500


class SplashPage(QWidget):
    """
    Full-screen landing page shown when the application first opens.

    Emits ``enter_requested`` when the user clicks the CTA button or when
    the auto-advance timer fires.
    """

    enter_requested = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._build_ui()
        self._setup_animation()

    # â”€â”€ Construction â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def _build_ui(self) -> None:
        module = get_active_module()
        # Root layout (zero margins â€” gradient fills entire widget)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # â”€â”€ Gradient background (full size) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        self._bg = GradientBackground(self)
        self._bg.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )

        bg_root = QVBoxLayout(self._bg)
        bg_root.setContentsMargins(0, 0, 0, 0)
        bg_root.setSpacing(0)
        bg_root.addStretch(1)

        # â”€â”€ Floating centre card â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        self._card = self._build_card()
        card_row = QHBoxLayout()
        card_row.addStretch()
        card_row.addWidget(self._card)
        card_row.addStretch()
        bg_root.addLayout(card_row)
        bg_root.addStretch(1)

        # â”€â”€ Footer â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        footer = QLabel(module.splash_footer)
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer.setStyleSheet(
            "color: rgba(255,255,255,0.5); font-size: 10px;"
            " background: transparent; border: none;"
            " padding: 14px;"
        )
        bg_root.addWidget(footer)

        root.addWidget(self._bg)

    def _build_card(self) -> QFrame:
        module = get_active_module()
        """Build the glass-style floating card in the centre."""
        card = QFrame()
        card.setFixedWidth(520)
        card.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.12);
                border: 1px solid rgba(255, 255, 255, 0.25);
                border-radius: 20px;
            }
        """)

        # Apply shadow to card only
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(60)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 80))
        card.setGraphicsEffect(shadow)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(48, 44, 48, 44)
        layout.setSpacing(0)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Create a container for logo with proper centering
        logo_container = QWidget()
        logo_container.setFixedSize(220, 220)
        logo_container.setStyleSheet("background: transparent; border: none;")
        
        logo_container_layout = QVBoxLayout(logo_container)
        logo_container_layout.setContentsMargins(0, 0, 0, 0)
        logo_container_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Load and display the logo image
        logo_label = QLabel()
        logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_label.setMinimumSize(200, 200)
        
        # Load the logo from your specified path
        logo_path = str(module.resolve_icon_path())
        pixmap = QPixmap(logo_path)
        
        # Scale the pixmap to fit while maintaining aspect ratio
        if not pixmap.isNull():
            scaled_pixmap = pixmap.scaled(
                200, 200,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            logo_label.setPixmap(scaled_pixmap)
            logo_label.setFixedSize(scaled_pixmap.size())
        else:
            # Fallback text if image loading fails
            logo_label.setText("âš›")
            logo_label.setStyleSheet(
                "color: rgba(255,255,255,0.92); border: none; background: transparent;"
                "font-size: 72px;"
            )
            logo_label.setFixedSize(200, 200)
        
        logo_container_layout.addWidget(logo_label, 0, Qt.AlignmentFlag.AlignCenter)

        # Add logo container to card layout
        layout.addWidget(logo_container, 0, Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(30)

        # Remove software name (CHEMISTRY) - DELETED

        # Tagline
        tag_lbl = QLabel(module.splash_tagline)
        tag_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tag_lbl.setStyleSheet(
            "color: rgba(255,255,255,0.75);"
            "font-size: 13px; letter-spacing: 5px;"
            "background: transparent; border: none;"
        )
        layout.addWidget(tag_lbl, 0, Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(28)

        # Thin divider
        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setFixedWidth(300)
        divider.setStyleSheet(
            "background: rgba(255,255,255,0.30); border: none;"
        )
        layout.addWidget(divider, 0, Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(24)

        # Institution
        inst_lbl = QLabel("National Institute of Technology Karnataka")
        inst_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        inst_lbl.setStyleSheet(
            "color: rgba(255,255,255,0.80);"
            "font-size: 16px; font-weight: 600;"
            "background: transparent; border: none; letter-spacing: 1px;"
        )
        layout.addWidget(inst_lbl, 0, Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(4)

        # Developer info
        dev_lbl = QLabel(
            "Developed by Yash Vardhan Jha  Â·  Department of Physics"
        )
        dev_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dev_lbl.setStyleSheet(
            "color: rgba(255,255,255,0.55);"
            "font-size: 13px; letter-spacing: 1px;"
            "background: transparent; border: none;"
        )
        layout.addWidget(dev_lbl, 0, Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(32)

        # Loading text - REMOVED

        # CTA button
        enter_btn = QPushButton("Continue to Applications")
        enter_btn.setFixedHeight(46)
        enter_btn.setFixedWidth(280)
        enter_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        enter_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255,255,255,0.18);
                border: 2px solid rgba(255,255,255,0.55);
                border-radius: 10px;
                color: #FFFFFF;
                font-size: 14px;
                font-weight: 700;
                letter-spacing: 2px;
            }
            QPushButton:hover {
                background: rgba(255,255,255,0.30);
                border-color: rgba(255,255,255,0.85);
            }
            QPushButton:pressed {
                background: rgba(255,255,255,0.12);
            }
        """)
        enter_btn.clicked.connect(self.enter_requested.emit)
        
        # Center the button
        button_row = QHBoxLayout()
        button_row.addStretch()
        button_row.addWidget(enter_btn)
        button_row.addStretch()
        layout.addLayout(button_row)

        return card

    # â”€â”€ Animation â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def _setup_animation(self) -> None:
        """Fade the card in over 600 ms."""
        # Remove any existing graphics effect first
        if hasattr(self, '_opacity'):
            self._card.setGraphicsEffect(None)
            
        self._opacity = QGraphicsOpacityEffect(self._card)
        self._card.setGraphicsEffect(self._opacity)
        self._opacity.setOpacity(0.0)

        self._fade_anim = QPropertyAnimation(self._opacity, b"opacity", self)
        self._fade_anim.setDuration(700)
        self._fade_anim.setStartValue(0.0)
        self._fade_anim.setEndValue(1.0)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_anim.start()

        # Auto-advance timer (commented out as in original)
        # QTimer.singleShot(SPLASH_DURATION_MS, self.enter_requested.emit)

    def showEvent(self, event) -> None:
        """Re-trigger animation each time the splash is shown."""
        super().showEvent(event)
        # Clean up any existing effects before reapplying
        if hasattr(self, "_fade_anim") and self._fade_anim:
            self._fade_anim.stop()
            # Remove and recreate opacity effect to avoid painter conflicts
            self._card.setGraphicsEffect(None)
            self._opacity = QGraphicsOpacityEffect(self._card)
            self._card.setGraphicsEffect(self._opacity)
            self._opacity.setOpacity(0.0)
            self._fade_anim.setTargetObject(self._opacity)
            self._fade_anim.start()

    def resizeEvent(self, event) -> None:
        """Handle resize events to prevent flickering."""
        super().resizeEvent(event)
        # Force update to prevent flickering during resize
        self.update()

