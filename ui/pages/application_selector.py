"""Application selection page shown before entering the shared shell."""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.design_system import DS
from modules.app_registry import ApplicationModule, get_enabled_modules
from ui.widgets import GlowButton, SeparatorLine


class _ModuleCard(QFrame):
    """Simple card used by the selector page."""

    def __init__(
        self,
        module: ApplicationModule,
        on_selected: Callable[[str], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._module = module
        self._on_selected = on_selected
        self._build_ui()

    def _build_ui(self) -> None:
        self.setStyleSheet(
            f"""
            QFrame {{
                background: {DS.BG_SURFACE};
                border: 1px solid {DS.BORDER};
                border-radius: {DS.RADIUS_LG}px;
            }}
            """
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(14)

        icon_label = QLabel()
        icon_label.setFixedSize(72, 72)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        pixmap = QPixmap(str(self._module.resolve_icon_path()))
        if not pixmap.isNull():
            icon_label.setPixmap(
                pixmap.scaled(
                    64,
                    64,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        else:
            icon_label.setText(self._module.name[:1])
            icon_label.setStyleSheet(
                f"color: {DS.ACCENT}; font-size: 28px; font-weight: 700;"
            )

        copy = QVBoxLayout()
        copy.setSpacing(4)

        name = QLabel(self._module.name)
        name.setStyleSheet(
            f"color: {DS.ACCENT}; font-size: 22px; font-weight: 700;"
        )

        display_name = QLabel(self._module.display_name)
        display_name.setWordWrap(True)
        display_name.setStyleSheet(
            f"color: {DS.TEXT_SECONDARY}; font-size: 13px;"
        )

        copy.addWidget(name)
        copy.addWidget(display_name)

        header.addWidget(icon_label)
        header.addLayout(copy, stretch=1)
        root.addLayout(header)

        root.addWidget(SeparatorLine())

        description = QLabel(self._module.selector_description)
        description.setWordWrap(True)
        description.setStyleSheet(
            f"color: {DS.TEXT_PRIMARY}; font-size: 13px; line-height: 1.5;"
        )
        root.addWidget(description)

        footer = QHBoxLayout()
        footer.addStretch()

        launch_button = GlowButton(f"Open {self._module.name}", accent=DS.ACCENT)
        launch_button.setFixedHeight(36)
        launch_button.clicked.connect(lambda: self._on_selected(self._module.id))
        footer.addWidget(launch_button)

        root.addLayout(footer)


class ApplicationSelectorPage(QWidget):
    """Show the enabled application modules as selectable cards."""

    module_selected = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        content = QWidget()
        body = QVBoxLayout(content)
        body.setContentsMargins(DS.GAP_LG * 2, DS.GAP_LG * 2, DS.GAP_LG * 2, DS.GAP_LG * 2)
        body.setSpacing(DS.GAP_LG)

        title = QLabel("Applications")
        title.setStyleSheet(
            f"color: {DS.ACCENT}; font-size: 28px; font-weight: 700;"
        )
        body.addWidget(title)

        subtitle = QLabel(
            "Choose which registered module you want to launch in the shared desktop platform."
        )
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet(
            f"color: {DS.TEXT_SECONDARY}; font-size: 14px;"
        )
        body.addWidget(subtitle)
        body.addWidget(SeparatorLine())

        grid = QGridLayout()
        grid.setHorizontalSpacing(DS.GAP_LG)
        grid.setVerticalSpacing(DS.GAP_LG)

        for index, module in enumerate(get_enabled_modules()):
            grid.addWidget(
                _ModuleCard(module, self.module_selected.emit, parent=content),
                index // 2,
                index % 2,
            )

        body.addLayout(grid)
        body.addStretch()

        scroll.setWidget(content)
        root.addWidget(scroll)
