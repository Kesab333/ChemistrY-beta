from __future__ import annotations

from typing import Iterable

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from core.design_system import DS
from core.theme_manager import ThemeManager

from .canvas import ChemistrYScriptCanvas
from .physics_engine import ChemistrYScriptEngine, ScriptError, ScriptExecutionResult


def _font_family(stack: str) -> str:
    return stack.split(",")[0].replace("'", "").strip()


HELP_TEXT = """Graph Plotter Quick Guide

1. 2D function plot
   x : real
   f(x) = sin(x) + x^2
   x in [-4, 4]
   plot f(x)

2. 3D explicit surface
   x : real
   y : real
   z : real
   x in [-2, 2]
   y in [-2, 2]
   z = x^2 + y^2
   plot z

3. 3D parametric curve
   t : real
   x = cos(t)
   y = sin(t)
   z = t/3
   t in [0, 2*pi]
   plot parametric

4. 3D parametric surface
   theta : real
   phi : real
   x = (3 + cos(theta)) * cos(phi)
   y = (3 + cos(theta)) * sin(phi)
   z = sin(theta)
   theta in [0, 2*pi]
   phi in [0, 2*pi]
   plot surface

5. Surface colour + vector overlay
   theta : real
   phi : real
   x = (3 + cos(theta)) * cos(phi)
   y = (3 + cos(theta)) * sin(phi)
   z = sin(theta)
   rho = 1 + 0.5*cos(theta)
   U = -sin(phi)
   V = cos(phi)
   W = 0
   theta in [0, 2*pi]
   phi in [0, 2*pi]
   plot surface color rho
   plot vector field

Common mistakes
- Always give a domain for every independent variable you use.
- Use plot z for z = f(x, y) surfaces.
- Use plot surface for x(u, v), y(u, v), z(u, v) geometry.
- Use plot implicit only for equations like x^2 + y^2 = 1 or x^2 + y^2 + z^2 = 1.
- 3D vector overlays require x, y, z plus U/V/W or u/v/w style components.
- If you have multiple valid visualizations, the View selector lets you switch without shrinking the graph.

Export
- Use the Export button to save the current visible graph as PNG, JPEG, or PDF.
"""


class GraphPlotterHelpDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Graph Plotter Help")
        self.resize(760, 640)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        title = QLabel("How To Use Graph Plotter")
        title.setFont(QFont(_font_family(DS.FONT_DISPLAY), DS.FONT_LARGE))
        title.setStyleSheet(DS.label_style(size=DS.FONT_LARGE, colour=DS.TEXT, weight=DS.WEIGHT_SEMIBOLD))
        layout.addWidget(title)

        body = QPlainTextEdit()
        body.setReadOnly(True)
        body.setPlainText(HELP_TEXT)
        body.setFont(QFont(_font_family(DS.FONT_MONO), DS.FONT_SMALL))
        body.setStyleSheet(DS.input_style())
        layout.addWidget(body, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        buttons.setStyleSheet(DS.button_style(variant="outline"))
        layout.addWidget(buttons)

        self.setStyleSheet(DS.card_style())


class ChemistrYScriptLabWidget(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self._engine = ChemistrYScriptEngine()
        self._result: ScriptExecutionResult | None = None
        self._playback_step = 0
        self._playback_index = 0
        self._playing = False

        self._apply_matplotlib_theme()
        self._build_ui()
        self._connect_signals()

        self._timer = QTimer(self)
        self._timer.setInterval(DS.TIMER_60FPS)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start()

        ThemeManager.add_observer(self._on_theme_changed)
        self._populate_examples()
        self.refresh_theme()
        self._load_selected_example()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        root.addWidget(splitter)

        self._editor_panel = QFrame()
        self._editor_panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        splitter.addWidget(self._editor_panel)

        self._right_splitter = QSplitter(Qt.Orientation.Vertical)
        self._right_splitter.setChildrenCollapsible(False)
        splitter.addWidget(self._right_splitter)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 5)

        self._canvas_card = QFrame()
        self._canvas_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._right_splitter.addWidget(self._canvas_card)

        self._output_panel = QFrame()
        self._output_panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._right_splitter.addWidget(self._output_panel)
        self._right_splitter.setStretchFactor(0, 4)
        self._right_splitter.setStretchFactor(1, 3)

        editor_layout = QVBoxLayout(self._editor_panel)
        editor_layout.setContentsMargins(14, 14, 14, 14)
        editor_layout.setSpacing(10)

        self._editor_title = QLabel("Graph Plotter and Equation Solver")
        editor_layout.addWidget(self._editor_title)

        example_row = QHBoxLayout()
        example_row.setSpacing(8)
        self._example_label = QLabel("Example")
        self._example_combo = QComboBox()
        self._load_button = QPushButton("Load")
        example_row.addWidget(self._example_label)
        example_row.addWidget(self._example_combo, 1)
        example_row.addWidget(self._load_button)
        editor_layout.addLayout(example_row)

        button_row = QHBoxLayout()
        button_row.setSpacing(8)
        self._run_button = QPushButton("Run")
        self._play_button = QPushButton("Play")
        self._reset_button = QPushButton("Reset View")
        button_row.addWidget(self._run_button)
        button_row.addWidget(self._play_button)
        button_row.addWidget(self._reset_button)
        editor_layout.addLayout(button_row)

        self._editor = QPlainTextEdit()
        self._editor.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        editor_layout.addWidget(self._editor, 1)

        self._hint_label = QLabel(
            "Variables use 'x : real', domains use 't in [0, 10]', "
            "plot commands use 'plot f(x)' or 'plot x', and 3D surfaces work with scripts like "
            "'z = x^2 + y^2' followed by 'plot z'."
        )
        self._hint_label.setWordWrap(True)
        editor_layout.addWidget(self._hint_label)

        self._status_label = QLabel("Ready")
        self._status_label.setWordWrap(True)
        editor_layout.addWidget(self._status_label)

        canvas_layout = QVBoxLayout(self._canvas_card)
        canvas_layout.setContentsMargins(10, 10, 10, 10)
        canvas_layout.setSpacing(8)
        canvas_header = QHBoxLayout()
        canvas_header.setSpacing(8)
        self._canvas_title = QLabel("Visualization")
        self._view_label = QLabel("View")
        self._view_combo = QComboBox()
        self._view_combo.setEnabled(False)
        self._export_button = QPushButton("Export")
        self._help_button = QPushButton("Help")
        canvas_header.addWidget(self._canvas_title)
        canvas_header.addStretch(1)
        canvas_header.addWidget(self._view_label)
        canvas_header.addWidget(self._view_combo)
        canvas_header.addWidget(self._export_button)
        canvas_header.addWidget(self._help_button)
        canvas_layout.addLayout(canvas_header)
        self._canvas = ChemistrYScriptCanvas()
        canvas_layout.addWidget(self._canvas, 1)

        output_layout = QVBoxLayout(self._output_panel)
        output_layout.setContentsMargins(14, 14, 14, 14)
        output_layout.setSpacing(8)

        self._output_title = QLabel("Diagnostics")
        output_layout.addWidget(self._output_title)

        self._output = QPlainTextEdit()
        self._output.setReadOnly(True)
        self._output.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        output_layout.addWidget(self._output, 1)

    def _connect_signals(self) -> None:
        self._load_button.clicked.connect(self._load_selected_example)
        self._run_button.clicked.connect(self._run_script)
        self._play_button.clicked.connect(self._toggle_playback)
        self._reset_button.clicked.connect(self._reset_playback)
        self._view_combo.currentIndexChanged.connect(self._on_view_changed)
        self._export_button.clicked.connect(self._export_current_view)
        self._help_button.clicked.connect(self._show_help)

    def _populate_examples(self) -> None:
        self._example_combo.clear()
        self._example_combo.addItems(list(self._engine.examples.keys()))

    def _load_selected_example(self) -> None:
        script = self._engine.examples.get(self._example_combo.currentText(), "")
        self._editor.setPlainText(script)
        self._status_label.setText("Example loaded. Run the script to parse, solve, and visualize it.")
        self._result = None
        self._canvas.set_result(None)
        self._output.setPlainText("Lexer, parser, solver, and trace output will appear here after execution.")
        self._playing = False
        self._sync_view_selector()
        self._update_play_button()

    def _run_script(self) -> None:
        script = self._editor.toPlainText().strip()
        if not script:
            self._status_label.setText("Enter a ChemistrY script before running the lab.")
            return

        try:
            self._result = self._engine.execute(script)
        except ScriptError as exc:
            self._result = None
            self._playing = False
            self._canvas.set_result(None)
            self._status_label.setText(str(exc))
            self._output.setPlainText(str(exc))
            self._update_play_button()
            return
        except Exception as exc:  # noqa: BLE001
            self._result = None
            self._playing = False
            self._canvas.set_result(None)
            self._status_label.setText(f"Unexpected error: {exc}")
            self._output.setPlainText(f"Unexpected error: {exc}")
            self._update_play_button()
            return

        self._canvas.set_result(self._result)
        self._playback_index = 0
        if self._result.playback is not None:
            self._playback_step = max(1, len(self._result.playback.frame_axis) // 240)
            self._playing = True
            self._canvas.set_playback_index(0)
        else:
            self._playback_step = 0
            self._playing = False

        primary_items = (
            len(self._result.main_plot.traces)
            + len(self._result.main_plot.surfaces)
            + len(self._result.main_plot.spatial_traces)
        )
        auxiliary_items = (
            len(self._result.secondary_plot.traces)
            + len(self._result.secondary_plot.surfaces)
            + len(self._result.secondary_plot.spatial_traces)
        )
        self._status_label.setText(
            f"{self._result.problem_type.replace('_', ' ').title()} ready. "
            f"{primary_items} primary item(s), "
            f"{auxiliary_items} auxiliary item(s)."
        )
        self._sync_view_selector()
        self._output.setPlainText(self._format_output(self._result))
        self._update_play_button()

    def _toggle_playback(self) -> None:
        if self._result is None or self._result.playback is None:
            return
        if self._playback_index >= len(self._result.playback.frame_axis) - 1:
            self._playback_index = 0
            self._canvas.set_playback_index(0)
        self._playing = not self._playing
        self._update_play_button()

    def _reset_playback(self) -> None:
        if self._result is None:
            self._canvas.set_result(None)
            return
        self._playback_index = 0
        self._playing = False
        self._canvas.set_result(self._result)
        self._canvas.set_playback_index(0)
        self._sync_view_selector()
        self._update_play_button()

    def _on_view_changed(self, index: int) -> None:
        self._canvas.set_view_index(index)

    def _sync_view_selector(self) -> None:
        titles = self._canvas.view_titles()
        self._view_combo.blockSignals(True)
        self._view_combo.clear()
        self._view_combo.addItems(titles)
        self._view_combo.setEnabled(len(titles) > 1)
        self._view_label.setVisible(bool(titles))
        self._view_combo.setVisible(bool(titles))
        self._view_combo.setCurrentIndex(self._canvas.current_view_index() if titles else -1)
        self._view_combo.blockSignals(False)

    def _show_help(self) -> None:
        dialog = GraphPlotterHelpDialog(self)
        dialog.exec()

    def _export_current_view(self) -> None:
        if self._result is None:
            self._status_label.setText("Run a script before exporting a graph.")
            return

        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Graph",
            "graph_plotter_export.png",
            "Images (*.png *.jpg *.jpeg);;PDF (*.pdf)",
        )
        if not path:
            return

        try:
            self._canvas.export_current_view(path)
        except Exception as exc:  # noqa: BLE001
            self._status_label.setText(f"Export failed: {exc}")
            self._output.setPlainText(f"Export failed: {exc}")
            return

        self._status_label.setText(f"Exported current graph to {path}.")

    def _on_tick(self) -> None:
        if self._result is None or self._result.playback is None or not self._playing:
            return

        frame_count = len(self._result.playback.frame_axis)
        if frame_count <= 1:
            self._playing = False
            self._update_play_button()
            return

        self._playback_index = min(frame_count - 1, self._playback_index + self._playback_step)
        self._canvas.set_playback_index(self._playback_index)
        if self._playback_index >= frame_count - 1:
            self._playing = False
            self._update_play_button()

    def refresh_theme(self) -> None:
        self._apply_matplotlib_theme()

        self._editor_panel.setStyleSheet(DS.card_style())
        self._canvas_card.setStyleSheet(DS.card_style())
        self._output_panel.setStyleSheet(DS.card_style())

        title_font = QFont(_font_family(DS.FONT_DISPLAY), DS.FONT_LARGE)
        body_font = QFont(_font_family(DS.FONT_PRIMARY), DS.FONT_NORMAL)
        mono_font = QFont(_font_family(DS.FONT_MONO), DS.FONT_SMALL)

        for label in (
            self._editor_title,
            self._canvas_title,
            self._output_title,
        ):
            label.setFont(title_font)
            label.setStyleSheet(
                DS.label_style(size=DS.FONT_LARGE, colour=DS.TEXT, weight=DS.WEIGHT_SEMIBOLD)
            )

        for label in (
            self._example_label,
            self._view_label,
            self._hint_label,
            self._status_label,
        ):
            label.setFont(body_font)
            label.setStyleSheet(DS.label_style(size=DS.FONT_NORMAL, colour=DS.TEXT_SECONDARY))

        self._example_combo.setStyleSheet(DS.input_style())
        self._view_combo.setStyleSheet(DS.input_style())
        self._editor.setFont(mono_font)
        self._editor.setStyleSheet(DS.input_style())
        self._output.setFont(mono_font)
        self._output.setStyleSheet(DS.input_style())

        self._load_button.setStyleSheet(DS.button_style(variant="ghost"))
        self._run_button.setStyleSheet(DS.button_style(variant="default"))
        self._reset_button.setStyleSheet(DS.button_style(variant="ghost"))
        self._export_button.setStyleSheet(DS.button_style(variant="outline"))
        self._help_button.setStyleSheet(DS.button_style(variant="ghost"))
        self._update_play_button()
        self._canvas.refresh_theme()

    def _update_play_button(self) -> None:
        if self._result is None or self._result.playback is None:
            self._play_button.setEnabled(False)
            self._play_button.setText("Play")
            self._play_button.setStyleSheet(DS.button_style(variant="outline"))
            return

        self._play_button.setEnabled(True)
        if self._playing:
            self._play_button.setText("Pause")
            self._play_button.setStyleSheet(DS.button_style(variant="default"))
        elif self._playback_index >= len(self._result.playback.frame_axis) - 1:
            self._play_button.setText("Replay")
            self._play_button.setStyleSheet(DS.button_style(variant="outline"))
        else:
            self._play_button.setText("Play")
            self._play_button.setStyleSheet(DS.button_style(variant="outline"))

    def _format_output(self, result: ScriptExecutionResult) -> str:
        sections = [
            "SUMMARY",
            *result.summary_lines,
            "",
            "SOLVER",
            result.textual_output,
            "",
            "AST",
            result.ast_text,
            "",
            "TOKENS",
            result.token_text,
        ]
        return "\n".join(sections)

    def _apply_matplotlib_theme(self) -> None:
        try:
            import matplotlib

            matplotlib.rcParams.update(ThemeManager.matplotlib_params())
        except Exception:
            return

    def _on_theme_changed(self, mode: str) -> None:
        self.refresh_theme()

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self._timer.stop()
        ThemeManager.remove_observer(self._on_theme_changed)
        super().closeEvent(event)


__all__ = ["ChemistrYScriptLabWidget"]

