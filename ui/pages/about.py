"""
ui/pages/about.py
==================
ChemistrY About Screen

Visual design:
  â€¢ Same warm gradient background as the Splash screen
  â€¢ Frosted-glass scrollable content card centred on screen
  â€¢ App name, version, description, aims, and developer info
  â€¢ Fade-in animation
  â€¢ "Continue" button emits ``continue_requested``
"""



from typing import Optional

from PyQt6.QtCore import (
    QEasingCurve,
    QPropertyAnimation,
    Qt,
    pyqtSignal,
)
from PyQt6.QtGui import QColor, QPixmap
from PyQt6.QtWidgets import QGraphicsDropShadowEffect
from PyQt6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.application_context import get_active_module
from ui.abstract_background import GradientBackground


class AboutPage(QWidget):
    """
    Scrollable introduction to ChemistrY displayed after the splash screen.
    Emits ``continue_requested`` when the user is ready to proceed.
    """

    continue_requested = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._build_ui()

    # â”€â”€ Construction â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Full-window gradient background
        self._bg = GradientBackground(self)
        self._bg.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )

        bg_layout = QVBoxLayout(self._bg)
        bg_layout.setContentsMargins(40, 40, 40, 40)
        bg_layout.setSpacing(0)

        # â”€â”€ Glass card (no wrapper, just use the card itself with careful effect management) â”€â”€â”€
        self._card = self._build_card()
        
        # Add card directly to background layout
        bg_layout.addWidget(self._card)

        root.addWidget(self._bg)

        # Setup fade animation using a timer-based approach instead of opacity effect
        self._setup_animation()

    def _build_card(self) -> QFrame:
        module = get_active_module()
        """Build the frosted-glass content card."""
        card = QFrame()
        card.setStyleSheet("""
            QFrame#aboutCard {
                background: rgba(0, 0, 0, 0.45);
                border: 1px solid rgba(255, 255, 255, 0.35);
                border-radius: 20px;
            }
        """)
        card.setObjectName("aboutCard")

        # Use a single shadow effect - this is the only effect on the card
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(80)
        shadow.setOffset(0, 12)
        shadow.setColor(QColor(0, 0, 0, 120))
        card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)

        # â”€â”€ Scrollable interior â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollBar:vertical {
                background: rgba(255,255,255,0.08);
                width: 5px; border-radius: 3px;
            }
            QScrollBar::handle:vertical {
                background: rgba(255,255,255,0.30); border-radius: 3px;
            }
        """)

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        c = QVBoxLayout(content)
        c.setContentsMargins(52, 48, 52, 48)
        c.setSpacing(0)

        # â”€â”€ Logo instead of title â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        logo_label = QLabel()
        logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_label.setFixedSize(100, 100)
        
        # Load the logo
        logo_path = str(module.resolve_icon_path())
        pixmap = QPixmap(logo_path)
        
        if not pixmap.isNull():
            scaled_pixmap = pixmap.scaled(
                90, 90,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            logo_label.setPixmap(scaled_pixmap)
        else:
            # Fallback text if image loading fails
            logo_label.setText("âš›")
            logo_label.setStyleSheet(
                "color: rgba(255,255,255,0.92); border: none; background: transparent;"
                "font-size: 48px;"
            )
        
        c.addWidget(logo_label, 0, Qt.AlignmentFlag.AlignCenter)
        c.addSpacing(16)

       

        version_lbl = QLabel(f"Version {module.version}")
        version_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        version_lbl.setStyleSheet(
            "color: rgba(255,255,255,0.55); font-size: 12px;"
            " letter-spacing: 3px; background: transparent; border: none;"
        )
        c.addWidget(version_lbl)
        c.addSpacing(28)

        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet(
            "background: rgba(255,255,255,0.22); border: none;"
        )
        c.addWidget(divider)
        c.addSpacing(30)

        # â”€â”€ Description â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        desc = QLabel(module.about_description)
        desc.setWordWrap(True)
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc.setStyleSheet(
            "color: rgba(255,255,255,0.80); font-size: 14px; line-height: 1.7;"
            " background: transparent; border: none;"
        )
        c.addWidget(desc)
        c.addSpacing(36)

        # â”€â”€ Aims section â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        aims_title = QLabel("Platform Aims")
        aims_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        aims_title.setStyleSheet(
            "color: rgba(255,255,255,0.90); font-size: 18px; font-weight: 700;"
            " letter-spacing: 2px; background: transparent; border: none;"
        )
        c.addWidget(aims_title)
        c.addSpacing(16)

        if module.id == "chemistry":
            aims = [
                "Prepare the shared platform shell for chemistry-focused simulations and labs.",
                "Reuse the same trusted licensing, update, logging, and settings infrastructure.",
                "Give chemistry modules a consistent launch flow alongside ChemistrY.",
                "Support future interactive experiments without introducing a separate desktop stack.",
            ]
        else:
            aims = [
                "Visualise fundamental physics concepts through real-time interaction.",
                "Enhance conceptual clarity via parameter manipulation and dynamic feedback.",
                "Support experiential learning beyond traditional textbook methods.",
                "Encourage analytical thinking by observing cause-and-effect relationships.",
                "Assist educators in demonstrating complex physical phenomena clearly.",
                "Serve as a digital laboratory for experimentation and conceptual reinforcement.",
            ]

        for aim_text in aims:
            row = QHBoxLayout()
            row.setSpacing(12)

            bullet = QLabel("â–¸")
            bullet.setFixedWidth(16)
            bullet.setAlignment(Qt.AlignmentFlag.AlignTop)
            bullet.setStyleSheet(
                "color: rgba(255,200,100,0.9); font-size: 13px;"
                " background: transparent; border: none; padding-top: 2px;"
            )

            aim_lbl = QLabel(aim_text)
            aim_lbl.setWordWrap(True)
            aim_lbl.setStyleSheet(
                "color: rgba(255,255,255,0.72); font-size: 13px;"
                " background: transparent; border: none;"
            )

            row.addWidget(bullet, 0, Qt.AlignmentFlag.AlignTop)
            row.addWidget(aim_lbl)
            c.addLayout(row)
            c.addSpacing(10)

        c.addSpacing(32)

        # â”€â”€ Developer info â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        dev_frame = QFrame()
        dev_frame.setStyleSheet("""
            QFrame {
                background: rgba(255,255,255,0.08);
                border: 1px solid rgba(255,255,255,0.16);
                border-radius: 12px;
            }
        """)
        dev_layout = QVBoxLayout(dev_frame)
        dev_layout.setContentsMargins(28, 20, 28, 20)
        dev_layout.setSpacing(4)

        dev_by = QLabel("Developed by")
        dev_by.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dev_by.setStyleSheet(
            "color: rgba(255,255,255,0.50); font-size: 11px;"
            " letter-spacing: 2px; background: transparent; border: none;"
        )

        dev_name = QLabel("Yash Vardhan Jha")
        dev_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dev_name.setStyleSheet(
            "color: #FFFFFF; font-size: 20px; font-weight: 700;"
            " background: transparent; border: none;"
        )

        dev_inst = QLabel("NITK â€” MSc Physics")
        dev_inst.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dev_inst.setStyleSheet(
            "color: rgba(255,255,255,0.60); font-size: 12px;"
            " background: transparent; border: none;"
        )

        dev_layout.addWidget(dev_by)
        dev_layout.addWidget(dev_name)
        dev_layout.addWidget(dev_inst)
        c.addWidget(dev_frame)
        c.addSpacing(36)

        # â”€â”€ Continue button â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        cont_btn = QPushButton("Continue to Applications  â†’")
        cont_btn.setFixedHeight(48)
        cont_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cont_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255,255,255,0.15);
                border: 2px solid rgba(255,255,255,0.50);
                border-radius: 10px;
                color: #FFFFFF;
                font-size: 14px;
                font-weight: 700;
                letter-spacing: 2px;
            }
            QPushButton:hover {
                background: rgba(255,255,255,0.28);
                border-color: rgba(255,255,255,0.80);
            }
            QPushButton:pressed {
                background: rgba(255,255,255,0.10);
            }
        """)
        cont_btn.clicked.connect(self.continue_requested.emit)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_row.addWidget(cont_btn)
        btn_row.addStretch()
        c.addLayout(btn_row)

        scroll.setWidget(content)
        card_layout.addWidget(scroll)
        return card

    # â”€â”€ Animation â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def _setup_animation(self) -> None:
        """Use a simple opacity style animation via stylesheet instead of graphics effect."""
        # Start with invisible card
        self._card.setStyleSheet(self._card.styleSheet() + """
            QFrame#aboutCard {
                opacity: 0;
            }
        """)
        
        # Use a timer to fade in (simplified approach to avoid painter conflicts)
        from PyQt6.QtCore import QTimer
        
        def fade_in():
            self._card.setStyleSheet(self._card.styleSheet().replace("opacity: 0;", "opacity: 1;"))
        
        # Start fade in after a tiny delay
        QTimer.singleShot(50, fade_in)

    def showEvent(self, event) -> None:  # type: ignore[override]
        """Ensure card is visible when shown."""
        super().showEvent(event)
        # Reset to visible
        self._card.setStyleSheet(self._card.styleSheet().replace("opacity: 0;", "opacity: 1;"))

