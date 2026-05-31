"""Device identity helpers for ChemistrY desktop licensing."""

from __future__ import annotations

import hashlib
import platform
import uuid


def generate_device_id() -> str:
    """Generate the stable device identifier used for license binding."""
    raw = (
        platform.node()
        + platform.system()
        + platform.machine()
        + str(uuid.getnode())
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def get_device_name() -> str:
    """Return a human-readable device label for logs and admin tools."""
    node = platform.node() or "UnknownHost"
    system = platform.system() or "UnknownOS"
    release = platform.release() or "UnknownRelease"
    machine = platform.machine() or "UnknownMachine"
    return f"{node} ({system} {release}, {machine})"

