"""
Reusable styled UI components for ChemistrY.
"""

from __future__ import annotations

from typing import Any, Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.design_system import DS
from core.theme_manager import ThemeManager
from ui.theme import ThemeMode


class GlowButton(QPushButton):
    """A button with a soft accent-colour hover state."""

    def __init__(
        self,
        text: str = "",
        icon: Optional[QIcon] = None,
        accent: Optional[str] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(text, parent)
        self._accent = accent or DS.ACCENT
        if icon:
            self.setIcon(icon)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._apply_style(hovered=False)

    def set_accent(self, colour: str) -> None:
        self._accent = colour
        self._apply_style(hovered=False)

    def refresh_style(self) -> None:
        self._apply_style(hovered=False)

    def _apply_style(self, hovered: bool) -> None:
        if hovered:
            self.setStyleSheet(
                f"""
                QPushButton {{
                    background: {self._accent}22;
                    border: 1px solid {self._accent};
                    border-radius: {DS.RADIUS}px;
                    color: {self._accent};
                    padding: 6px 18px;
                    font-size: 13px;
                    font-weight: 600;
                }}
                """
            )
            return

        self.setStyleSheet(
            f"""
            QPushButton {{
                background: {DS.BG_ELEVATED};
                border: 1px solid {DS.BORDER};
                border-radius: {DS.RADIUS}px;
                color: {DS.TEXT_SECONDARY};
                padding: 6px 18px;
                font-size: 13px;
            }}
            """
        )

    def enterEvent(self, event: Any) -> None:  # noqa: N802 - Qt override
        self._apply_style(hovered=True)
        super().enterEvent(event)

    def leaveEvent(self, event: Any) -> None:  # noqa: N802 - Qt override
        self._apply_style(hovered=False)
        super().leaveEvent(event)


class NavButton(QPushButton):
    """Header navigation tab button."""

    def __init__(self, text: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(text, parent)
        self._active = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedWidth(DS.NAV_BTN_W)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAutoDefault(False)
        self.setDefault(False)
        self._repaint()

    def set_active(self, active: bool) -> None:
        self._active = active
        self._repaint()

    def refresh_style(self) -> None:
        self._repaint()

    def _repaint(self) -> None:
        if self._active:
            self.setStyleSheet(
                f"""
                QPushButton {{
                    background: transparent;
                    border: none;
                    border-bottom: 2px solid {DS.ACCENT};
                    color: {DS.ACCENT};
                    font-size: 13px;
                    font-weight: 700;
                    padding: 0 4px;
                    letter-spacing: 0.5px;
                }}
                QPushButton:hover,
                QPushButton:pressed,
                QPushButton:focus {{
                    background: transparent;
                    border: none;
                    border-bottom: 2px solid {DS.ACCENT};
                    color: {DS.ACCENT};
                }}
                """
            )
            return

        self.setStyleSheet(
            f"""
            QPushButton {{
                background: transparent;
                border: none;
                border-bottom: 2px solid transparent;
                color: {DS.TEXT_SECONDARY};
                font-size: 13px;
                font-weight: 500;
                padding: 0 4px;
            }}
            QPushButton:hover {{
                color: {DS.TEXT_PRIMARY};
                border-bottom: 2px solid {DS.BORDER_GLOW};
            }}
            QPushButton:pressed,
            QPushButton:focus {{
                background: transparent;
                color: {DS.TEXT_PRIMARY};
                border-bottom: 2px solid {DS.ACCENT};
            }}
            """
        )


class SeparatorLine(QFrame):
    """Thin 1-px horizontal separator."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.HLine)
        self.setFixedHeight(1)
        self._apply_style()

    def refresh_style(self) -> None:
        self._apply_style()

    def _apply_style(self) -> None:
        self.setStyleSheet(f"color: {DS.BORDER}; background: {DS.BORDER};")


class StatCard(QFrame):
    """Small metric tile shown on the home dashboard."""

    def __init__(
        self,
        label: str,
        value: str,
        accent: Optional[str] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._label_text = label
        self._value_text = value
        self._accent = accent or DS.ACCENT
        self._value_lbl: QLabel | None = None
        self._label_lbl: QLabel | None = None
        self._build()

    def refresh_style(self) -> None:
        self._build()

    def _clear_layout(self) -> None:
        layout = self.layout()
        if layout is not None:
            QWidget().setLayout(layout)

    def _build(self) -> None:
        self.setStyleSheet(
            f"""
            QFrame {{
                background: {DS.BG_SURFACE};
                border: 1px solid {DS.BORDER};
                border-radius: {DS.RADIUS_LG}px;
            }}
            QFrame:hover {{
                border-color: {self._accent};
            }}
            """
        )
        self.setFixedHeight(100)
        self._clear_layout()

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 14)
        root.setSpacing(4)

        self._value_lbl = QLabel(self._value_text)
        self._value_lbl.setObjectName("statNumber")
        self._value_lbl.setStyleSheet(
            f"color: {self._accent}; font-size: 32px; font-weight: 700;"
            " background: transparent; border: none;"
        )

        self._label_lbl = QLabel(self._label_text)
        self._label_lbl.setStyleSheet(
            f"color: {DS.TEXT_SECONDARY}; font-size: 12px;"
            " background: transparent; border: none;"
        )

        root.addWidget(self._value_lbl)
        root.addWidget(self._label_lbl)

    def set_value(self, value: str) -> None:
        self._value_text = value
        if self._value_lbl is not None:
            self._value_lbl.setText(value)

    def set_label(self, label: str) -> None:
        self._label_text = label
        if self._label_lbl is not None:
            self._label_lbl.setText(label)


class FieldCard(QFrame):
    """Clickable card representing one physics domain or grade."""

    clicked = pyqtSignal(str)

    def __init__(
        self,
        domain: str,
        count: int,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._domain = domain
        self._count = count
        self._colour = DS.DOMAIN_COLOURS.get(domain, DS.ACCENT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(110)
        self._build()
        self._set_style(hovered=False)

    def refresh_style(self) -> None:
        self._colour = DS.DOMAIN_COLOURS.get(self._domain, DS.ACCENT)
        self._build()
        self._set_style(hovered=False)

    def _clear_layout(self) -> None:
        layout = self.layout()
        if layout is not None:
            QWidget().setLayout(layout)

    def _build(self) -> None:
        self._clear_layout()
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 14)
        root.setSpacing(6)

        title = QLabel(self._domain)
        title.setStyleSheet(
            f"color: {self._colour}; font-size: 14px; font-weight: 700;"
            " background: transparent; border: none;"
        )
        count_lbl = QLabel(
            f"{self._count} simulation{'s' if self._count != 1 else ''}"
        )
        count_lbl.setStyleSheet(
            f"color: {DS.TEXT_SECONDARY}; font-size: 12px;"
            " background: transparent; border: none;"
        )

        root.addWidget(title)
        root.addWidget(count_lbl)
        root.addStretch()

    def _set_style(self, hovered: bool) -> None:
        border = self._colour if hovered else DS.BORDER
        background = DS.BG_ELEVATED if hovered else DS.BG_SURFACE
        self.setStyleSheet(
            f"""
            QFrame {{
                background: {background};
                border: 1px solid {border};
                border-radius: {DS.RADIUS_LG}px;
            }}
            """
        )

    def mousePressEvent(self, event: Any) -> None:  # noqa: N802 - Qt override
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._domain)
        super().mousePressEvent(event)

    def enterEvent(self, event: Any) -> None:  # noqa: N802 - Qt override
        self._set_style(hovered=True)
        super().enterEvent(event)

    def leaveEvent(self, event: Any) -> None:  # noqa: N802 - Qt override
        self._set_style(hovered=False)
        super().leaveEvent(event)


class SimulationListItem(QFrame):
    """A single row for search, favourites, and recent simulation lists."""

    open_requested = pyqtSignal(str)

    def __init__(self, meta: Any, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._meta = meta
        self._build()

    def refresh_style(self) -> None:
        self._build()

    def _clear_layout(self) -> None:
        layout = self.layout()
        if layout is not None:
            QWidget().setLayout(layout)

    def _build(self) -> None:
        colour = DS.DOMAIN_COLOURS.get(self._meta.domain, DS.ACCENT)
        self.setStyleSheet(
            f"""
            QFrame {{
                background: {DS.BG_SURFACE};
                border: 1px solid {DS.BORDER};
                border-radius: {DS.RADIUS}px;
            }}
            QFrame:hover {{
                border-color: {colour};
                background: {DS.BG_ELEVATED};
            }}
            """
        )
        self._clear_layout()

        row = QHBoxLayout(self)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(14)

        pill = QLabel(self._meta.domain)
        pill.setStyleSheet(
            f"background: transparent; color: {colour};"
            f" border: 1px solid {colour}; border-radius: 10px;"
            " padding: 2px 10px; font-size: 11px; font-weight: 700;"
        )
        pill.setFixedWidth(160)
        pill.setAlignment(Qt.AlignmentFlag.AlignCenter)

        info = QVBoxLayout()
        info.setSpacing(2)

        title = QLabel(self._meta.title)
        title.setStyleSheet(
            f"color: {DS.TEXT_PRIMARY}; font-size: 14px; font-weight: 600;"
            " background: transparent; border: none;"
        )
        desc = QLabel(self._meta.description or "No description provided.")
        desc.setStyleSheet(
            f"color: {DS.TEXT_SECONDARY}; font-size: 12px;"
            " background: transparent; border: none;"
        )
        info.addWidget(title)
        info.addWidget(desc)

        run_btn = GlowButton("Run", accent=colour)
        run_btn.setFixedWidth(85)
        run_btn.clicked.connect(lambda: self.open_requested.emit(self._meta.id))

        row.addWidget(pill)
        row.addLayout(info, stretch=1)
        row.addWidget(run_btn)


class ThemeToggleButton(QComboBox):
    """
    Backward-compatible theme selector used by the settings page.

    Despite the historic name, this now exposes Light, Dark, and System
    Default, matching the app's persisted theme preference.
    """

    theme_changed = pyqtSignal(str)

    _OPTIONS = [
        ("Light", ThemeMode.LIGHT),
        ("Dark", ThemeMode.DARK),
        ("System Default", ThemeMode.SYSTEM),
    ]

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        for label, value in self._OPTIONS:
            self.addItem(label, value)
        self.currentIndexChanged.connect(self._on_index_changed)
        self.setFixedWidth(170)
        self.setFixedHeight(34)
        self.refresh_style()

    def refresh(self) -> None:
        self.refresh_style()

    def refresh_style(self) -> None:
        self.blockSignals(True)
        self._apply_style()
        preference = ThemeManager.theme_preference()
        for index, (_, value) in enumerate(self._OPTIONS):
            if value == preference:
                self.setCurrentIndex(index)
                break
        self.blockSignals(False)

    def _apply_style(self) -> None:
        self.setStyleSheet(
            f"""
            QComboBox {{
                background: {DS.BG_ELEVATED};
                border: 1px solid {DS.BORDER};
                border-radius: {DS.RADIUS}px;
                color: {DS.TEXT_SECONDARY};
                font-size: 12px;
                font-weight: 600;
                padding: 0 12px;
            }}
            QComboBox:hover {{
                border-color: {DS.ACCENT};
                color: {DS.TEXT_PRIMARY};
            }}
            QComboBox:focus {{
                border-color: {DS.BORDER_FOCUS};
            }}
            QComboBox::drop-down {{
                border: none;
                width: 20px;
            }}
            QComboBox QAbstractItemView {{
                background: {DS.BG_SURFACE};
                color: {DS.TEXT_PRIMARY};
                border: 1px solid {DS.BORDER};
                selection-background-color: {DS.ACCENT_GLOW};
                selection-color: {DS.TEXT_PRIMARY};
            }}
            """
        )

    def _on_index_changed(self, index: int) -> None:
        theme_value = self.itemData(index)
        if not isinstance(theme_value, str):
            return
        resolved_mode = ThemeManager.set_theme(theme_value)
        self.theme_changed.emit(resolved_mode)

