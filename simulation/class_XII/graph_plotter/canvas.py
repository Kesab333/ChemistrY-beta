from __future__ import annotations

from pathlib import Path

import numpy as np
import pyqtgraph as pg
from matplotlib import cm
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.colors import Normalize, to_rgba
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from PyQt6.QtCore import QSizeF
from PyQt6.QtGui import QPageSize, QPainter, QPdfWriter
from PyQt6.QtWidgets import QStackedLayout, QVBoxLayout, QWidget

from core.design_system import DS
from core.theme_manager import ThemeManager

from .physics_engine import PlotPane, PlotTrace, ScriptExecutionResult, VectorField


pg.setConfigOptions(antialias=True)


class ChemistrYScriptCanvas(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._result: ScriptExecutionResult | None = None
        self._views: list[tuple[str, PlotPane]] = []
        self._current_view_index = 0
        self._playback_index = 0
        self._active_items: list[tuple[PlotTrace, pg.PlotDataItem]] = []
        self._active_marker: pg.PlotDataItem | None = None
        self._active_vector_item: pg.PlotDataItem | None = None

        self.setStyleSheet(DS.canvas_style())
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._plot_stack_host = QWidget()
        self._plot_stack = QStackedLayout(self._plot_stack_host)
        self._plot_stack.setContentsMargins(0, 0, 0, 0)
        self._plot_stack.setSpacing(0)
        layout.addWidget(self._plot_stack_host)

        self._plot_widget = pg.PlotWidget()
        self._figure = Figure()
        self._figure_canvas = FigureCanvasQTAgg(self._figure)
        self._plot_stack.addWidget(self._plot_widget)
        self._plot_stack.addWidget(self._figure_canvas)

        ThemeManager.add_observer(self._on_theme_changed)
        self.refresh_theme()

    def set_result(self, result: ScriptExecutionResult | None) -> None:
        self._result = result
        self._views = self._build_views(result)
        self._current_view_index = self._default_view_index()
        self._playback_index = 0
        self._rebuild_scene()

    def set_playback_index(self, index: int) -> None:
        self._playback_index = max(0, int(index))
        self._update_visible_data()

    def set_view_index(self, index: int) -> None:
        if not self._views:
            self._current_view_index = 0
            self._rebuild_scene()
            return
        self._current_view_index = max(0, min(int(index), len(self._views) - 1))
        self._rebuild_scene()

    def view_titles(self) -> list[str]:
        titles: list[str] = []
        for key, pane in self._views:
            prefix = "Primary" if key == "main" else "Alternate"
            title = pane.title or ("Primary plot" if key == "main" else "Alternate plot")
            if len(self._views) > 1:
                titles.append(f"{prefix}: {title}")
            else:
                titles.append(title)
        return titles

    def has_multiple_views(self) -> bool:
        return len(self._views) > 1

    def current_view_index(self) -> int:
        return self._current_view_index

    def export_current_view(self, path: str) -> None:
        suffix = Path(path).suffix.lower()
        if suffix not in {".png", ".jpg", ".jpeg", ".pdf"}:
            raise ValueError("Unsupported export format. Use PNG, JPG, JPEG, or PDF.")

        current_widget = self._figure_canvas if self._current_pane() is not None and self._current_pane().is_3d else self._plot_widget
        if suffix == ".pdf":
            if self._current_pane() is not None and self._current_pane().is_3d:
                self._figure.savefig(path, format="pdf", bbox_inches="tight")
            else:
                self._export_widget_pdf(current_widget, path)
            return

        if self._current_pane() is not None and self._current_pane().is_3d:
            self._figure.savefig(path, dpi=300, bbox_inches="tight")
        else:
            image = current_widget.grab()
            if not image.save(path):
                raise ValueError(f"Could not export the current view to '{path}'.")

    def refresh_theme(self) -> None:
        self.setStyleSheet(DS.canvas_style())
        self._figure_canvas.setStyleSheet(DS.canvas_style())
        self._apply_plot_theme(self._plot_widget, "Visualization", "", "")
        self._rebuild_scene()

    def _build_views(self, result: ScriptExecutionResult | None) -> list[tuple[str, PlotPane]]:
        if result is None:
            return []

        views: list[tuple[str, PlotPane]] = []
        if self._pane_has_content(result.main_plot):
            views.append(("main", result.main_plot))
        if self._pane_has_content(result.secondary_plot):
            views.append(("secondary", result.secondary_plot))
        if not views:
            views.append(("main", result.main_plot))
        return views

    def _pane_has_content(self, pane: PlotPane) -> bool:
        return bool(
            pane.traces
            or pane.surfaces
            or pane.spatial_traces
            or pane.spatial_vector_fields
            or pane.vector_field is not None
        )

    def _default_view_index(self) -> int:
        for index, (_, pane) in enumerate(self._views):
            if pane.is_3d:
                return index
        for index, (_, pane) in enumerate(self._views):
            if pane.vector_field is not None:
                return index
        return 0

    def _current_view(self) -> tuple[str, PlotPane] | None:
        if not self._views:
            return None
        return self._views[self._current_view_index]

    def _current_pane(self) -> PlotPane | None:
        current = self._current_view()
        return current[1] if current is not None else None

    def _current_view_key(self) -> str:
        current = self._current_view()
        return current[0] if current is not None else "main"

    def _on_theme_changed(self, mode: str) -> None:
        self.refresh_theme()

    def _rebuild_scene(self) -> None:
        self._clear_plot(self._plot_widget)
        self._clear_figure(self._figure)
        self._active_items = []
        self._active_marker = None
        self._active_vector_item = None

        current = self._current_view()
        if current is None:
            self._plot_stack.setCurrentWidget(self._plot_widget)
            self._apply_plot_theme(self._plot_widget, "Run a script to preview results", "", "")
            return

        _, pane = current
        if pane.is_3d:
            self._render_3d_pane(pane)
            self._plot_stack.setCurrentWidget(self._figure_canvas)
        else:
            self._render_2d_pane(pane)
            self._plot_stack.setCurrentWidget(self._plot_widget)
        self._update_visible_data()

    def _render_2d_pane(self, pane: PlotPane) -> None:
        self._setup_plot(self._plot_widget, pane)
        self._active_items = self._add_traces(self._plot_widget, pane.traces)
        if pane.vector_field is not None:
            x_values, y_values = self._vector_segments(pane.vector_field)
            self._active_vector_item = self._plot_widget.plot(
                x_values,
                y_values,
                pen=pg.mkPen(DS.PLOT_LINE_2, width=1),
            )
        self._active_marker = self._plot_widget.plot(
            [],
            [],
            pen=None,
            symbol="o",
            symbolSize=9,
            symbolBrush=pg.mkBrush(DS.ACCENT),
            symbolPen=pg.mkPen(DS.ACCENT),
        )

    def _render_3d_pane(self, pane: PlotPane) -> None:
        self._clear_figure(self._figure)
        axis = self._figure.add_subplot(111, projection="3d")
        self._apply_3d_theme(axis, pane)

        legend_handles: list[Patch | Line2D] = []
        colourbar_added = False
        for surface in pane.surfaces:
            colour = DS.plot_colour(surface.color_index)
            if surface.color_values is not None:
                norm = self._color_normalize(surface.color_values)
                face_colours = cm.get_cmap("viridis")(norm(surface.color_values))
                axis.plot_surface(
                    surface.x,
                    surface.y,
                    surface.z,
                    facecolors=face_colours,
                    linewidth=0,
                    antialiased=True,
                    shade=False,
                    alpha=0.96,
                )
                legend_handles.append(Patch(facecolor=colour, edgecolor=colour, alpha=0.72, label=surface.label))
                if not colourbar_added:
                    mapper = cm.ScalarMappable(norm=norm, cmap="viridis")
                    mapper.set_array([])
                    colorbar = self._figure.colorbar(mapper, ax=axis, shrink=0.72, pad=0.08)
                    colorbar.set_label(surface.color_label or "Value", color=DS.TEXT_SECONDARY)
                    colorbar.outline.set_edgecolor(DS.BORDER)
                    colorbar.ax.tick_params(colors=DS.TEXT_SECONDARY)
                    colourbar_added = True
            else:
                axis.plot_surface(
                    surface.x,
                    surface.y,
                    surface.z,
                    color=colour,
                    alpha=0.72,
                    linewidth=0,
                    antialiased=True,
                    shade=True,
                )
                legend_handles.append(Patch(facecolor=colour, edgecolor=colour, alpha=0.72, label=surface.label))

        for trace in pane.spatial_traces:
            colour = DS.plot_colour(trace.color_index)
            if trace.style == "points":
                axis.scatter(trace.x, trace.y, trace.z, color=colour, s=14, depthshade=True)
                legend_handles.append(
                    Line2D(
                        [],
                        [],
                        linestyle="",
                        marker="o",
                        markerfacecolor=colour,
                        markeredgecolor=colour,
                        markersize=7,
                        label=trace.label,
                    )
                )
            else:
                axis.plot(trace.x, trace.y, trace.z, color=colour, linewidth=2.0)
                legend_handles.append(Line2D([], [], color=colour, linewidth=2.0, label=trace.label))

        for field in pane.spatial_vector_fields:
            colour = DS.plot_colour(field.color_index)
            u_values, v_values, w_values = self._normalize_vectors(field.u, field.v, field.w)
            axis.quiver(
                field.x,
                field.y,
                field.z,
                u_values,
                v_values,
                w_values,
                length=self._quiver_length(field.x, field.y, field.z),
                normalize=False,
                color=colour,
                linewidth=0.8,
            )
            legend_handles.append(Line2D([], [], color=colour, linewidth=1.5, label=field.label))

        for trace in pane.traces:
            colour = DS.plot_colour(trace.color_index)
            axis.plot(
                trace.x,
                trace.y,
                np.zeros_like(trace.x, dtype=np.float64),
                color=colour,
                linewidth=1.5,
                linestyle="--",
            )
            legend_handles.append(Line2D([], [], color=colour, linewidth=1.5, linestyle="--", label=f"{trace.label} (z=0)"))

        self._apply_3d_limits(axis, pane)
        axis.view_init(elev=26, azim=-60)

        if legend_handles:
            legend = axis.legend(handles=legend_handles, loc="upper right", fontsize=8)
            frame = legend.get_frame()
            frame.set_facecolor(DS.SURFACE)
            frame.set_edgecolor(DS.BORDER)
            frame.set_alpha(0.95)
            for text in legend.get_texts():
                text.set_color(DS.TEXT)

        self._figure.tight_layout()
        self._figure_canvas.draw_idle()

    def _color_normalize(self, values: np.ndarray) -> Normalize:
        finite = values[np.isfinite(values)]
        if finite.size == 0:
            return Normalize(vmin=0.0, vmax=1.0)
        low = float(np.min(finite))
        high = float(np.max(finite))
        if np.isclose(low, high):
            high = low + 1.0
        return Normalize(vmin=low, vmax=high)

    def _normalize_vectors(
        self,
        u_values: np.ndarray,
        v_values: np.ndarray,
        w_values: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        magnitude = np.sqrt(u_values ** 2 + v_values ** 2 + w_values ** 2)
        magnitude[magnitude == 0.0] = 1.0
        return u_values / magnitude, v_values / magnitude, w_values / magnitude

    def _quiver_length(self, x_values: np.ndarray, y_values: np.ndarray, z_values: np.ndarray) -> float:
        x_bounds = self._finite_bounds(np.asarray(x_values, dtype=np.float64).ravel())
        y_bounds = self._finite_bounds(np.asarray(y_values, dtype=np.float64).ravel())
        z_bounds = self._finite_bounds(np.asarray(z_values, dtype=np.float64).ravel())
        if x_bounds is None or y_bounds is None or z_bounds is None:
            return 0.4
        span = min(x_bounds[1] - x_bounds[0], y_bounds[1] - y_bounds[0], z_bounds[1] - z_bounds[0])
        return 0.14 * max(span, 1.0)

    def _apply_3d_theme(self, axis, pane: PlotPane) -> None:
        axis.set_title(pane.title, color=DS.TEXT, pad=14)
        axis.set_xlabel(pane.x_label, color=DS.TEXT_SECONDARY, labelpad=8)
        axis.set_ylabel(pane.y_label, color=DS.TEXT_SECONDARY, labelpad=8)
        axis.set_zlabel(pane.z_label or "z", color=DS.TEXT_SECONDARY, labelpad=8)
        axis.tick_params(colors=DS.TEXT_SECONDARY)
        axis.grid(True)
        axis.set_facecolor(DS.CANVAS_BG)

        pane_rgba = to_rgba(DS.SURFACE, alpha=0.22)
        grid_rgba = to_rgba(DS.BORDER, alpha=0.30)
        line_rgba = to_rgba(DS.CANVAS_AXIS, alpha=0.85)
        for axis_ref in (axis.xaxis, axis.yaxis, axis.zaxis):
            axis_ref.set_pane_color(pane_rgba)
            axis_ref._axinfo["grid"]["color"] = grid_rgba
            axis_ref._axinfo["axisline"]["color"] = line_rgba

    def _apply_3d_limits(self, axis, pane: PlotPane) -> None:
        x_series: list[np.ndarray] = []
        y_series: list[np.ndarray] = []
        z_series: list[np.ndarray] = []

        for surface in pane.surfaces:
            x_series.append(np.asarray(surface.x, dtype=np.float64).ravel())
            y_series.append(np.asarray(surface.y, dtype=np.float64).ravel())
            z_series.append(np.asarray(surface.z, dtype=np.float64).ravel())
        for trace in pane.spatial_traces:
            x_series.append(np.asarray(trace.x, dtype=np.float64).ravel())
            y_series.append(np.asarray(trace.y, dtype=np.float64).ravel())
            z_series.append(np.asarray(trace.z, dtype=np.float64).ravel())
        for field in pane.spatial_vector_fields:
            x_series.append(np.asarray(field.x, dtype=np.float64).ravel())
            y_series.append(np.asarray(field.y, dtype=np.float64).ravel())
            z_series.append(np.asarray(field.z, dtype=np.float64).ravel())
        for trace in pane.traces:
            x_series.append(np.asarray(trace.x, dtype=np.float64).ravel())
            y_series.append(np.asarray(trace.y, dtype=np.float64).ravel())
            z_series.append(np.zeros_like(trace.x, dtype=np.float64).ravel())

        if not x_series or not y_series or not z_series:
            return

        x_bounds = self._finite_bounds(np.concatenate(x_series))
        y_bounds = self._finite_bounds(np.concatenate(y_series))
        z_bounds = self._finite_bounds(np.concatenate(z_series))
        if x_bounds is None or y_bounds is None or z_bounds is None:
            return

        axis.set_xlim(*x_bounds)
        axis.set_ylim(*y_bounds)
        axis.set_zlim(*z_bounds)

        try:
            axis.set_box_aspect(
                (
                    max(x_bounds[1] - x_bounds[0], 1e-6),
                    max(y_bounds[1] - y_bounds[0], 1e-6),
                    max(z_bounds[1] - z_bounds[0], 1e-6),
                )
            )
        except Exception:
            pass

    def _finite_bounds(self, values: np.ndarray) -> tuple[float, float] | None:
        finite = values[np.isfinite(values)]
        if finite.size == 0:
            return None
        low = float(np.min(finite))
        high = float(np.max(finite))
        if np.isclose(low, high):
            pad = 1.0 if np.isclose(low, 0.0) else abs(low) * 0.25
            return low - pad, high + pad
        pad = 0.08 * (high - low)
        return low - pad, high + pad

    def _clear_figure(self, figure: Figure) -> None:
        figure.clear()
        figure.patch.set_facecolor(DS.CANVAS_BG)

    def _update_visible_data(self) -> None:
        current = self._current_view()
        if self._result is None or current is None:
            return

        _, pane = current
        if self._result.playback is None or pane.is_3d:
            for trace, item in self._active_items:
                item.setData(trace.x, trace.y)
            if self._active_marker is not None:
                self._active_marker.setData([], [])
            return

        limit = min(len(self._result.playback.frame_axis), self._playback_index + 1)
        for trace, item in self._active_items:
            if self._current_view_key() == "secondary" and len(trace.x) == len(self._result.playback.frame_axis):
                item.setData(trace.x[:limit], trace.y[:limit])
            else:
                item.setData(trace.x[:limit], trace.y[:limit])

        if self._active_marker is None or limit <= 0:
            return

        if self._current_view_key() == "secondary":
            if self._result.playback.secondary_x is not None and self._result.playback.secondary_y is not None:
                self._active_marker.setData(
                    [self._result.playback.secondary_x[limit - 1]],
                    [self._result.playback.secondary_y[limit - 1]],
                )
            else:
                self._active_marker.setData([], [])
        else:
            self._active_marker.setData(
                [self._result.playback.main_x[limit - 1]],
                [self._result.playback.main_y[limit - 1]],
            )

    def _setup_plot(self, plot: pg.PlotWidget, pane: PlotPane) -> None:
        self._apply_plot_theme(plot, pane.title, pane.x_label, pane.y_label)
        plot.addLegend(offset=(8, 8))

    def _apply_plot_theme(self, plot: pg.PlotWidget, title: str, x_label: str, y_label: str) -> None:
        plot.setBackground(DS.CANVAS_BG)
        plot.showGrid(x=True, y=True, alpha=0.25)
        plot.setTitle(f"<span style='color:{DS.TEXT};'>{title}</span>")
        plot.setLabel("bottom", x_label, color=DS.TEXT_SECONDARY)
        plot.setLabel("left", y_label, color=DS.TEXT_SECONDARY)
        plot.getAxis("bottom").setPen(pg.mkPen(DS.CANVAS_AXIS))
        plot.getAxis("left").setPen(pg.mkPen(DS.CANVAS_AXIS))
        plot.getAxis("bottom").setTextPen(pg.mkPen(DS.TEXT_SECONDARY))
        plot.getAxis("left").setTextPen(pg.mkPen(DS.TEXT_SECONDARY))

    def _clear_plot(self, plot: pg.PlotWidget) -> None:
        plot.clear()
        legend = plot.plotItem.legend
        if legend is not None:
            try:
                legend.scene().removeItem(legend)
            except Exception:
                pass
            plot.plotItem.legend = None

    def _add_traces(self, plot: pg.PlotWidget, traces: list[PlotTrace]) -> list[tuple[PlotTrace, pg.PlotDataItem]]:
        items: list[tuple[PlotTrace, pg.PlotDataItem]] = []
        for trace in traces:
            pen = pg.mkPen(DS.plot_colour(trace.color_index), width=2)
            kwargs: dict[str, object] = {"name": trace.label, "pen": pen}
            if trace.style == "points":
                kwargs["pen"] = None
                kwargs["symbol"] = "o"
                kwargs["symbolBrush"] = pg.mkBrush(DS.plot_colour(trace.color_index))
                kwargs["symbolPen"] = pg.mkPen(DS.plot_colour(trace.color_index))
                kwargs["symbolSize"] = 7
            item = plot.plot([], [], **kwargs)
            items.append((trace, item))
        self._update_legend_theme(plot)
        return items

    def _update_legend_theme(self, plot: pg.PlotWidget) -> None:
        legend = plot.plotItem.legend
        if legend is None:
            return
        legend.setBrush(pg.mkBrush(DS.SURFACE))
        legend.setPen(pg.mkPen(DS.BORDER))
        for _, label in legend.items:
            try:
                label.setText(label.text, color=DS.TEXT)
            except Exception:
                pass

    def _vector_segments(self, field: VectorField) -> tuple[np.ndarray, np.ndarray]:
        dx = float(np.min(np.diff(field.x[0]))) if field.x.shape[1] > 1 else 1.0
        dy = float(np.min(np.diff(field.y[:, 0]))) if field.y.shape[0] > 1 else 1.0
        scale = 0.35 * min(abs(dx), abs(dy))

        x_segments: list[float] = []
        y_segments: list[float] = []
        for row in range(field.x.shape[0]):
            for column in range(field.x.shape[1]):
                x0 = float(field.x[row, column])
                y0 = float(field.y[row, column])
                x1 = x0 + float(field.u[row, column]) * scale
                y1 = y0 + float(field.v[row, column]) * scale
                x_segments.extend([x0, x1, np.nan])
                y_segments.extend([y0, y1, np.nan])
        return np.asarray(x_segments, dtype=np.float64), np.asarray(y_segments, dtype=np.float64)

    def _export_widget_pdf(self, widget: QWidget, path: str) -> None:
        pdf_writer = QPdfWriter(path)
        pdf_writer.setResolution(300)
        page_size = QPageSize(QSizeF(max(widget.width(), 1), max(widget.height(), 1)), QPageSize.Unit.Point)
        pdf_writer.setPageSize(page_size)
        painter = QPainter(pdf_writer)
        widget.render(painter)
        painter.end()

    def closeEvent(self, event) -> None:  # type: ignore[override]
        ThemeManager.remove_observer(self._on_theme_changed)
        super().closeEvent(event)


__all__ = ["ChemistrYScriptCanvas"]

