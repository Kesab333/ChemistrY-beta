"""Atomic structure simulation widget with resilient rendering and export."""

from __future__ import annotations

import logging
import math
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PyQt6.QtCore import (
    QEasingCurve,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    QThread,
    QTimer,
    QVariantAnimation,
    Qt,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QAction,
    QColor,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
    QPolygonF,
    QRadialGradient,
    QWheelEvent,
)
from PyQt6.QtPrintSupport import QPrinter
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from core.design_system import DS
from core.runtime_session import (
    get_runtime_session,
    lock_renderer_to_compatibility,
    mark_startup_time,
    note_renderer_exception,
    set_renderer_mode,
)
from modules.chemistry.hardware_profile import get_process_memory_bytes
from modules.chemistry.periodic_table_service import (
    ChemistryPeriodicTableService,
    ElementLoadFailure,
    estimate_export_size,
)


try:
    from PyQt6.QtOpenGLWidgets import QOpenGLWidget
except ImportError:  # pragma: no cover - platform dependent import
    QOpenGLWidget = None


log = logging.getLogger("ChemistrY.chemistry.atomic_structure")

SHELL_NAMES = ("K", "L", "M", "N", "O", "P", "Q")
SPEED_OPTIONS = ("very_slow", "medium", "fast")
SPEED_FACTORS = {
    "very_slow": 0.25,
    "medium": 1.0,
    "fast": 2.0,
}


@dataclass(slots=True)
class AtomSelection:
    """Current single-selection payload for electron or shell."""

    kind: str
    shell_index: int
    electron_index: int | None
    tooltip_text: str
    info_text: str
    screen_pos: tuple[float, float]


@dataclass(slots=True)
class AtomSceneSnapshot:
    """Serializable render snapshot used by exporters."""

    element: dict[str, Any]
    rotation_y: float
    rotation_x: float
    zoom: float
    pan_x: float
    pan_y: float
    motion_phase: float
    display: dict[str, bool]
    nucleus_blend: float
    scene_opacity: float
    selection_kind: str | None
    selection_shell: int | None
    selection_electron: int | None
    minimal_effects: bool
    low_capability: bool
    compatibility_mode: bool


@dataclass(slots=True)
class ShellGeometry:
    """Projected geometry for a single shell."""

    shell_index: int
    points: list[QPointF]
    label_pos: QPointF


@dataclass(slots=True)
class ElectronGeometry:
    """Projected geometry for a single electron."""

    shell_index: int
    electron_index: int
    point: QPointF
    radius: float
    label: str


class AdaptiveFrameScheduler(QWidget):
    """Adaptive frame timer that aims for 60 FPS without queuing work."""

    def __init__(
        self,
        callback,
        *,
        initial_interval_ms: int = 16,
        minimum_interval_ms: int = 16,
        maximum_interval_ms: int = 33,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._callback = callback
        self._minimum_interval_ms = minimum_interval_ms
        self._maximum_interval_ms = maximum_interval_ms
        self._interval_ms = max(minimum_interval_ms, min(initial_interval_ms, maximum_interval_ms))
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._last_tick = time.perf_counter()
        self._in_flight = False
        self._frame_samples: list[float] = []
        self._target_samples: list[float] = []

    def start(self) -> None:
        self._last_tick = time.perf_counter()
        self._timer.start(self._interval_ms)

    def stop(self) -> None:
        self._timer.stop()

    def set_minimum_interval(self, interval_ms: int) -> None:
        self._minimum_interval_ms = interval_ms
        self._interval_ms = max(self._interval_ms, interval_ms)
        if self._timer.isActive():
            self._timer.start(self._interval_ms)

    def consume_average_frame_time(self) -> float | None:
        if not self._frame_samples:
            return None
        average = sum(self._frame_samples) / len(self._frame_samples)
        self._frame_samples.clear()
        return average

    def _tick(self) -> None:
        if self._in_flight:
            return
        self._in_flight = True
        now = time.perf_counter()
        dt = now - self._last_tick
        self._last_tick = now
        started_at = time.perf_counter()
        try:
            self._callback(dt)
        finally:
            elapsed_ms = (time.perf_counter() - started_at) * 1000.0
            self._frame_samples.append(elapsed_ms)
            self._target_samples.append(elapsed_ms)
            if len(self._target_samples) > 20:
                self._target_samples = self._target_samples[-20:]
            self._retune_interval()
            self._in_flight = False

    def _retune_interval(self) -> None:
        average = sum(self._target_samples) / len(self._target_samples)
        new_interval = self._minimum_interval_ms
        if average > 26.0:
            new_interval = self._maximum_interval_ms
        elif average > 18.0:
            new_interval = max(self._minimum_interval_ms, 25)
        if new_interval == self._interval_ms:
            return
        self._interval_ms = new_interval
        if self._timer.isActive():
            self._timer.start(self._interval_ms)


class ExportWorker(QThread):
    """Background exporter that stages output in temporary files."""

    completed = pyqtSignal(object)
    failed = pyqtSignal(str)
    cancelled = pyqtSignal()

    def __init__(
        self,
        snapshot: AtomSceneSnapshot,
        resolution: QSize,
        *,
        export_mode: str,
        final_path: Path | None = None,
    ) -> None:
        super().__init__()
        self._snapshot = snapshot
        self._resolution = resolution
        self._export_mode = export_mode
        self._final_path = final_path
        self._cancel_requested = False
        self._temp_path: Path | None = None

    def cancel(self) -> None:
        self._cancel_requested = True

    def cleanup_temp(self) -> None:
        if self._temp_path is None:
            return
        try:
            self._temp_path.unlink(missing_ok=True)
        except OSError:
            pass

    def run(self) -> None:
        try:
            if self._export_mode == "clipboard":
                image = render_export_image(self._snapshot, self._resolution, self._is_cancelled)
                if self._is_cancelled():
                    self.cancelled.emit()
                    return
                self.completed.emit(image)
                return

            if self._final_path is None:
                raise ValueError("File export requires a target path")
            self._temp_path = Path(str(self._final_path) + ".tmp")

            if self._export_mode in {"png", "jpeg"}:
                image = render_export_image(self._snapshot, self._resolution, self._is_cancelled)
                if self._is_cancelled():
                    self.cleanup_temp()
                    self.cancelled.emit()
                    return
                fmt = "PNG" if self._export_mode == "png" else "JPEG"
                if not image.save(str(self._temp_path), fmt):
                    raise OSError(f"Failed to write {fmt} export")
                if self._is_cancelled():
                    self.cleanup_temp()
                    self.cancelled.emit()
                    return
                os.replace(self._temp_path, self._final_path)
                self.completed.emit(str(self._final_path))
                return

            if self._export_mode == "pdf":
                printer = QPrinter(QPrinter.PrinterMode.HighResolution)
                printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
                printer.setOutputFileName(str(self._temp_path))
                printer.setFullPage(True)
                painter = QPainter(printer)
                target = printer.pageRect(QPrinter.Unit.DevicePixel)
                render_export_scene(
                    painter,
                    QRectF(0.0, 0.0, float(target.width()), float(target.height())),
                    self._snapshot,
                    self._is_cancelled,
                )
                painter.end()
                if self._is_cancelled():
                    self.cleanup_temp()
                    self.cancelled.emit()
                    return
                os.replace(self._temp_path, self._final_path)
                self.completed.emit(str(self._final_path))
                return

            raise ValueError(f"Unsupported export mode: {self._export_mode}")
        except Exception as exc:  # noqa: BLE001
            self.cleanup_temp()
            if self._cancel_requested:
                self.cancelled.emit()
            else:
                self.failed.emit(str(exc))

    def _is_cancelled(self) -> bool:
        return self._cancel_requested or self.isInterruptionRequested()


class CompatibilityAtomView(QWidget):
    """2D compatibility renderer used when OpenGL is unavailable or unstable."""

    def __init__(self, owner: "AtomicStructureSimulationWidget") -> None:
        super().__init__(owner)
        self._owner = owner
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self._owner.draw_scene(painter, self.rect(), interactive=True)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        self._owner.handle_canvas_mouse_press(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        self._owner.handle_canvas_mouse_move(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        self._owner.handle_canvas_mouse_release(event)

    def wheelEvent(self, event: QWheelEvent) -> None:  # type: ignore[override]
        self._owner.handle_canvas_wheel(event)


if QOpenGLWidget is not None:
    class OpenGLAtomView(QOpenGLWidget):
        """OpenGL-backed renderer that falls back safely on repeated failures."""

        def __init__(self, owner: "AtomicStructureSimulationWidget") -> None:
            super().__init__(owner)
            self._owner = owner
            self.setMouseTracking(True)
            self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        def initializeGL(self) -> None:  # type: ignore[override]
            mark_startup_time("renderer_init")
            self._owner.on_renderer_initialized("OpenGL")

        def paintGL(self) -> None:  # type: ignore[override]
            try:
                painter = QPainter(self)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                self._owner.draw_scene(painter, self.rect(), interactive=True)
            except Exception as exc:  # noqa: BLE001
                self._owner.handle_renderer_exception(exc)

        def mousePressEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
            self._owner.handle_canvas_mouse_press(event)

        def mouseMoveEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
            self._owner.handle_canvas_mouse_move(event)

        def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
            self._owner.handle_canvas_mouse_release(event)

        def wheelEvent(self, event: QWheelEvent) -> None:  # type: ignore[override]
            self._owner.handle_canvas_wheel(event)


class AtomicStructureSimulationWidget(QWidget):
    """Interactive atomic-structure simulation with operational safeguards."""

    element_changed = pyqtSignal(object)
    back_to_dashboard_requested = pyqtSignal()

    def __init__(self, service: ChemistryPeriodicTableService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._service = service
        settings = self._service.settings_store.get_section("atomic_structure")
        self._display_settings = dict(settings.get("display", {}))
        self._auto_rotation_enabled = bool(settings.get("auto_rotation", True))
        self._speed_key = str(settings.get("electron_speed", "medium"))
        if self._speed_key not in SPEED_OPTIONS:
            self._speed_key = "medium"
        self._sound_enabled = bool(settings.get("sound_enabled", True))
        self._sound_volume = float(settings.get("sound_volume", 0.7))
        self._paused = False
        self._current_element: dict[str, Any] | None = None
        self._current_selection: AtomSelection | None = None
        self._current_request_id: str | None = None
        self._last_geometry: dict[str, Any] = {}
        self._motion_phase = 0.0
        self._rotation_y = 0.0
        self._rotation_x = 18.0
        self._zoom = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self._scene_opacity = 1.0
        self._nucleus_blend = 1.0 if self._display_settings.get("nucleus_detail") else 0.0
        self._nucleus_target = self._nucleus_blend
        self._active_drag_mode: str | None = None
        self._last_drag_pos: QPoint | None = None
        self._auto_rotation_suspended = False
        self._render_exception_count = 0
        self._dashboard_state = None
        self._export_worker: ExportWorker | None = None
        self._export_cancel_timer: QTimer | None = None
        self._export_abandoned = False
        self._load_failed = False
        runtime = get_runtime_session()
        profile = self._service.hardware_profile()
        self._low_capability = bool(runtime.safe_mode.enabled or profile.low_capability)
        self._minimal_effects = bool(runtime.safe_mode.minimal_visual_effects or self._low_capability)
        self._scheduler = AdaptiveFrameScheduler(
            self._advance_frame,
            initial_interval_ms=runtime.safe_mode.reduced_animation_interval_ms if runtime.safe_mode.enabled or self._low_capability else 16,
            minimum_interval_ms=runtime.safe_mode.reduced_animation_interval_ms if runtime.safe_mode.enabled or self._low_capability else 16,
            maximum_interval_ms=33,
            parent=self,
        )
        self._auto_rotation_resume_timer = QTimer(self)
        self._auto_rotation_resume_timer.setSingleShot(True)
        self._auto_rotation_resume_timer.setInterval(2000)
        self._auto_rotation_resume_timer.timeout.connect(self._resume_auto_rotation_after_interaction)
        self._health_timer = QTimer(self)
        self._health_timer.setInterval(30000)
        self._health_timer.timeout.connect(self._log_health_metrics)
        self._fade_animation = QVariantAnimation(self)
        self._fade_animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._fade_animation.valueChanged.connect(self._on_fade_value_changed)
        self._fade_animation.finished.connect(self._on_fade_finished)
        self._pending_payload: dict[str, Any] | None = None
        self._fade_phase = "idle"
        self._suppress_selector_change = False
        self._canvas_widget: QWidget | None = None
        self._build_ui()
        self._populate_element_selector()
        self._install_renderer()
        self._scheduler.start()
        self._health_timer.start()

        self._service.loader.load_started.connect(self._on_load_started)
        self._service.loader.load_slow.connect(self._on_load_slow)
        self._service.loader.load_succeeded.connect(self._on_load_succeeded)
        self._service.loader.load_failed.connect(self._on_load_failed)

    def set_dashboard_state(self, state) -> None:
        self._dashboard_state = state

    def load_element(self, identifier: str) -> None:
        self._load_failed = False
        self._set_error_visible(False)
        self._current_request_id = self._service.loader.load(identifier)

    def shutdown(self) -> None:
        self._health_timer.stop()
        self._scheduler.stop()
        try:
            self._service.loader.load_started.disconnect(self._on_load_started)
            self._service.loader.load_slow.disconnect(self._on_load_slow)
            self._service.loader.load_succeeded.disconnect(self._on_load_succeeded)
            self._service.loader.load_failed.disconnect(self._on_load_failed)
        except (TypeError, RuntimeError):
            pass
        self._cancel_export(wait_for_completion=True)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # type: ignore[override]
        if event.key() == Qt.Key.Key_Escape:
            self._clear_selection()
            event.accept()
            return
        super().keyPressEvent(event)

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self._layout_overlays()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(DS.GAP)

        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(0, 0, 0, 0)
        top_bar.setSpacing(DS.GAP)
        top_bar.addWidget(QLabel("Element:"))

        self._element_selector = QComboBox()
        self._element_selector.currentIndexChanged.connect(self._on_element_selector_changed)
        self._element_selector.setMinimumWidth(220)
        top_bar.addWidget(self._element_selector)

        self._renderer_mode_label = QLabel("Renderer: Initializing")
        self._renderer_mode_label.setStyleSheet(DS.label_style(size=12, colour=DS.TEXT_SECONDARY))
        top_bar.addWidget(self._renderer_mode_label)
        top_bar.addStretch(1)

        self._export_button = QPushButton("Export")
        self._export_button.setStyleSheet(DS.button_style(variant="outline"))
        export_menu = QMenu(self)
        for label, mode in (
            ("Save as PNG", "png"),
            ("Save as JPEG", "jpeg"),
            ("Export as PDF", "pdf"),
            ("Copy to Clipboard", "clipboard"),
        ):
            action = QAction(label, self)
            action.triggered.connect(lambda _checked=False, m=mode: self._begin_export_flow(m))
            export_menu.addAction(action)
        self._export_button.setMenu(export_menu)

        self._cancel_export_button = QPushButton("Cancel Export")
        self._cancel_export_button.setStyleSheet(DS.button_style(variant="danger"))
        self._cancel_export_button.clicked.connect(lambda: self._cancel_export(wait_for_completion=False))
        self._cancel_export_button.hide()

        top_bar.addWidget(self._export_button)
        top_bar.addWidget(self._cancel_export_button)
        root.addLayout(top_bar)

        self._status_banner = QLabel("")
        self._status_banner.hide()
        self._status_banner.setStyleSheet(
            f"background: {DS.ACCENT_GLOW}; color: {DS.ACCENT}; border: 1px solid {DS.ACCENT}; border-radius: 8px; padding: 8px 12px;"
        )
        root.addWidget(self._status_banner)

        self._body_stack = QSplitter(Qt.Orientation.Vertical)
        self._body_stack.setChildrenCollapsible(False)
        self._simulation_host = QWidget()
        self._error_host = QWidget()
        self._body_stack.addWidget(self._simulation_host)
        self._body_stack.addWidget(self._error_host)
        self._body_stack.setSizes([1000, 0])
        root.addWidget(self._body_stack, stretch=1)

        main_layout = QHBoxLayout(self._simulation_host)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(DS.GAP)
        main_layout.addWidget(self._build_controls_panel())

        self._visual_splitter = QSplitter(Qt.Orientation.Horizontal)
        self._visual_splitter.setChildrenCollapsible(False)
        self._canvas_container = QFrame()
        self._canvas_container.setStyleSheet(DS.card_style())
        self._canvas_layout = QVBoxLayout(self._canvas_container)
        self._canvas_layout.setContentsMargins(0, 0, 0, 0)
        self._canvas_layout.setSpacing(0)
        self._visual_splitter.addWidget(self._canvas_container)
        self._visual_splitter.addWidget(self._build_info_panel())
        self._visual_splitter.setSizes([900, 300])
        main_layout.addWidget(self._visual_splitter, stretch=1)

        self._build_canvas_overlays()
        self._build_error_screen()

    def _build_controls_panel(self) -> QWidget:
        panel = QFrame()
        panel.setFixedWidth(280)
        panel.setStyleSheet(DS.card_style())
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        title = QLabel("Controls")
        title.setStyleSheet(DS.label_style(size=14, colour=DS.ACCENT, weight=700))
        layout.addWidget(title)

        self._auto_rotation_toggle = QCheckBox("Auto Rotation")
        self._auto_rotation_toggle.setChecked(self._auto_rotation_enabled)
        self._auto_rotation_toggle.toggled.connect(self._on_auto_rotation_toggled)
        layout.addWidget(self._auto_rotation_toggle)

        speed_label = QLabel("Electron Speed")
        speed_label.setStyleSheet(DS.label_style(size=12, colour=DS.TEXT_SECONDARY))
        layout.addWidget(speed_label)
        self._speed_slider = QSlider(Qt.Orientation.Horizontal)
        self._speed_slider.setRange(0, 2)
        self._speed_slider.setValue(SPEED_OPTIONS.index(self._speed_key))
        self._speed_slider.valueChanged.connect(self._on_speed_slider_changed)
        layout.addWidget(self._speed_slider)
        speed_caption = QLabel("Very Slow      Medium      Fast")
        speed_caption.setStyleSheet(DS.label_style(size=11, colour=DS.TEXT_SECONDARY))
        layout.addWidget(speed_caption)

        self._pause_button = QPushButton("Pause")
        self._pause_button.setStyleSheet(DS.button_style(variant="outline"))
        self._pause_button.clicked.connect(self._toggle_pause)
        layout.addWidget(self._pause_button)

        self._reset_button = QPushButton("Reset View")
        self._reset_button.setStyleSheet(DS.button_style(variant="outline"))
        self._reset_button.clicked.connect(self._reset_view)
        layout.addWidget(self._reset_button)

        display_title = QLabel("Display Settings")
        display_title.setStyleSheet(DS.label_style(size=14, colour=DS.ACCENT, weight=700))
        layout.addSpacing(8)
        layout.addWidget(display_title)

        self._display_toggles: dict[str, QCheckBox] = {}
        for label, key in (
            ("Nucleus Detail", "nucleus_detail"),
            ("Electron Labels", "electron_labels"),
            ("Shell Labels", "shell_labels"),
            ("Particle Counts", "particle_counts"),
            ("Orbit Visibility", "orbit_visibility"),
        ):
            checkbox = QCheckBox(label)
            checkbox.setChecked(bool(self._display_settings.get(key)))
            checkbox.toggled.connect(lambda checked, toggle_key=key: self._on_display_toggle_changed(toggle_key, checked))
            layout.addWidget(checkbox)
            self._display_toggles[key] = checkbox

        layout.addStretch(1)
        return panel

    def _build_info_panel(self) -> QWidget:
        panel = QFrame()
        panel.setMinimumWidth(260)
        panel.setMaximumWidth(420)
        panel.setStyleSheet(DS.card_style())
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(10)

        title = QLabel("Selection Info")
        title.setStyleSheet(DS.label_style(size=14, colour=DS.ACCENT, weight=700))
        layout.addWidget(title)

        self._info_content = QLabel("No object selected")
        self._info_content.setWordWrap(True)
        self._info_content.setStyleSheet(DS.label_style(size=13, colour=DS.TEXT_PRIMARY))
        layout.addWidget(self._info_content)
        layout.addStretch(1)
        return panel

    def _build_canvas_overlays(self) -> None:
        self._tooltip_label = QLabel(self._canvas_container)
        self._tooltip_label.hide()
        self._tooltip_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._tooltip_label.setStyleSheet(
            f"background: {DS.SURFACE_OVERLAY}; color: {DS.TEXT_PRIMARY}; border: 1px solid {DS.BORDER}; border-radius: 8px; padding: 8px 10px;"
        )

        self._particle_counts_label = QLabel(self._canvas_container)
        self._particle_counts_label.hide()
        self._particle_counts_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._particle_counts_label.setStyleSheet(
            f"background: {DS.SURFACE_OVERLAY}; color: {DS.TEXT_PRIMARY}; border: 1px solid {DS.BORDER}; border-radius: 8px; padding: 8px 10px;"
        )

        self._loading_overlay = QFrame(self._canvas_container)
        self._loading_overlay.hide()
        self._loading_overlay.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._loading_overlay.setStyleSheet(
            f"background: {DS.SURFACE_OVERLAY}E6; border: 1px solid {DS.BORDER}; border-radius: 10px;"
        )
        loading_layout = QVBoxLayout(self._loading_overlay)
        loading_layout.setContentsMargins(16, 16, 16, 16)
        loading_layout.setSpacing(8)
        loading_label = QLabel("Loading element...")
        loading_label.setStyleSheet(DS.label_style(size=12, colour=DS.TEXT_PRIMARY))
        loading_spinner = QProgressBar()
        loading_spinner.setRange(0, 0)
        loading_spinner.setTextVisible(False)
        loading_spinner.setFixedWidth(180)
        loading_layout.addWidget(loading_label, alignment=Qt.AlignmentFlag.AlignCenter)
        loading_layout.addWidget(loading_spinner, alignment=Qt.AlignmentFlag.AlignCenter)

    def _build_error_screen(self) -> None:
        layout = QVBoxLayout(self._error_host)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(16)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title = QLabel("Unable to load element data.")
        title.setStyleSheet(DS.label_style(size=18, colour=DS.DANGER, weight=700))
        layout.addWidget(title, alignment=Qt.AlignmentFlag.AlignCenter)

        subtitle = QLabel("The selected element could not be prepared safely.")
        subtitle.setStyleSheet(DS.label_style(size=13, colour=DS.TEXT_SECONDARY))
        layout.addWidget(subtitle, alignment=Qt.AlignmentFlag.AlignCenter)

        actions = QHBoxLayout()
        actions.setSpacing(12)
        retry = QPushButton("Retry")
        retry.setStyleSheet(DS.button_style(variant="outline"))
        retry.clicked.connect(self._retry_failed_load)
        back = QPushButton("Back to Periodic Table")
        back.setStyleSheet(DS.button_style(variant="outline"))
        back.clicked.connect(self.back_to_dashboard_requested.emit)
        actions.addWidget(retry)
        actions.addWidget(back)
        layout.addLayout(actions)

    def _set_error_visible(self, visible: bool) -> None:
        self._body_stack.setSizes([0, 1000] if visible else [1000, 0])

    def _populate_element_selector(self) -> None:
        self._suppress_selector_change = True
        self._element_selector.clear()
        for element in self._service.repo.list_elements():
            self._element_selector.addItem(
                f"{element['name']} ({element['symbol']})",
                str(element["symbol"]),
            )
        self._suppress_selector_change = False

    def on_renderer_initialized(self, mode: str) -> None:
        set_renderer_mode(mode)
        self._renderer_mode_label.setText(f"Renderer: {mode}")
        log.info("Renderer mode: %s", mode)

    def handle_renderer_exception(self, exc: Exception) -> None:
        self._render_exception_count += 1
        log.warning("Renderer exception: %s", exc)
        if note_renderer_exception():
            self._activate_compatibility_mode(
                reason="unstable_renderer",
                message="3D acceleration unstable — switching to compatibility mode.",
            )

    def _install_renderer(self) -> None:
        while self._canvas_layout.count():
            item = self._canvas_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        runtime = get_runtime_session()
        if runtime.renderer_lock.opengl_disabled_for_session or QOpenGLWidget is None:
            self._canvas_widget = CompatibilityAtomView(self)
            self._canvas_layout.addWidget(self._canvas_widget)
            self.on_renderer_initialized("Compatibility")
            self._layout_overlays()
            return

        try:
            self._canvas_widget = OpenGLAtomView(self)  # type: ignore[misc]
            self._canvas_layout.addWidget(self._canvas_widget)
            set_renderer_mode("OpenGL")
            self._renderer_mode_label.setText("Renderer: OpenGL")
            log.info("Renderer mode: OpenGL")
        except Exception as exc:  # noqa: BLE001
            log.warning("OpenGL renderer setup failed: %s", exc)
            self._activate_compatibility_mode(
                reason="renderer_setup_failed",
                message="3D acceleration unavailable — using compatibility mode.",
            )
        self._layout_overlays()

    def _activate_compatibility_mode(self, *, reason: str, message: str) -> None:
        if not get_runtime_session().renderer_lock.opengl_disabled_for_session:
            lock_renderer_to_compatibility(reason)
        self._minimal_effects = True
        self._low_capability = True
        self._scheduler.set_minimum_interval(33)
        self._show_status_banner(message)
        if not isinstance(self._canvas_widget, CompatibilityAtomView):
            self._install_renderer()

    def _show_status_banner(self, message: str) -> None:
        self._status_banner.setText(message)
        self._status_banner.show()
        QTimer.singleShot(5000, self._status_banner.hide)

    def _layout_overlays(self) -> None:
        canvas_rect = self._canvas_container.rect()
        self._particle_counts_label.adjustSize()
        self._particle_counts_label.move(
            canvas_rect.width() - self._particle_counts_label.width() - 16,
            16,
        )
        self._loading_overlay.resize(240, 100)
        self._loading_overlay.move(
            max(12, (canvas_rect.width() - self._loading_overlay.width()) // 2),
            max(12, (canvas_rect.height() - self._loading_overlay.height()) // 2),
        )

    def _on_element_selector_changed(self, index: int) -> None:
        if self._suppress_selector_change or index < 0:
            return
        symbol = self._element_selector.itemData(index)
        if isinstance(symbol, str) and symbol:
            self.load_element(symbol)

    def _on_load_started(self, request_id: str) -> None:
        if request_id != self._current_request_id:
            return
        self._loading_overlay.hide()
        self._status_banner.hide()

    def _on_load_slow(self, request_id: str) -> None:
        if request_id != self._current_request_id:
            return
        self._loading_overlay.show()
        self._layout_overlays()

    def _on_load_succeeded(self, request_id: str, payload: object) -> None:
        if request_id != self._current_request_id or not isinstance(payload, dict):
            return
        self._loading_overlay.hide()
        self._set_error_visible(False)
        new_symbol = str(payload.get("symbol", ""))
        element_changed = self._current_element is not None and str(self._current_element.get("symbol")) != new_symbol
        if element_changed:
            self._reset_for_new_element_switch()
            self._pending_payload = payload
            self._fade_phase = "fading_out"
            self._fade_animation.stop()
            self._fade_animation.setDuration(120)
            self._fade_animation.setStartValue(self._scene_opacity)
            self._fade_animation.setEndValue(0.0)
            self._fade_animation.start()
            return
        self._apply_loaded_element(payload)

    def _on_load_failed(self, failure: object) -> None:
        if not isinstance(failure, ElementLoadFailure):
            return
        if failure.request_id != self._current_request_id:
            return
        self._loading_overlay.hide()
        self._load_failed = True
        self._set_error_visible(True)

    def _retry_failed_load(self) -> None:
        symbol = self._element_selector.currentData()
        if isinstance(symbol, str):
            self.load_element(symbol)

    def handle_canvas_mouse_press(self, event: QMouseEvent) -> None:
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        if event.button() == Qt.MouseButton.LeftButton:
            self._active_drag_mode = "rotate"
            self._last_drag_pos = event.position().toPoint()
            self._pause_auto_rotation_for_interaction()
            if not self._handle_selection_click(event.position()):
                self._clear_selection()
        elif event.button() == Qt.MouseButton.RightButton:
            self._active_drag_mode = "pan"
            self._last_drag_pos = event.position().toPoint()
            self._pause_auto_rotation_for_interaction()

    def handle_canvas_mouse_move(self, event: QMouseEvent) -> None:
        if self._active_drag_mode is None or self._last_drag_pos is None:
            return
        current_pos = event.position().toPoint()
        delta = current_pos - self._last_drag_pos
        self._last_drag_pos = current_pos
        if self._active_drag_mode == "rotate":
            self._rotation_y += delta.x() * 0.55
            self._rotation_x = max(-70.0, min(70.0, self._rotation_x + delta.y() * 0.35))
        elif self._active_drag_mode == "pan":
            self._pan_x += delta.x()
            self._pan_y += delta.y()
        if self._canvas_widget is not None:
            self._canvas_widget.update()

    def handle_canvas_mouse_release(self, event: QMouseEvent) -> None:
        if event.button() in {Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton}:
            self._active_drag_mode = None
            self._last_drag_pos = None
            self._auto_rotation_resume_timer.start()

    def handle_canvas_wheel(self, event: QWheelEvent) -> None:
        delta = event.angleDelta().y()
        self._zoom = min(1.6, max(0.7, round(self._zoom + (0.08 if delta > 0 else -0.08), 2)))
        if self._canvas_widget is not None:
            self._canvas_widget.update()

    def draw_scene(self, painter: QPainter, rect: QRect | QRectF, *, interactive: bool) -> None:
        rectf = QRectF(rect)
        painter.fillRect(rectf, QColor(DS.CANVAS_BG))
        painter.save()
        painter.setOpacity(self._scene_opacity)
        snapshot = self._snapshot()
        geometry = self._build_geometry(rectf, snapshot)
        self._paint_shells(painter, geometry, snapshot)
        self._paint_nucleus(painter, geometry, snapshot)
        self._paint_electrons(painter, geometry, snapshot)
        painter.restore()
        if interactive:
            self._last_geometry = geometry
            self._update_tooltip_position()

    def _snapshot(self) -> AtomSceneSnapshot:
        selection = self._current_selection
        return AtomSceneSnapshot(
            element=dict(self._current_element or {}),
            rotation_y=self._rotation_y,
            rotation_x=self._rotation_x,
            zoom=self._zoom,
            pan_x=self._pan_x,
            pan_y=self._pan_y,
            motion_phase=self._motion_phase,
            display=dict(self._display_settings),
            nucleus_blend=self._nucleus_blend,
            scene_opacity=self._scene_opacity,
            selection_kind=selection.kind if selection else None,
            selection_shell=selection.shell_index if selection else None,
            selection_electron=selection.electron_index if selection else None,
            minimal_effects=self._minimal_effects,
            low_capability=self._low_capability,
            compatibility_mode=isinstance(self._canvas_widget, CompatibilityAtomView),
        )

    def _advance_frame(self, dt: float) -> None:
        if self._current_element is not None and not self._paused:
            if self._auto_rotation_enabled and not self._auto_rotation_suspended:
                self._rotation_y += (360.0 / 22.0) * dt
            self._motion_phase += dt * 0.85
            if self._nucleus_blend < self._nucleus_target:
                self._nucleus_blend = min(self._nucleus_target, self._nucleus_blend + dt * 4.0)
            elif self._nucleus_blend > self._nucleus_target:
                self._nucleus_blend = max(self._nucleus_target, self._nucleus_blend - dt * 4.0)
        self._update_particle_counts_overlay()
        if self._canvas_widget is not None:
            self._canvas_widget.update()

    def _pause_auto_rotation_for_interaction(self) -> None:
        self._auto_rotation_suspended = True
        self._auto_rotation_resume_timer.stop()

    def _resume_auto_rotation_after_interaction(self) -> None:
        self._auto_rotation_suspended = False

    def _reset_view(self) -> None:
        self._rotation_y = 0.0
        self._rotation_x = 18.0
        self._zoom = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        if self._canvas_widget is not None:
            self._canvas_widget.update()

    def _on_auto_rotation_toggled(self, checked: bool) -> None:
        self._auto_rotation_enabled = checked
        self._persist_atomic_settings()

    def _on_speed_slider_changed(self, value: int) -> None:
        self._speed_key = SPEED_OPTIONS[max(0, min(value, len(SPEED_OPTIONS) - 1))]
        self._persist_atomic_settings()

    def _toggle_pause(self) -> None:
        self._paused = not self._paused
        self._pause_button.setText("Resume" if self._paused else "Pause")

    def _on_display_toggle_changed(self, key: str, checked: bool) -> None:
        self._display_settings[key] = checked
        if key == "nucleus_detail":
            self._nucleus_target = 1.0 if checked else 0.0
        self._persist_atomic_settings()
        self._update_particle_counts_overlay()
        if self._canvas_widget is not None:
            self._canvas_widget.update()

    def _persist_atomic_settings(self) -> None:
        self._service.settings_store.update_section(
            "atomic_structure",
            {
                "auto_rotation": self._auto_rotation_enabled,
                "electron_speed": self._speed_key,
                "display": dict(self._display_settings),
                "sound_enabled": self._sound_enabled,
                "sound_volume": self._sound_volume,
            },
        )

    def _reset_for_new_element_switch(self) -> None:
        self._reset_view()
        self._clear_selection()
        self._speed_slider.blockSignals(True)
        self._speed_slider.setValue(SPEED_OPTIONS.index("medium"))
        self._speed_slider.blockSignals(False)
        self._speed_key = "medium"
        self._persist_atomic_settings()

    def _apply_loaded_element(self, payload: dict[str, Any]) -> None:
        self._current_element = dict(payload)
        self.element_changed.emit(dict(payload))
        self._service.settings_store.update_section(
            "periodic_table",
            {"last_selected_element": str(payload.get("symbol", "Fe"))},
        )
        self._suppress_selector_change = True
        index = self._element_selector.findData(str(payload.get("symbol")))
        if index >= 0:
            self._element_selector.setCurrentIndex(index)
        self._suppress_selector_change = False
        self._update_particle_counts_overlay()
        if self._canvas_widget is not None:
            self._canvas_widget.update()

    def _on_fade_value_changed(self, value: Any) -> None:
        self._scene_opacity = float(value)
        if self._canvas_widget is not None:
            self._canvas_widget.update()

    def _on_fade_finished(self) -> None:
        if self._fade_phase == "fading_out" and self._pending_payload is not None:
            payload = dict(self._pending_payload)
            self._pending_payload = None
            self._apply_loaded_element(payload)
            self._fade_phase = "fading_in"
            self._fade_animation.setDuration(120)
            self._fade_animation.setStartValue(0.0)
            self._fade_animation.setEndValue(1.0)
            self._fade_animation.start()
            return
        self._fade_phase = "idle"

    def _build_geometry(self, rect: QRectF, snapshot: AtomSceneSnapshot) -> dict[str, Any]:
        element = snapshot.element
        shells = list(element.get("shells", []))
        if not shells:
            return {"shells": [], "electrons": [], "nucleus": QPointF(rect.center()), "nucleus_radius": 24.0}

        scene_rect = rect.adjusted(24, 24, -24, -24)
        center = QPointF(scene_rect.center().x() + snapshot.pan_x, scene_rect.center().y() + snapshot.pan_y)
        base_radius = min(scene_rect.width(), scene_rect.height()) * 0.11
        shell_gap = max(28.0, min(scene_rect.width(), scene_rect.height()) * 0.07)
        shell_samples = 48 if snapshot.low_capability else 72
        shell_geometries: list[ShellGeometry] = []
        electron_geometries: list[ElectronGeometry] = []

        for shell_index, electron_count in enumerate(shells):
            radius = base_radius + shell_gap * shell_index
            tilt = math.radians((18, -22, 32, -14, 24, -28, 12)[shell_index % 7])
            ring_points: list[QPointF] = []
            for sample_index in range(shell_samples):
                angle = (sample_index / shell_samples) * math.tau
                x = math.cos(angle) * radius
                z = math.sin(angle) * radius
                y = z * math.sin(tilt)
                z = z * math.cos(tilt)
                ring_points.append(
                    _project_point(
                        x,
                        y,
                        z,
                        rotation_y=snapshot.rotation_y,
                        rotation_x=snapshot.rotation_x,
                        zoom=snapshot.zoom,
                        center=center,
                    )
                )
            shell_geometries.append(ShellGeometry(shell_index, ring_points, ring_points[0]))
            phase_offset = shell_index * 0.6
            for electron_index in range(int(electron_count)):
                angle = snapshot.motion_phase * SPEED_FACTORS.get(self._speed_key, 1.0)
                angle += phase_offset + (electron_index / max(int(electron_count), 1)) * math.tau
                x = math.cos(angle) * radius
                z = math.sin(angle) * radius
                y = z * math.sin(tilt)
                z = z * math.cos(tilt)
                electron_geometries.append(
                    ElectronGeometry(
                        shell_index,
                        electron_index,
                        _project_point(
                            x,
                            y,
                            z,
                            rotation_y=snapshot.rotation_y,
                            rotation_x=snapshot.rotation_x,
                            zoom=snapshot.zoom,
                            center=center,
                        ),
                        8.0 if shell_index == 0 else max(5.0, 8.0 - shell_index * 0.4),
                        f"e{sum(shells[:shell_index]) + electron_index + 1}",
                    )
                )

        return {
            "shells": shell_geometries,
            "electrons": electron_geometries,
            "nucleus": center,
            "nucleus_radius": max(16.0, min(scene_rect.width(), scene_rect.height()) * 0.045),
        }

    def _paint_shells(self, painter: QPainter, geometry: dict[str, Any], snapshot: AtomSceneSnapshot) -> None:
        for shell in geometry["shells"]:
            selected_shell = snapshot.selection_kind == "shell" and snapshot.selection_shell == shell.shell_index
            pen = QPen(QColor("#5B6D8C"))
            pen.setWidth(3 if selected_shell else 2)
            if snapshot.minimal_effects:
                pen.setColor(QColor("#45546C"))
            elif selected_shell:
                pen.setColor(QColor(DS.ACCENT))
            elif not snapshot.display.get("orbit_visibility", True):
                pen.setColor(QColor(0, 0, 0, 0))
            painter.setPen(pen)
            if len(shell.points) > 2:
                painter.drawPolyline(QPolygonF(shell.points))
            if snapshot.display.get("shell_labels", False):
                painter.setPen(QColor(DS.TEXT_SECONDARY))
                painter.drawText(shell.label_pos + QPointF(10.0, -8.0), SHELL_NAMES[shell.shell_index])

    def _paint_nucleus(self, painter: QPainter, geometry: dict[str, Any], snapshot: AtomSceneSnapshot) -> None:
        center: QPointF = geometry["nucleus"]
        radius = geometry["nucleus_radius"]
        if snapshot.nucleus_blend < 1.0:
            painter.save()
            painter.setOpacity(1.0 - snapshot.nucleus_blend)
            gradient = QRadialGradient(center, radius * 1.8)
            gradient.setColorAt(0.0, QColor("#F4D35E"))
            gradient.setColorAt(1.0, QColor("#E08E0B"))
            painter.setBrush(gradient)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(center, radius * 1.2, radius * 1.2)
            painter.restore()
        if snapshot.nucleus_blend <= 0.0:
            return
        painter.save()
        painter.setOpacity(snapshot.nucleus_blend)
        particle_count = min(24, int(snapshot.element.get("protons", 0)) + int(snapshot.element.get("neutrons", 0)))
        for index in range(particle_count):
            angle = (index / max(particle_count, 1)) * math.tau
            spread = radius * 0.55
            particle_center = QPointF(
                center.x() + math.cos(angle * 1.7) * spread * (0.4 + (index % 3) * 0.2),
                center.y() + math.sin(angle * 1.3) * spread * (0.4 + (index % 4) * 0.15),
            )
            particle_radius = max(4.0, radius * 0.22)
            colour = QColor("#E25A5A") if index % 2 == 0 else QColor("#4A90E2")
            painter.setBrush(colour)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(particle_center, particle_radius, particle_radius)
        painter.restore()

    def _paint_electrons(self, painter: QPainter, geometry: dict[str, Any], snapshot: AtomSceneSnapshot) -> None:
        selected_shell = snapshot.selection_shell if snapshot.selection_kind == "shell" else None
        selected_electron = snapshot.selection_electron if snapshot.selection_kind == "electron" else None
        for electron in geometry["electrons"]:
            is_selected = snapshot.selection_kind == "electron" and selected_electron == electron.electron_index
            in_selected_shell = selected_shell == electron.shell_index if selected_shell is not None else False
            alpha = 255
            radius = electron.radius
            if snapshot.selection_kind == "electron" and not is_selected:
                alpha = 135
            if in_selected_shell:
                radius += 2.0
            if is_selected:
                radius += 3.5
            painter.setPen(Qt.PenStyle.NoPen)
            if not snapshot.minimal_effects and (is_selected or in_selected_shell):
                painter.setBrush(QColor(167, 216, 255, 120))
                painter.drawEllipse(electron.point, radius + 6.0, radius + 6.0)
            painter.setBrush(QColor(95, 176, 255, alpha))
            painter.drawEllipse(electron.point, radius, radius)
            if snapshot.display.get("electron_labels", False):
                painter.setPen(QColor(DS.TEXT_SECONDARY))
                painter.drawText(electron.point + QPointF(radius + 4.0, -radius - 4.0), electron.label)

    def _handle_selection_click(self, position: QPointF) -> bool:
        if not self._current_element or not self._last_geometry:
            return False
        electrons: list[ElectronGeometry] = self._last_geometry.get("electrons", [])
        nearest_electron = None
        nearest_distance = 999999.0
        for electron in electrons:
            distance = _distance(position, electron.point)
            if distance <= electron.radius + 8.0 and distance < nearest_distance:
                nearest_distance = distance
                nearest_electron = electron
        if nearest_electron is not None:
            shell_name = SHELL_NAMES[nearest_electron.shell_index]
            energy_level = nearest_electron.shell_index + 1
            spin = "+1/2" if nearest_electron.electron_index % 2 == 0 else "-1/2"
            self._set_selection(
                AtomSelection(
                    "electron",
                    nearest_electron.shell_index,
                    nearest_electron.electron_index,
                    f"Electron: {nearest_electron.label}\nShell: {shell_name}\nEnergy Level: {energy_level}\nSpin: {spin}",
                    f"Electron {nearest_electron.label}\nShell: {shell_name}\nEnergy Level: {energy_level}\nSpin: {spin}",
                    (nearest_electron.point.x(), nearest_electron.point.y()),
                )
            )
            return True

        for shell in self._last_geometry.get("shells", []):
            distance = _distance_to_polyline(position, shell.points)
            if distance <= 8.0:
                electron_cap = 2 * ((shell.shell_index + 1) ** 2)
                self._set_selection(
                    AtomSelection(
                        "shell",
                        shell.shell_index,
                        None,
                        f"Shell: {SHELL_NAMES[shell.shell_index]}\nEnergy Level: {shell.shell_index + 1}\nMaximum Electrons: {electron_cap}",
                        f"Shell {SHELL_NAMES[shell.shell_index]}\nEnergy Level: {shell.shell_index + 1}\nMaximum Electrons: {electron_cap}",
                        (shell.label_pos.x(), shell.label_pos.y()),
                    )
                )
                return True
        return False

    def _set_selection(self, selection: AtomSelection | None) -> None:
        self._current_selection = selection
        if selection is None:
            self._tooltip_label.hide()
            self._info_content.setText("No object selected")
        else:
            self._tooltip_label.setText(selection.tooltip_text)
            self._tooltip_label.adjustSize()
            self._tooltip_label.show()
            self._info_content.setText(selection.info_text)
        if self._canvas_widget is not None:
            self._canvas_widget.update()

    def _clear_selection(self) -> None:
        self._set_selection(None)

    def _update_tooltip_position(self) -> None:
        if self._current_selection is None:
            self._tooltip_label.hide()
            return
        x, y = self._current_selection.screen_pos
        self._tooltip_label.adjustSize()
        self._tooltip_label.move(
            int(min(max(12.0, x + 18.0), self._canvas_container.width() - self._tooltip_label.width() - 12.0)),
            int(min(max(12.0, y + 18.0), self._canvas_container.height() - self._tooltip_label.height() - 12.0)),
        )
        self._tooltip_label.show()

    def _update_particle_counts_overlay(self) -> None:
        if not self._current_element or not self._display_settings.get("particle_counts", False):
            self._particle_counts_label.hide()
            return
        self._particle_counts_label.setText(
            f"Protons: {self._current_element.get('protons', 0)}\n"
            f"Neutrons: {self._current_element.get('neutrons', 0)}\n"
            f"Electrons: {self._current_element.get('electrons', 0)}"
        )
        self._particle_counts_label.adjustSize()
        self._particle_counts_label.show()
        self._layout_overlays()

    def _begin_export_flow(self, export_mode: str) -> None:
        if self._current_element is None or self._export_worker is not None:
            return
        resolution = _choose_export_resolution(self)
        if resolution is None:
            return
        final_path: Path | None = None
        if export_mode != "clipboard":
            final_path = _choose_export_path(self, export_mode, self._current_element)
            if final_path is None:
                return
            estimated_size = estimate_export_size(resolution.width(), resolution.height())
            free_space = shutil.disk_usage(final_path.parent).free
            if free_space < estimated_size * 2:
                QMessageBox.warning(self, "Export Blocked", "Insufficient disk space to complete export.")
                return

        worker = ExportWorker(self._snapshot(), resolution, export_mode=export_mode, final_path=final_path)
        self._export_worker = worker
        self._export_abandoned = False
        worker.completed.connect(self._on_export_completed)
        worker.failed.connect(self._on_export_failed)
        worker.cancelled.connect(self._on_export_cancelled)
        worker.finished.connect(self._on_export_thread_finished)
        self._set_export_busy(True)
        worker.setProperty("started_at", time.perf_counter())
        worker.start()

    def _set_export_busy(self, busy: bool) -> None:
        self._export_button.setEnabled(not busy)
        self._cancel_export_button.setVisible(busy)

    def _cancel_export(self, *, wait_for_completion: bool) -> None:
        if self._export_worker is None:
            return
        self._export_worker.cancel()
        if wait_for_completion:
            self._export_worker.wait(2000)
            if self._export_worker.isRunning():
                self._force_abandon_export()
            return
        if self._export_cancel_timer is not None:
            self._export_cancel_timer.stop()
            self._export_cancel_timer.deleteLater()
        self._export_cancel_timer = QTimer(self)
        self._export_cancel_timer.setSingleShot(True)
        self._export_cancel_timer.setInterval(2000)
        self._export_cancel_timer.timeout.connect(self._force_abandon_export)
        self._export_cancel_timer.start()

    def _force_abandon_export(self) -> None:
        if self._export_worker is None:
            return
        log.warning("Export cancellation timed out; abandoning worker-side result handling.")
        self._export_abandoned = True
        self._export_worker.cleanup_temp()
        try:
            self._export_worker.completed.disconnect(self._on_export_completed)
            self._export_worker.failed.disconnect(self._on_export_failed)
            self._export_worker.cancelled.disconnect(self._on_export_cancelled)
        except (TypeError, RuntimeError):
            pass
        self._set_export_busy(False)
        self._show_status_banner("Export cancelled.")

    def _on_export_completed(self, result: object) -> None:
        if self._export_worker is None or self._export_abandoned:
            return
        started_at = self._export_worker.property("started_at")
        if started_at is not None:
            log.info("Export duration: %.1f ms", (time.perf_counter() - float(started_at)) * 1000.0)
        if isinstance(result, QImage):
            QApplication.clipboard().setImage(result)
            self._show_status_banner("Visualization copied to clipboard.")
        else:
            self._show_status_banner("Export completed successfully.")

    def _on_export_failed(self, message: str) -> None:
        if not self._export_abandoned:
            QMessageBox.warning(self, "Export Failed", message)

    def _on_export_cancelled(self) -> None:
        if not self._export_abandoned:
            self._show_status_banner("Export cancelled.")

    def _on_export_thread_finished(self) -> None:
        if self._export_cancel_timer is not None:
            self._export_cancel_timer.stop()
            self._export_cancel_timer.deleteLater()
            self._export_cancel_timer = None
        if self._export_worker is not None:
            self._export_worker.cleanup_temp()
            self._export_worker.deleteLater()
            self._export_worker = None
        self._export_abandoned = False
        self._set_export_busy(False)

    def _log_health_metrics(self) -> None:
        average_frame = self._scheduler.consume_average_frame_time()
        memory_bytes = get_process_memory_bytes()
        memory_mb = round(memory_bytes / (1024 * 1024), 2) if memory_bytes is not None else None
        log.info(
            "Health metrics: avg_frame_time=%s ms memory=%s MB renderer_exceptions=%d",
            f"{average_frame:.2f}" if average_frame is not None else "n/a",
            f"{memory_mb:.2f}" if memory_mb is not None else "n/a",
            self._render_exception_count,
        )
        self._render_exception_count = 0


def _choose_export_resolution(parent: QWidget) -> QSize | None:
    selection, accepted = QInputDialog.getItem(
        parent,
        "Export Resolution",
        "Resolution",
        ["1920 x 1920", "4096 x 4096"],
        0,
        False,
    )
    if not accepted:
        return None
    if selection.startswith("4096"):
        return QSize(4096, 4096)
    return QSize(1920, 1920)


def _choose_export_path(parent: QWidget, export_mode: str, element: dict[str, Any]) -> Path | None:
    symbol = str(element.get("symbol", "element"))
    name = str(element.get("name", "element")).replace(" ", "_")
    if export_mode == "png":
        path, _ = QFileDialog.getSaveFileName(parent, "Save PNG", f"{name}_{symbol}.png", "PNG Files (*.png)")
    elif export_mode == "jpeg":
        path, _ = QFileDialog.getSaveFileName(parent, "Save JPEG", f"{name}_{symbol}.jpg", "JPEG Files (*.jpg *.jpeg)")
    else:
        path, _ = QFileDialog.getSaveFileName(parent, "Save PDF", f"{name}_{symbol}.pdf", "PDF Files (*.pdf)")
    return Path(path) if path else None


def render_export_image(snapshot: AtomSceneSnapshot, resolution: QSize, cancel_check) -> QImage:
    image = QImage(resolution, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(QColor(DS.CANVAS_BG))
    painter = QPainter(image)
    render_export_scene(
        painter,
        QRectF(0.0, 0.0, float(resolution.width()), float(resolution.height())),
        snapshot,
        cancel_check,
    )
    painter.end()
    return image


def render_export_scene(painter: QPainter, rect: QRectF, snapshot: AtomSceneSnapshot, cancel_check) -> None:
    painter.fillRect(rect, QColor(DS.CANVAS_BG))
    if cancel_check():
        return
    title_rect = QRectF(rect.left() + 40.0, rect.top() + 28.0, rect.width() - 80.0, 56.0)
    painter.setPen(QColor(DS.TEXT_PRIMARY))
    title_font = painter.font()
    title_font.setPointSize(22)
    title_font.setBold(True)
    painter.setFont(title_font)
    painter.drawText(
        title_rect,
        Qt.AlignmentFlag.AlignCenter,
        f"{snapshot.element.get('name', '')} ({snapshot.element.get('symbol', '')})",
    )

    counts_rect = QRectF(rect.right() - 280.0, rect.top() + 36.0, 240.0, 80.0)
    counts_font = painter.font()
    counts_font.setPointSize(12)
    counts_font.setBold(False)
    painter.setFont(counts_font)
    painter.setPen(QColor(DS.TEXT_SECONDARY))
    painter.drawText(
        counts_rect,
        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
        f"Protons: {snapshot.element.get('protons', 0)}\nNeutrons: {snapshot.element.get('neutrons', 0)}\nElectrons: {snapshot.element.get('electrons', 0)}",
    )

    helper = _ExportRenderHelper(snapshot)
    helper.draw_scene(
        painter,
        QRectF(rect.left() + 60.0, rect.top() + 120.0, rect.width() - 120.0, rect.height() - 180.0),
    )


class _ExportRenderHelper:
    """Off-screen export renderer that reuses the simulation scene math."""

    def __init__(self, snapshot: AtomSceneSnapshot) -> None:
        self._snapshot = snapshot

    def draw_scene(self, painter: QPainter, rect: QRectF) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        geometry = self._build_geometry(rect)
        self._paint_shells(painter, geometry)
        self._paint_nucleus(painter, geometry)
        self._paint_electrons(painter, geometry)
        painter.restore()

    def _build_geometry(self, rect: QRectF) -> dict[str, Any]:
        center = QPointF(rect.center().x() + self._snapshot.pan_x, rect.center().y() + self._snapshot.pan_y)
        shells = list(self._snapshot.element.get("shells", []))
        base_radius = min(rect.width(), rect.height()) * 0.11
        shell_gap = max(28.0, min(rect.width(), rect.height()) * 0.07)
        shell_samples = 48 if self._snapshot.low_capability else 72
        shell_geometries: list[ShellGeometry] = []
        electron_geometries: list[ElectronGeometry] = []
        for shell_index, electron_count in enumerate(shells):
            radius = base_radius + shell_gap * shell_index
            tilt = math.radians((18, -22, 32, -14, 24, -28, 12)[shell_index % 7])
            ring_points: list[QPointF] = []
            for sample_index in range(shell_samples):
                angle = (sample_index / shell_samples) * math.tau
                x = math.cos(angle) * radius
                z = math.sin(angle) * radius
                y = z * math.sin(tilt)
                z = z * math.cos(tilt)
                ring_points.append(
                    _project_point(
                        x,
                        y,
                        z,
                        rotation_y=self._snapshot.rotation_y,
                        rotation_x=self._snapshot.rotation_x,
                        zoom=self._snapshot.zoom,
                        center=center,
                    )
                )
            shell_geometries.append(ShellGeometry(shell_index, ring_points, ring_points[0]))
            for electron_index in range(int(electron_count)):
                angle = self._snapshot.motion_phase * SPEED_FACTORS["medium"]
                angle += shell_index * 0.6 + (electron_index / max(int(electron_count), 1)) * math.tau
                x = math.cos(angle) * radius
                z = math.sin(angle) * radius
                y = z * math.sin(tilt)
                z = z * math.cos(tilt)
                electron_geometries.append(
                    ElectronGeometry(
                        shell_index,
                        electron_index,
                        _project_point(
                            x,
                            y,
                            z,
                            rotation_y=self._snapshot.rotation_y,
                            rotation_x=self._snapshot.rotation_x,
                            zoom=self._snapshot.zoom,
                            center=center,
                        ),
                        8.0,
                        f"e{electron_index + 1}",
                    )
                )
        return {
            "shells": shell_geometries,
            "electrons": electron_geometries,
            "nucleus": center,
            "nucleus_radius": max(18.0, min(rect.width(), rect.height()) * 0.048),
        }

    def _paint_shells(self, painter: QPainter, geometry: dict[str, Any]) -> None:
        painter.setPen(QPen(QColor("#5B6D8C"), 2))
        if not self._snapshot.display.get("orbit_visibility", True):
            painter.setPen(QPen(QColor(0, 0, 0, 0), 1))
        for shell in geometry["shells"]:
            painter.drawPolyline(QPolygonF(shell.points))

    def _paint_nucleus(self, painter: QPainter, geometry: dict[str, Any]) -> None:
        center = geometry["nucleus"]
        radius = geometry["nucleus_radius"]
        gradient = QRadialGradient(center, radius * 2.0)
        gradient.setColorAt(0.0, QColor("#F4D35E"))
        gradient.setColorAt(1.0, QColor("#E08E0B"))
        painter.setBrush(gradient)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(center, radius * 1.3, radius * 1.3)

    def _paint_electrons(self, painter: QPainter, geometry: dict[str, Any]) -> None:
        for electron in geometry["electrons"]:
            painter.setBrush(QColor("#5FB0FF"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(electron.point, electron.radius, electron.radius)


def _project_point(
    x: float,
    y: float,
    z: float,
    *,
    rotation_y: float,
    rotation_x: float,
    zoom: float,
    center: QPointF,
) -> QPointF:
    yaw = math.radians(rotation_y)
    pitch = math.radians(rotation_x)
    x1 = x * math.cos(yaw) + z * math.sin(yaw)
    z1 = -x * math.sin(yaw) + z * math.cos(yaw)
    y1 = y * math.cos(pitch) - z1 * math.sin(pitch)
    z2 = y * math.sin(pitch) + z1 * math.cos(pitch)
    camera = 760.0
    perspective = camera / max(120.0, camera - z2)
    return QPointF(center.x() + x1 * perspective * zoom, center.y() - y1 * perspective * zoom)


def _distance(point: QPointF, other: QPointF) -> float:
    return math.hypot(point.x() - other.x(), point.y() - other.y())


def _distance_to_polyline(point: QPointF, points: list[QPointF]) -> float:
    if len(points) < 2:
        return 999999.0
    best = 999999.0
    for index in range(len(points) - 1):
        best = min(best, _distance_to_segment(point, points[index], points[index + 1]))
    return best


def _distance_to_segment(point: QPointF, start: QPointF, end: QPointF) -> float:
    dx = end.x() - start.x()
    dy = end.y() - start.y()
    if dx == 0.0 and dy == 0.0:
        return _distance(point, start)
    t = ((point.x() - start.x()) * dx + (point.y() - start.y()) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    projection = QPointF(start.x() + t * dx, start.y() + t * dy)
    return _distance(point, projection)
