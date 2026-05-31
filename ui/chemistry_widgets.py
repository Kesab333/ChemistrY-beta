"""Reusable chemistry-specific widgets for the taxonomy dashboards and content hub."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from core.design_system import DS
from core.runtime_paths import resource_path


class DashboardSearchLineEdit(QLineEdit):
    """Search field with keyboard helpers for tile navigation."""

    move_requested = pyqtSignal(int)
    escape_requested = pyqtSignal()

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        if event.key() in {
            Qt.Key.Key_Down,
            Qt.Key.Key_Up,
            Qt.Key.Key_Left,
            Qt.Key.Key_Right,
        }:
            self.move_requested.emit(event.key())
            return
        if event.key() == Qt.Key.Key_Escape:
            self.escape_requested.emit()
            return
        super().keyPressEvent(event)


class ClearableSearchBar(QWidget):
    """Shared search control used across chemistry navigation pages."""

    text_changed = pyqtSignal(str)
    move_requested = pyqtSignal(int)

    def __init__(self, placeholder: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build_ui(placeholder)

    @property
    def text(self) -> str:
        return self._input.text()

    def clear(self) -> None:
        self._input.clear()

    def set_text(self, value: str) -> None:
        self._input.setText(value)

    def focus_input(self) -> None:
        self._input.setFocus()

    def _build_ui(self, placeholder: str) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self._input = DashboardSearchLineEdit()
        self._input.setPlaceholderText(placeholder)
        self._input.setFixedHeight(40)
        self._input.textChanged.connect(self.text_changed.emit)
        self._input.move_requested.connect(self.move_requested.emit)
        self._input.escape_requested.connect(self.clear)

        self._clear = QPushButton("Clear")
        self._clear.setFixedHeight(40)
        self._clear.clicked.connect(self.clear)
        self._clear.setStyleSheet(DS.button_style(variant="ghost"))

        layout.addWidget(self._input, stretch=1)
        layout.addWidget(self._clear)


class StatusBanner(QFrame):
    """Simple inline message banner for recoverable chemistry warnings."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.hide()
        self._label = QLabel("")
        self._label.setWordWrap(True)
        self._label.setStyleSheet(DS.label_style(size=12, colour=DS.TEXT_PRIMARY, weight=600))
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.addWidget(self._label)
        self._apply_style()

    def set_message(self, message: str | None) -> None:
        if not message:
            self.hide()
            return
        self._label.setText(message)
        self.show()

    def _apply_style(self) -> None:
        self.setStyleSheet(
            f"background: {DS.WARNING_SUBTLE};"
            f"border: 1px solid {DS.WARNING};"
            f"border-radius: {DS.RADIUS_LARGE}px;"
        )


class TaxonomyTileCard(QFrame):
    """Focusable, keyboard-navigable tile used by chemistry dashboards."""

    clicked = pyqtSignal(str)

    def __init__(
        self,
        item_id: str,
        title: str,
        *,
        subtitle: str = "",
        icon_path: str = "",
        accent_color: str = DS.ACCENT,
        hover_color: str = DS.ACCENT_HOVER,
        background_color: str = DS.BG_SURFACE,
        large: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.item_id = item_id
        self._accent_color = accent_color
        self._hover_color = hover_color
        self._background_color = background_color
        self._large = large
        self._hovered = False
        self._build_ui(title, subtitle, icon_path)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._apply_style()

    def _build_ui(self, title: str, subtitle: str, icon_path: str) -> None:
        self.setMinimumHeight(172 if self._large else 148)
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(10)

        self._icon_label = QLabel()
        self._icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon_label.setFixedSize(56 if self._large else 48, 56 if self._large else 48)
        pixmap = QPixmap(str(resource_path(*Path(icon_path).parts))) if icon_path else QPixmap()
        if not pixmap.isNull():
            self._icon_label.setPixmap(
                pixmap.scaled(
                    self._icon_label.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        else:
            self._icon_label.setText(title[:1].upper())
            self._icon_label.setStyleSheet(
                DS.label_style(size=20, colour=self._accent_color, weight=700)
            )

        self._title_label = QLabel(title)
        self._title_label.setWordWrap(True)
        self._title_label.setStyleSheet(
            DS.label_style(size=15 if self._large else 14, colour=DS.TEXT_PRIMARY, weight=700)
        )

        self._subtitle_label = QLabel(subtitle)
        self._subtitle_label.setWordWrap(True)
        self._subtitle_label.setStyleSheet(
            DS.label_style(size=11, colour=DS.TEXT_SECONDARY, weight=500)
        )
        self._subtitle_label.setVisible(bool(subtitle))

        root.addWidget(self._icon_label, alignment=Qt.AlignmentFlag.AlignLeft)
        root.addWidget(self._title_label)
        root.addWidget(self._subtitle_label)
        root.addStretch(1)

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        if event.key() in {Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space}:
            self.clicked.emit(self.item_id)
            return
        if event.key() in {
            Qt.Key.Key_Down,
            Qt.Key.Key_Up,
            Qt.Key.Key_Left,
            Qt.Key.Key_Right,
        }:
            parent = self.parentWidget()
            if parent is not None and hasattr(parent, "move_focus"):
                parent.move_focus(self, event.key())
                return
        super().keyPressEvent(event)

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.item_id)
        super().mousePressEvent(event)

    def enterEvent(self, event) -> None:  # type: ignore[override]
        self._hovered = True
        self._apply_style()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # type: ignore[override]
        self._hovered = False
        self._apply_style()
        super().leaveEvent(event)

    def focusInEvent(self, event) -> None:  # type: ignore[override]
        self._apply_style()
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:  # type: ignore[override]
        self._apply_style()
        super().focusOutEvent(event)

    def _apply_style(self) -> None:
        focused = self.hasFocus()
        border_color = self._hover_color if self._hovered else self._accent_color if focused else DS.BORDER
        surface = self._background_color if self._hovered or focused else DS.BG_SURFACE
        self.setStyleSheet(
            f"""
            QFrame {{
                background: {surface};
                border: 1px solid {border_color};
                border-radius: {DS.RADIUS_LARGE}px;
            }}
            """
        )


class ResponsiveTileGrid(QWidget):
    """Width-aware tile grid that reflows automatically across breakpoints."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._layout = QGridLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setHorizontalSpacing(16)
        self._layout.setVerticalSpacing(16)
        self._items: list[TaxonomyTileCard] = []
        self._breakpoints = ((1400, 5), (1100, 4), (800, 3), (560, 2), (0, 1))
        self._current_columns = 1

    def set_items(self, items: list[TaxonomyTileCard]) -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            if item and item.widget():
                item.widget().setParent(None)
        self._items = items
        for card in self._items:
            card.setParent(self)
        self._reflow()

    def set_breakpoints(self, breakpoints: tuple[tuple[int, int], ...]) -> None:
        self._breakpoints = breakpoints
        self._reflow()

    def focus_first_visible(self) -> None:
        for item in self._visible_items():
            item.setFocus()
            return

    def move_focus(self, current: TaxonomyTileCard, key: int) -> None:
        items = self._visible_items()
        if current not in items:
            return
        index = items.index(current)
        step = {
            Qt.Key.Key_Left: -1,
            Qt.Key.Key_Right: 1,
            Qt.Key.Key_Up: -self._current_columns,
            Qt.Key.Key_Down: self._current_columns,
        }.get(key)
        if step is None:
            return
        target = max(0, min(len(items) - 1, index + step))
        items[target].setFocus()

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self._reflow()

    def _visible_items(self) -> list[TaxonomyTileCard]:
        return [item for item in self._items if not item.isHidden()]

    def _column_count(self) -> int:
        width = max(self.width(), 1)
        for min_width, columns in self._breakpoints:
            if width >= min_width:
                return columns
        return 1

    def _reflow(self) -> None:
        self._current_columns = max(1, self._column_count())
        visible_index = 0
        for item in self._items:
            if item.isHidden():
                continue
            row = visible_index // self._current_columns
            col = visible_index % self._current_columns
            self._layout.addWidget(item, row, col)
            visible_index += 1


class EmptyStateWidget(QFrame):
    """Reusable empty-state panel with primary and secondary actions."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._title = QLabel("")
        self._description = QLabel("")
        self._icon = QLabel("[]")
        self._primary = QPushButton("Refresh")
        self._secondary = QPushButton("Back")
        self._build_ui()

    def configure(
        self,
        *,
        title: str,
        description: str,
        icon: str,
        primary_label: str,
        secondary_label: str,
        primary_callback=None,
        secondary_callback=None,
    ) -> None:
        self._title.setText(title)
        self._description.setText(description)
        self._icon.setText(icon)
        self._primary.setText(primary_label)
        self._secondary.setText(secondary_label)
        self._rewire_button(self._primary, primary_callback)
        self._rewire_button(self._secondary, secondary_callback)

    def _build_ui(self) -> None:
        self.setStyleSheet(
            f"background: {DS.BG_SURFACE}; border: 1px solid {DS.BORDER}; border-radius: {DS.RADIUS_LARGE}px;"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)

        self._icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon.setStyleSheet(DS.label_style(size=28, colour=DS.ACCENT, weight=700))

        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title.setStyleSheet(DS.label_style(size=16, colour=DS.TEXT_PRIMARY, weight=700))

        self._description.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._description.setWordWrap(True)
        self._description.setStyleSheet(DS.label_style(size=12, colour=DS.TEXT_SECONDARY))

        button_row = QHBoxLayout()
        self._primary.setStyleSheet(DS.button_style())
        self._secondary.setStyleSheet(DS.button_style(variant="ghost"))
        button_row.addStretch(1)
        button_row.addWidget(self._primary)
        button_row.addWidget(self._secondary)
        button_row.addStretch(1)

        layout.addWidget(self._icon)
        layout.addWidget(self._title)
        layout.addWidget(self._description)
        layout.addLayout(button_row)

    def _rewire_button(self, button: QPushButton, callback) -> None:
        try:
            button.clicked.disconnect()
        except TypeError:
            pass
        if callback is not None:
            button.clicked.connect(callback)


class LoadingStateWidget(QFrame):
    """Simple loading skeleton with progress and timeout fallback text."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._message = QLabel("Loading...")
        self._timeout = QLabel("")
        self._build_ui()

    def set_message(self, message: str) -> None:
        self._message.setText(message)

    def show_timeout(self, message: str) -> None:
        self._timeout.setText(message)
        self._timeout.show()

    def clear_timeout(self) -> None:
        self._timeout.clear()
        self._timeout.hide()

    def _build_ui(self) -> None:
        self.setStyleSheet(
            f"background: {DS.BG_SURFACE}; border: 1px solid {DS.BORDER}; border-radius: {DS.RADIUS_LARGE}px;"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        self._message.setStyleSheet(DS.label_style(size=14, colour=DS.TEXT_PRIMARY, weight=600))
        progress = QProgressBar()
        progress.setRange(0, 0)
        progress.setTextVisible(False)

        skeleton = QGridLayout()
        skeleton.setHorizontalSpacing(12)
        skeleton.setVerticalSpacing(12)
        for index in range(6):
            block = QFrame()
            block.setMinimumHeight(72)
            block.setStyleSheet(
                f"background: {DS.BG_ELEVATED}; border: 1px solid {DS.BORDER_SUBTLE}; border-radius: {DS.RADIUS_MEDIUM}px;"
            )
            skeleton.addWidget(block, index // 3, index % 3)

        self._timeout.setWordWrap(True)
        self._timeout.setStyleSheet(DS.label_style(size=11, colour=DS.WARNING))
        self._timeout.hide()

        layout.addWidget(self._message)
        layout.addWidget(progress)
        layout.addLayout(skeleton)
        layout.addWidget(self._timeout)
