"""Chemistry periodic table dashboard with fixed layout and element navigation."""

from __future__ import annotations

from dataclasses import replace

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.design_system import DS
from modules.chemistry.navigation_state import ElementPageState
from modules.chemistry.periodic_table_service import (
    ChemistryPeriodicTableService,
    PeriodicTableSessionState,
)
from ui.pages.base import BasePage


class ElementTile(QFrame):
    """Fixed-layout periodic-table tile with hover and selection styling."""

    clicked = pyqtSignal(str)
    double_clicked = pyqtSignal(str)

    def __init__(self, element: dict[str, object], category_color: str, state_color: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._element = element
        self._category_color = category_color
        self._state_color = state_color
        self._selected = False
        self._tile_size = 64
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._build_ui()
        self._apply_style(hovered=False, pressed=False)

    @property
    def element_identifier(self) -> str:
        return str(self._element["symbol"])

    @property
    def grid_position(self) -> tuple[int, int]:
        return int(self._element["grid_row"]), int(self._element["grid_column"])

    def set_tile_scale(self, zoom: float) -> None:
        self._tile_size = int(round(64 * zoom))
        self.setFixedSize(self._tile_size, self._tile_size)
        symbol_size = max(14, int(self._tile_size * 0.28))
        small_size = max(7, int(self._tile_size * 0.12))
        name_size = max(7, int(self._tile_size * 0.14))
        self._symbol.setStyleSheet(DS.label_style(size=symbol_size, colour=DS.TEXT_PRIMARY, weight=700))
        self._atomic_number.setStyleSheet(DS.label_style(size=small_size, colour=DS.TEXT_SECONDARY))
        self._atomic_mass.setStyleSheet(DS.label_style(size=small_size, colour=DS.TEXT_SECONDARY))
        self._name.setStyleSheet(DS.label_style(size=name_size, colour=DS.TEXT_PRIMARY))

    def set_selected(self, selected: bool) -> None:
        self._selected = selected
        self._apply_style(hovered=False, pressed=False)

    def _build_ui(self) -> None:
        self.setObjectName("elementTile")
        self.setFixedSize(self._tile_size, self._tile_size)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 5, 6, 5)
        layout.setSpacing(0)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(2)

        self._atomic_number = QLabel(str(self._element["atomic_number"]))
        self._atomic_mass = QLabel(str(self._element["atomic_mass"]))
        self._state_dot = QLabel("o")
        self._state_dot.setStyleSheet(f"color: {self._state_color}; font-size: 8px; background: transparent;")

        top_row.addWidget(self._atomic_number, alignment=Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        top_row.addStretch(1)

        mass_column = QVBoxLayout()
        mass_column.setContentsMargins(0, 0, 0, 0)
        mass_column.setSpacing(0)
        mass_column.addWidget(self._atomic_mass, alignment=Qt.AlignmentFlag.AlignRight)
        mass_column.addWidget(self._state_dot, alignment=Qt.AlignmentFlag.AlignRight)
        top_row.addLayout(mass_column)

        self._symbol = QLabel(str(self._element["symbol"]))
        self._symbol.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._name = QLabel(str(self._element["name"]))
        self._name.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addLayout(top_row)
        layout.addStretch(1)
        layout.addWidget(self._symbol)
        layout.addStretch(1)
        layout.addWidget(self._name)
        self.set_tile_scale(1.0)

    def _apply_style(self, *, hovered: bool, pressed: bool) -> None:
        accent = self._category_color
        border = DS.ACCENT if self._selected else accent if hovered else DS.BORDER
        self.setStyleSheet(
            f"""
            QFrame#elementTile {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 {accent}66,
                    stop:1 {DS.BG_SURFACE}F2);
                border: 1px solid {border};
                border-radius: 14px;
            }}
            """
        )
        if pressed:
            self.resize(self.width(), self.height())

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self._apply_style(hovered=True, pressed=True)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self._apply_style(hovered=True, pressed=False)
            self.clicked.emit(self.element_identifier)
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit(self.element_identifier)
        super().mouseDoubleClickEvent(event)

    def enterEvent(self, event) -> None:  # type: ignore[override]
        self._apply_style(hovered=True, pressed=False)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # type: ignore[override]
        self._apply_style(hovered=False, pressed=False)
        super().leaveEvent(event)


class SearchLineEdit(QLineEdit):
    """Search field with suggestion-navigation helpers."""

    arrow_pressed = pyqtSignal(int)
    escape_pressed = pyqtSignal()

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        if event.key() in {Qt.Key.Key_Up, Qt.Key.Key_Down}:
            self.arrow_pressed.emit(event.key())
            return
        if event.key() == Qt.Key.Key_Escape:
            self.escape_pressed.emit()
            return
        super().keyPressEvent(event)


class ZoomScrollArea(QScrollArea):
    """Scroll area that turns mouse-wheel input into zoom requests."""

    wheel_zoom_requested = pyqtSignal(int)

    def wheelEvent(self, event) -> None:  # type: ignore[override]
        self.wheel_zoom_requested.emit(event.angleDelta().y())
        event.accept()


class PeriodicTableDashboardPage(BasePage):
    """Dashboard page that displays the full periodic table with navigation."""

    def __init__(self, registry, chemistry_service: ChemistryPeriodicTableService, parent=None) -> None:
        super().__init__(registry, parent)
        self._service = chemistry_service
        self._session_state = PeriodicTableSessionState()
        self._selected_symbol: str | None = None
        self._tiles: dict[str, ElementTile] = {}
        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.setInterval(50)
        self._debounce_timer.timeout.connect(self._apply_search_query)
        self._legend_animation: QPropertyAnimation | None = None
        self._build_ui()
        self._load_tiles()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(DS.GAP_LG, DS.GAP_LG, DS.GAP_LG, DS.GAP_LG)
        root.setSpacing(DS.GAP)

        top_bar = QHBoxLayout()
        top_bar.setSpacing(DS.GAP)

        self._search = SearchLineEdit()
        self._search.setPlaceholderText("Search element by name, symbol, or atomic number")
        self._search.setFixedHeight(42)
        self._search.textChanged.connect(self._on_search_text_changed)
        self._search.returnPressed.connect(self._activate_current_suggestion)
        self._search.arrow_pressed.connect(self._move_suggestion_cursor)
        top_bar.addWidget(self._search, stretch=1)

        self._legend_button = QPushButton("Legend")
        self._legend_button.clicked.connect(self._toggle_legend)
        self._settings_button = QPushButton("Settings")
        self._settings_button.clicked.connect(self._open_settings_page)
        top_bar.addWidget(self._legend_button)
        top_bar.addWidget(self._settings_button)
        root.addLayout(top_bar)

        self._suggestions = QListWidget()
        self._suggestions.hide()
        self._suggestions.itemClicked.connect(self._on_suggestion_clicked)
        root.addWidget(self._suggestions)
        self._search.escape_pressed.connect(self._suggestions.hide)

        self._legend_panel = QFrame()
        self._legend_panel.setMaximumHeight(0)
        legend_layout = QVBoxLayout(self._legend_panel)
        legend_layout.setContentsMargins(12, 12, 12, 12)
        legend_layout.setSpacing(8)
        legend_layout.addWidget(QLabel("Element Categories"))
        definitions = self._service.preload_categories()
        for category, config in definitions.categories.items():
            row = QHBoxLayout()
            swatch = QLabel("  ")
            swatch.setStyleSheet(
                f"background: {config['color']}; border-radius: 4px; min-width: 18px; max-width: 18px;"
            )
            row.addWidget(swatch)
            row.addWidget(QLabel(category))
            row.addStretch(1)
            legend_layout.addLayout(row)
        legend_layout.addWidget(QLabel("State of Matter"))
        for state_name, color in definitions.states.items():
            row = QHBoxLayout()
            dot = QLabel("o")
            dot.setStyleSheet(f"color: {color}; background: transparent;")
            row.addWidget(dot)
            row.addWidget(QLabel(state_name.title()))
            row.addStretch(1)
            legend_layout.addLayout(row)
        self._legend_panel.setStyleSheet(DS.card_style())
        root.addWidget(self._legend_panel)

        self._scroll = ZoomScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.wheel_zoom_requested.connect(self._adjust_zoom)

        self._grid_host = QWidget()
        self._grid = QGridLayout(self._grid_host)
        self._grid.setHorizontalSpacing(8)
        self._grid.setVerticalSpacing(8)
        self._grid.setContentsMargins(16, 16, 16, 16)
        self._scroll.setWidget(self._grid_host)
        root.addWidget(self._scroll, stretch=1)

        self._search_shortcut = QShortcut(QKeySequence("Ctrl+F"), self)
        self._search_shortcut.activated.connect(self.focus_search)

    def _on_search_text_changed(self, _text: str) -> None:
        self._debounce_timer.start()

    def _open_settings_page(self) -> None:
        self.navigate_to.emit("settings", None)

    def _load_tiles(self) -> None:
        definitions = self._service.preload_categories()
        for element in self._service.repo.list_elements():
            category_config = definitions.categories.get(str(element["category"]), {"color": DS.ACCENT})
            state_color = definitions.states.get(str(element["state"]), DS.ACCENT)
            tile = ElementTile(element, category_config["color"], state_color)
            tile.clicked.connect(self._on_tile_clicked)
            tile.double_clicked.connect(self._open_element_page)
            self._tiles[str(element["symbol"])] = tile
            self._grid.addWidget(tile, int(element["grid_row"]) - 1, int(element["grid_column"]) - 1)
        self._apply_zoom()

    def current_session_state(self) -> PeriodicTableSessionState:
        return replace(self._session_state)

    def restore_session_state(self, state: PeriodicTableSessionState | None) -> None:
        if state is None:
            return
        self._session_state = replace(state)
        self._apply_zoom()
        QTimer.singleShot(0, self._restore_scrollbars)

    def refresh(self) -> None:
        settings = self._service.settings_store.get_section("periodic_table")
        legend_visible = bool(settings.get("legend_visible", False))
        self._set_legend_visible(legend_visible, animated=False)
        super().refresh()

    def focus_search(self) -> None:
        self._search.setFocus()

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        if self._suggestions.isVisible() and self._suggestions.count() > 0:
            if event.key() == Qt.Key.Key_Down:
                self._suggestions.setCurrentRow(min(self._suggestions.currentRow() + 1, self._suggestions.count() - 1))
                return
            if event.key() == Qt.Key.Key_Up:
                self._suggestions.setCurrentRow(max(self._suggestions.currentRow() - 1, 0))
                return
            if event.key() in {Qt.Key.Key_Return, Qt.Key.Key_Enter}:
                self._activate_current_suggestion()
                return
        if event.key() in {Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down}:
            self._move_selection(event.key())
            return
        if event.key() in {Qt.Key.Key_Return, Qt.Key.Key_Enter} and self._selected_symbol:
            self._open_element_page(self._selected_symbol)
            return
        if event.key() == Qt.Key.Key_Escape:
            self._select_tile(None)
            self._suggestions.hide()
            return
        super().keyPressEvent(event)

    def _move_suggestion_cursor(self, key: int) -> None:
        if not self._suggestions.isVisible() or self._suggestions.count() == 0:
            return
        if key == Qt.Key.Key_Down:
            self._suggestions.setCurrentRow(min(self._suggestions.currentRow() + 1, self._suggestions.count() - 1))
        elif key == Qt.Key.Key_Up:
            self._suggestions.setCurrentRow(max(self._suggestions.currentRow() - 1, 0))

    def _adjust_zoom(self, delta: int) -> None:
        self._session_state.zoom = min(1.4, max(0.8, round(self._session_state.zoom + (0.05 if delta > 0 else -0.05), 2)))
        self._apply_zoom()

    def _apply_zoom(self) -> None:
        for tile in self._tiles.values():
            tile.set_tile_scale(self._session_state.zoom)

    def _restore_scrollbars(self) -> None:
        self._scroll.horizontalScrollBar().setValue(self._session_state.scroll_x)
        self._scroll.verticalScrollBar().setValue(self._session_state.scroll_y)

    def _capture_viewport_state(self) -> None:
        self._session_state.scroll_x = self._scroll.horizontalScrollBar().value()
        self._session_state.scroll_y = self._scroll.verticalScrollBar().value()
        viewport = self._scroll.viewport().rect()
        self._session_state.visible_area = (viewport.x(), viewport.y(), viewport.width(), viewport.height())

    def _toggle_legend(self) -> None:
        settings = self._service.settings_store.get_section("periodic_table")
        new_visible = not bool(settings.get("legend_visible", False))
        self._service.settings_store.update_section("periodic_table", {"legend_visible": new_visible})
        self._set_legend_visible(new_visible, animated=True)

    def _set_legend_visible(self, visible: bool, *, animated: bool) -> None:
        end_value = 240 if visible else 0
        if not animated:
            self._legend_panel.setMaximumHeight(end_value)
            return
        animation = QPropertyAnimation(self._legend_panel, b"maximumHeight", self)
        animation.setDuration(180)
        animation.setStartValue(self._legend_panel.maximumHeight())
        animation.setEndValue(end_value)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.start()
        self._legend_animation = animation

    def _apply_search_query(self) -> None:
        query = self._search.text().strip()
        results = self._service.repo.search(query)[:12]
        self._suggestions.clear()
        if query:
            for item in results:
                widget_item = QListWidgetItem(f"{item['symbol']}   {item['name']}   {item['atomic_number']}")
                widget_item.setData(Qt.ItemDataRole.UserRole, item["symbol"])
                self._suggestions.addItem(widget_item)
            self._suggestions.setVisible(bool(results))
            if results:
                self._suggestions.setCurrentRow(0)
        else:
            self._suggestions.hide()
        if len(results) == 1:
            self._highlight_and_center(str(results[0]["symbol"]))

    def _activate_current_suggestion(self) -> None:
        item = self._suggestions.currentItem()
        if item is not None:
            self._on_suggestion_clicked(item)

    def _on_suggestion_clicked(self, item: QListWidgetItem) -> None:
        symbol = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(symbol, str):
            self._highlight_and_center(symbol)
            self._suggestions.hide()

    def _highlight_and_center(self, symbol: str) -> None:
        tile = self._tiles.get(symbol)
        if tile is None:
            return
        self._select_tile(symbol)
        self._scroll.ensureWidgetVisible(tile, 64, 64)

    def _move_selection(self, key: int) -> None:
        if not self._tiles:
            return
        if self._selected_symbol is None:
            self._select_tile(next(iter(self._tiles)))
            return
        current = self._tiles[self._selected_symbol]
        row, col = current.grid_position
        delta_row, delta_col = 0, 0
        if key == Qt.Key.Key_Left:
            delta_col = -1
        elif key == Qt.Key.Key_Right:
            delta_col = 1
        elif key == Qt.Key.Key_Up:
            delta_row = -1
        elif key == Qt.Key.Key_Down:
            delta_row = 1
        for candidate in self._tiles.values():
            candidate_row, candidate_col = candidate.grid_position
            if candidate_row == row + delta_row and candidate_col == col + delta_col:
                self._highlight_and_center(candidate.element_identifier)
                return

    def _on_tile_clicked(self, symbol: str) -> None:
        self._highlight_and_center(symbol)

    def _select_tile(self, symbol: str | None) -> None:
        self._selected_symbol = symbol
        for tile_symbol, tile in self._tiles.items():
            tile.set_selected(tile_symbol == symbol)

    def _open_element_page(self, symbol: str) -> None:
        self._capture_viewport_state()
        self._service.settings_store.update_section("periodic_table", {"last_selected_element": symbol})
        state = ElementPageState(
            element_identifier=symbol,
            active_tab="simulation",
            dashboard_state=self.current_session_state(),
        )
        self.navigate_to.emit("element", state)
