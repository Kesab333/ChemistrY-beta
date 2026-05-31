"""
ui/header.py
=============
Persistent top navigation bar.

Contains:
  • Application logo / brand
  • Primary navigation buttons (Home, Search, Favorites, Recent, Settings)
  • Back button (context-sensitive)

Decoupled from page logic via signals.
"""



from pathlib import Path
from typing import Any, Dict, Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from core.application_context import get_active_module
from core.design_system import DS
from ui.widgets import NavButton


ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
LOGO_PATH = ASSETS_DIR / "logo.png"


class HeaderNavigation(QWidget):
    """Persistent top-bar navigation component."""

    navigate_requested = pyqtSignal(str, object)   # (page_name, context)
    back_requested     = pyqtSignal()

    # Page names that match WorkspaceStack constants
    _NAV_ITEMS = [
        ("Home",      "home"),
        ("Search",    "search"),
        ("Favorites", "favorites"),
        ("Recent",    "recent"),
        ("Settings",  "settings"),
    ]

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(DS.HEADER_H)
        self._apply_style()
        self._build_ui()

    # ── Construction ──────────────────────────────────────────────────────

    def _apply_style(self) -> None:
        self.setStyleSheet(
            f"background: {DS.BG_HEADER};"
            f" border-bottom: 1px solid {DS.BORDER};"
        )

    def _build_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(DS.GAP_LG, 0, DS.GAP_LG, 0)
        layout.setSpacing(0)

        # Brand - Logo only, no text
        brand_container = QWidget()
        brand_container.setStyleSheet("background: transparent; border: none;")
        brand_layout = QHBoxLayout(brand_container)
        brand_layout.setContentsMargins(0, 0, 0, 0)
        brand_layout.setSpacing(0)
        
        # Logo
        self._logo_label = QLabel()
        self._logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._logo_label.setFixedSize(32, 32)
        
        # Load the logo
        pixmap = QPixmap(str(get_active_module().resolve_icon_path()))
        if pixmap.isNull():
            pixmap = QPixmap(str(LOGO_PATH))
        
        if not pixmap.isNull():
            scaled_pixmap = pixmap.scaled(
                28, 28,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            self._logo_label.setPixmap(scaled_pixmap)
        else:
            # Fallback to atom symbol if image loading fails
            self._logo_label.setText("⚛")
            self._logo_label.setStyleSheet(
                f"color: {DS.ACCENT}; font-size: 20px;"
            )
        
        brand_layout.addWidget(self._logo_label)
        layout.addWidget(brand_container)
        layout.addSpacing(DS.GAP_LG * 2)

        # Nav buttons
        self._nav_buttons: Dict[str, NavButton] = {}
        for label, page_name in self._NAV_ITEMS:
            btn = NavButton(label)
            btn.clicked.connect(
                lambda _=False, pn=page_name:
                    self.navigate_requested.emit(pn, None)
            )
            self._nav_buttons[page_name] = btn
            layout.addWidget(btn)
            layout.addSpacing(4)

        layout.addStretch()

        # Back button
        self._back_btn = QPushButton("← Back")
        self._back_btn.setFixedHeight(32)
        self._back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._back_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: 1px solid {DS.BORDER};
                border-radius: {DS.RADIUS}px;
                color: {DS.TEXT_SECONDARY};
                padding: 0 14px;
                font-size: 13px;
            }}
            QPushButton:hover {{
                color: {DS.ACCENT};
                border-color: {DS.ACCENT};
            }}
            QPushButton:disabled {{
                color: {DS.TEXT_DISABLED};
                border-color: {DS.BORDER};
            }}
        """)
        self._back_btn.setEnabled(False)
        self._back_btn.clicked.connect(self.back_requested.emit)
        layout.addWidget(self._back_btn)

    # ── Public slots ──────────────────────────────────────────────────────

    def on_navigation_changed(self, page_name: str) -> None:
        for name, btn in self._nav_buttons.items():
            btn.set_active(name == page_name)

    def on_history_changed(self, can_go_back: bool) -> None:
        self._back_btn.setEnabled(can_go_back)

    def refresh_style(self) -> None:
        """Call after a theme switch to repaint the header."""
        self._apply_style()
        
        # Refresh logo
        if hasattr(self, '_logo_label'):
            # Reload logo in case it needs to be updated
            pixmap = QPixmap(str(get_active_module().resolve_icon_path()))
            if pixmap.isNull():
                pixmap = QPixmap(str(LOGO_PATH))
            
            if not pixmap.isNull():
                scaled_pixmap = pixmap.scaled(
                    28, 28,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                self._logo_label.setPixmap(scaled_pixmap)
            else:
                # Update fallback color
                self._logo_label.setStyleSheet(
                    f"color: {DS.ACCENT}; font-size: 20px;"
                )
        
        # Refresh nav buttons
        for btn in self._nav_buttons.values():
            if hasattr(btn, '_repaint'):
                btn._repaint()
            elif hasattr(btn, 'refresh_style'):
                btn.refresh_style()
        
        # Refresh back button
        self._back_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: 1px solid {DS.BORDER};
                border-radius: {DS.RADIUS}px;
                color: {DS.TEXT_SECONDARY};
                padding: 0 14px;
                font-size: 13px;
            }}
            QPushButton:hover {{
                color: {DS.ACCENT};
                border-color: {DS.ACCENT};
            }}
            QPushButton:disabled {{
                color: {DS.TEXT_DISABLED};
                border-color: {DS.BORDER};
            }}
        """)
