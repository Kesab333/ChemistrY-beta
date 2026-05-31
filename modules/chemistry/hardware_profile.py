"""Best-effort hardware and process diagnostics for chemistry rendering."""

from __future__ import annotations

import ctypes
import logging
import os
from dataclasses import dataclass

from PyQt6.QtGui import QOffscreenSurface, QOpenGLContext, QSurfaceFormat


log = logging.getLogger("ChemistrY.chemistry.hardware")

_GL_VENDOR = 0x1F00
_GL_RENDERER = 0x1F01
_GL_VERSION = 0x1F02


@dataclass(slots=True)
class HardwareProfile:
    """Best-effort hardware snapshot used to tune renderer behavior."""

    opengl_version: str | None = None
    renderer: str | None = None
    vendor: str | None = None
    software_renderer: bool = False
    system_ram_gb: float | None = None
    gpu_memory_mb: int | None = None
    low_capability: bool = False
    probe_failed: bool = False


def get_process_memory_bytes() -> int | None:
    """Return the current process working set size when available."""
    if os.name != "nt":
        return None

    class PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong),
            ("PageFaultCount", ctypes.c_ulong),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
            ("PrivateUsage", ctypes.c_size_t),
        ]

    counters = PROCESS_MEMORY_COUNTERS_EX()
    counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS_EX)
    process = ctypes.windll.kernel32.GetCurrentProcess()
    ok = ctypes.windll.psapi.GetProcessMemoryInfo(
        process,
        ctypes.byref(counters),
        counters.cb,
    )
    if not ok:
        return None
    return int(counters.WorkingSetSize)


def probe_hardware_profile() -> HardwareProfile:
    """Probe system memory and OpenGL details without crashing the app."""
    profile = HardwareProfile()
    profile.system_ram_gb = _detect_system_ram_gb()

    try:
        _populate_opengl_info(profile)
    except Exception as exc:  # noqa: BLE001
        profile.probe_failed = True
        log.warning("OpenGL hardware probe failed: %s", exc)

    ram_low = profile.system_ram_gb is not None and profile.system_ram_gb < 4.0
    gpu_low = profile.gpu_memory_mb is not None and profile.gpu_memory_mb < 512
    opengl_low = _version_tuple(profile.opengl_version) < (3, 3)
    profile.low_capability = bool(
        profile.probe_failed
        or profile.software_renderer
        or opengl_low
        or (ram_low and gpu_low)
    )
    return profile


def _populate_opengl_info(profile: HardwareProfile) -> None:
    fmt = QSurfaceFormat()
    fmt.setRenderableType(QSurfaceFormat.RenderableType.OpenGL)
    fmt.setVersion(3, 3)
    surface = QOffscreenSurface()
    surface.setFormat(fmt)
    surface.create()
    if not surface.isValid():
        raise RuntimeError("Offscreen OpenGL surface is invalid")

    context = QOpenGLContext()
    context.setFormat(surface.format())
    if not context.create():
        raise RuntimeError("OpenGL context creation failed")
    if not context.makeCurrent(surface):
        raise RuntimeError("Could not make OpenGL context current")

    current_format = context.format()
    profile.opengl_version = f"{current_format.majorVersion()}.{current_format.minorVersion()}"
    functions = context.functions()
    for attr_name, constant in (
        ("vendor", _GL_VENDOR),
        ("renderer", _GL_RENDERER),
        ("opengl_version", _GL_VERSION),
    ):
        value = _read_gl_string(functions, constant)
        if value:
            setattr(profile, attr_name, value)

    renderer_text = " ".join(
        part for part in (profile.vendor, profile.renderer) if part
    ).lower()
    profile.software_renderer = any(
        token in renderer_text
        for token in ("software", "mesa", "llvmpipe", "swiftshader", "gdi generic")
    )

    context.doneCurrent()
    surface.destroy()


def _read_gl_string(functions, constant: int) -> str | None:
    raw = None
    if hasattr(functions, "glGetString"):
        raw = functions.glGetString(constant)
    if raw is None:
        return None
    if isinstance(raw, bytes):
        return raw.decode("utf-8", errors="ignore")
    return str(raw)


def _detect_system_ram_gb() -> float | None:
    if os.name != "nt":
        return None

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    status = MEMORYSTATUSEX()
    status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ok = ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    if not ok:
        return None
    return round(status.ullTotalPhys / (1024 ** 3), 2)


def _version_tuple(version_text: str | None) -> tuple[int, int]:
    if not version_text:
        return (0, 0)
    head = version_text.split()[0]
    parts = head.split(".")
    try:
        major = int(parts[0])
        minor = int(parts[1]) if len(parts) > 1 else 0
        return (major, minor)
    except (TypeError, ValueError):
        return (0, 0)
