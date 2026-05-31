"""
ui/theme.py
Single theme access layer for UI components.
"""


from core.design_system import DS


# ===========================================================================
# Theme mode identifiers
# ===========================================================================

class ThemeMode:
    DARK  = "dark"
    LIGHT = "light"
    SYSTEM = "system"


# ===========================================================================
# Splash / About gradient palette  (same in both modes)
# ===========================================================================

class SplashPalette:
    """Warm vibrant gradient palette used exclusively on Splash and About."""
    YELLOW   = "#FFD200"
    ORANGE   = "#FF8A00"
    DEEP_ORG = "#FF4D3D"
    RED      = "#FF2E63"
    MAGENTA  = "#E60073"

    # Gradient stop list for convenience
    STOPS = [
        (0.00, "#FFD200"),
        (0.25, "#FF8A00"),
        (0.55, "#FF2E63"),
        (1.00, "#E60073"),
    ]
