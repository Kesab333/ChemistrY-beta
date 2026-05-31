"""
core/design_system.py
======================
ChemistrY Global Design System

Single source of truth for all visual constants used across the platform
and every simulation plugin.

Usage
-----
    from core.design_system import DS

    colour = DS.ACCENT
    sheet  = DS.card_style()

Plugins that may run outside the full platform should guard the import:

    try:
        from core.design_system import DS
    except ImportError:
        from ._ds_fallback import DS

Design philosophy
-----------------
Modelled after modern scientific / engineering tools (VS Code, JetBrains
IDEs, MATLAB dark theme).  Two palettes â€” dark and light â€” both optimised
for long-duration screen use:

    Dark   â€” deep neutral backgrounds, low eye-strain, vivid-but-soft accent
    Light  â€” off-white surfaces, clear contrast, same accent family

All colour, spacing, and typography constants are class attributes so they
can be imported and used anywhere without instantiation.  Call
``DS.set_mode()`` to switch palettes; all attributes update in-place so
existing references automatically reflect the new theme.
"""



from typing import Dict, Tuple


# ===========================================================================
# Internal palette definitions
# ===========================================================================

class _Dark:
    """Dark palette â€” IDE-style deep neutral theme."""

    # â”€â”€ Backgrounds â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    BACKGROUND       = "#0E0E11"   # root window / page background
    CARD             = "#1A1A1F"   # floating card surface
    SURFACE          = "#1E1E24"   # panel / toolbar surface
    SURFACE_RAISED   = "#26262E"   # elevated element (e.g. input field)
    SURFACE_OVERLAY  = "#2C2C36"   # modal / dropdown overlay

    # â”€â”€ Borders â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    BORDER           = "#2E2E3A"   # default border
    BORDER_FOCUS     = "#4A90E2"   # focused / active border
    BORDER_SUBTLE    = "#222230"   # very subtle separator

    # â”€â”€ Text â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    TEXT             = "#E8EDF8"   # primary text
    TEXT_SECONDARY   = "#9099B0"   # supporting / label text
    TEXT_DISABLED    = "#484860"   # disabled / placeholder
    TEXT_INVERSE     = "#0E0E11"   # text on bright surfaces

    # â”€â”€ Accent (blue family â€” scientific, trustworthy) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    ACCENT           = "#4A90E2"   # primary CTA colour
    ACCENT_HOVER     = "#6AABF7"   # hover state
    ACCENT_PRESSED   = "#2F72C4"   # pressed / active state
    ACCENT_SUBTLE    = "#1A3460"   # very faint accent tint for backgrounds
    ACCENT_GLOW      = "#0D2040"   # glow / selection background

    # â”€â”€ Semantic colours â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    SUCCESS          = "#3DD68C"   # positive / running
    SUCCESS_SUBTLE   = "#0D3324"
    WARNING          = "#F5A623"   # caution / paused
    WARNING_SUBTLE   = "#3A2800"
    DANGER           = "#F05B6A"   # error / stop
    DANGER_SUBTLE    = "#3A1020"
    INFO             = "#38BDF8"   # informational

    # â”€â”€ Simulation canvas â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    GRID             = "#1E2030"   # canvas grid line colour
    GRID_MAJOR       = "#252535"   # major grid lines
    CANVAS_BG        = "#0A0A0F"   # simulation canvas background
    CANVAS_AXIS      = "#3A3A50"   # axis lines
    PLOT_LINE_1      = "#4A90E2"   # first data series
    PLOT_LINE_2      = "#3DD68C"   # second data series
    PLOT_LINE_3      = "#F5A623"   # third data series
    PLOT_LINE_4      = "#F05B6A"   # fourth data series


class _Light:
    """Light palette â€” clean minimal theme for bright environments."""

    # â”€â”€ Backgrounds â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    BACKGROUND       = "#F4F5F7"
    CARD             = "#FFFFFF"
    SURFACE          = "#FFFFFF"
    SURFACE_RAISED   = "#F0F1F4"
    SURFACE_OVERLAY  = "#EAEBEF"

    # â”€â”€ Borders â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    BORDER           = "#DDE0E8"
    BORDER_FOCUS     = "#4A90E2"
    BORDER_SUBTLE    = "#EAEBEF"

    # â”€â”€ Text â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    TEXT             = "#1A1D26"
    TEXT_SECONDARY   = "#5C6278"
    TEXT_DISABLED    = "#C5ECD7"
    TEXT_INVERSE     = "#FFFFFF"

    # â”€â”€ Accent â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    ACCENT           = "#2979D9"
    ACCENT_HOVER     = "#1A63C4"
    ACCENT_PRESSED   = "#1250A0"
    ACCENT_SUBTLE    = "#E8F0FC"
    ACCENT_GLOW      = "#D0E4FF"

    # â”€â”€ Semantic â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    SUCCESS          = "#1A8F55"
    SUCCESS_SUBTLE   = "#E6F7EE"
    WARNING          = "#C47B00"
    WARNING_SUBTLE   = "#FFF7E0"
    DANGER           = "#D93050"
    DANGER_SUBTLE    = "#FDEAEE"
    INFO             = "#0284C7"

    # â”€â”€ Canvas â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    GRID             = "#E8EAF0"
    GRID_MAJOR       = "#D8DAE4"
    CANVAS_BG        = "#FAFBFC"
    CANVAS_AXIS      = "#BBBECE"
    PLOT_LINE_1      = "#2979D9"
    PLOT_LINE_2      = "#1A8F55"
    PLOT_LINE_3      = "#C47B00"
    PLOT_LINE_4      = "#D93050"


# ===========================================================================
# DS â€” Active design-system namespace
# ===========================================================================

class DS:
    """
    Global ChemistrY design system.

    All values are class attributes rewritten by ``set_mode()``.
    Import DS and reference its attributes directly â€” no instantiation needed.

        from core.design_system import DS
        colour = DS.ACCENT
        sheet  = DS.card_style()

    Theme switching
    ---------------
    Call ``DS.set_mode("dark")`` or ``DS.set_mode("light")`` once (e.g. at
    startup or when the user toggles the preference).  All references to
    DS.* attributes will instantly reflect the new palette.
    """

    # â”€â”€ Internal state â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    _mode: str = "dark"

    # â”€â”€ Typography â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    #    Font family stacks â€” first available font on the system is used.
    FONT_PRIMARY  = "'Segoe UI', 'Helvetica Neue', 'Arial', sans-serif"
    FONT_DISPLAY  = "'Segoe UI', 'Arial', sans-serif"
    FONT_MONO     = "'JetBrains Mono', 'Consolas', 'Cascadia Code', 'Courier New', monospace"

    # Sizes (px)
    FONT_XS       = 10
    FONT_SMALL    = 11
    FONT_NORMAL   = 13
    FONT_MEDIUM   = 14
    FONT_LARGE    = 16
    FONT_XL       = 20
    FONT_2XL      = 26
    FONT_3XL      = 34

    # Weights (CSS / QSS numeric)
    WEIGHT_REGULAR  = 400
    WEIGHT_MEDIUM   = 500
    WEIGHT_SEMIBOLD = 600
    WEIGHT_BOLD     = 700
    WEIGHT_BLACK    = 800

    # â”€â”€ Spacing â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    SPACE_XS   =  4    # tight grouping
    SPACE_SM   =  8    # between related elements
    SPACE_MD   = 12    # standard gap
    SPACE_LG   = 20    # between sections
    SPACE_XL   = 32    # page-level margins
    SPACE_2XL  = 48

    # â”€â”€ Border radius â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    RADIUS_SMALL   =  4
    RADIUS_MEDIUM  =  8
    RADIUS_LARGE   = 14
    RADIUS_ROUND   = 999   # pill / full-round

    # â”€â”€ Elevation (shadow blur radii in px) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    SHADOW_SM  = 8
    SHADOW_MD  = 16
    SHADOW_LG  = 32

    # â”€â”€ Animation durations (ms) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    ANIM_FAST    =  80
    ANIM_NORMAL  = 180
    ANIM_SLOW    = 320
    ANIM_XSLOW  = 500

    # â”€â”€ Simulation update rate â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    TIMER_60FPS  = 16    # ms â‰ˆ 60 fps
    TIMER_30FPS  = 33    # ms â‰ˆ 30 fps
    TIMER_20FPS  = 50    # ms â‰ˆ 20 fps

    # â”€â”€ Icon sizes â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    ICON_SM  = 16
    ICON_MD  = 20
    ICON_LG  = 24
    ICON_XL  = 32

    # â”€â”€ Colour attributes (populated by _apply) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    BACKGROUND      : str = _Dark.BACKGROUND
    CARD            : str = _Dark.CARD
    SURFACE         : str = _Dark.SURFACE
    SURFACE_RAISED  : str = _Dark.SURFACE_RAISED
    SURFACE_OVERLAY : str = _Dark.SURFACE_OVERLAY

    BORDER          : str = _Dark.BORDER
    BORDER_FOCUS    : str = _Dark.BORDER_FOCUS
    BORDER_SUBTLE   : str = _Dark.BORDER_SUBTLE

    TEXT            : str = _Dark.TEXT
    TEXT_SECONDARY  : str = _Dark.TEXT_SECONDARY
    TEXT_DISABLED   : str = _Dark.TEXT_DISABLED
    TEXT_INVERSE    : str = _Dark.TEXT_INVERSE

    ACCENT          : str = _Dark.ACCENT
    ACCENT_HOVER    : str = _Dark.ACCENT_HOVER
    ACCENT_PRESSED  : str = _Dark.ACCENT_PRESSED
    ACCENT_SUBTLE   : str = _Dark.ACCENT_SUBTLE
    ACCENT_GLOW     : str = _Dark.ACCENT_GLOW

    SUCCESS         : str = _Dark.SUCCESS
    SUCCESS_SUBTLE  : str = _Dark.SUCCESS_SUBTLE
    WARNING         : str = _Dark.WARNING
    WARNING_SUBTLE  : str = _Dark.WARNING_SUBTLE
    DANGER          : str = _Dark.DANGER
    DANGER_SUBTLE   : str = _Dark.DANGER_SUBTLE
    INFO            : str = _Dark.INFO

    GRID            : str = _Dark.GRID
    GRID_MAJOR      : str = _Dark.GRID_MAJOR
    CANVAS_BG       : str = _Dark.CANVAS_BG
    CANVAS_AXIS     : str = _Dark.CANVAS_AXIS
    PLOT_LINE_1     : str = _Dark.PLOT_LINE_1
    PLOT_LINE_2     : str = _Dark.PLOT_LINE_2
    PLOT_LINE_3     : str = _Dark.PLOT_LINE_3
    PLOT_LINE_4     : str = _Dark.PLOT_LINE_4

    # Convenience aliases (backwards compat with existing ChemistrY code)
    BG_BASE       = _Dark.BACKGROUND
    BG_SURFACE    = _Dark.CARD
    BG_ELEVATED   = _Dark.SURFACE_RAISED
    BG_WAVE_1     = _Dark.SURFACE
    BG_WAVE_2     = _Dark.SURFACE_RAISED
    BG_WAVE_3     = _Dark.SURFACE_OVERLAY
    BG_HEADER     = _Dark.BACKGROUND

    ACCENT_DIM    = _Dark.ACCENT_SUBTLE
    AMBER         = _Dark.WARNING
    GREEN         = _Dark.SUCCESS
    ROSE          = _Dark.DANGER

    TEXT_PRIMARY  = _Dark.TEXT

    FONT_BODY     = "Segoe UI"
    FONT_DISPLAY_SIMPLE = "Segoe UI"

    HEADER_H   = 60
    NAV_BTN_W  = 100
    GAP        = 12
    GAP_LG     = 24
    RADIUS     = 8
    RADIUS_LG  = 14

    BORDER_GLOW = _Dark.BORDER_FOCUS

    # Physics domain colour map (theme-independent â€” always vivid)
    DOMAIN_COLOURS: Dict[str, str] = {
        "Astrophysics":                      "#818CF8",
        "Atomic Physics":                    "#CF1682",
        "Classical Mechanics":               "#F5A623",
        "Characterization Techniques":       "#17AF5C",
        "Condensed Matter":                  "#3DD68C",
        "Electromagnetism":                  "#4A90E2",
        "Electronics":                       "#7D4AC0",
        "Fluid Dynamics":                    "#22D3EE",
        "Mathematical Physics":              "#E00B4B",
        "Nuclear Physics":                   "#F05B6A",
        "Optics":                            "#FBD24C",
        "Quantum Mechanics":                 "#A78BFA",
        "Relativity":                        "#FB923C",
        "Statistical Physics":               "#38BDF8",
        "Thermodynamics":                    "#F97316",
        "Waves & Oscillations":              "#4ADE80",
        "Tools":                             "#2B2431",
      
        
    }

    # Plot colour cycle (use index % 4 for series colouring)
    PLOT_COLOURS: Tuple[str, ...] = (
        _Dark.PLOT_LINE_1,
        _Dark.PLOT_LINE_2,
        _Dark.PLOT_LINE_3,
        _Dark.PLOT_LINE_4,
    )

    # â”€â”€ Theme switching â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    @classmethod
    def set_mode(cls, mode: str) -> None:
        """
        Switch the active palette to ``"dark"`` or ``"light"``.

        All DS.* colour attributes are rewritten in-place.  Any widget
        that references DS constants at paint / stylesheet-application time
        (rather than at construction time) will automatically use the new
        palette after the next repaint.
        """
        cls._mode = mode.lower()
        src = _Dark if cls._mode == "dark" else _Light

        cls.BACKGROUND      = src.BACKGROUND
        cls.CARD            = src.CARD
        cls.SURFACE         = src.SURFACE
        cls.SURFACE_RAISED  = src.SURFACE_RAISED
        cls.SURFACE_OVERLAY = src.SURFACE_OVERLAY

        cls.BORDER          = src.BORDER
        cls.BORDER_FOCUS    = src.BORDER_FOCUS
        cls.BORDER_SUBTLE   = src.BORDER_SUBTLE

        cls.TEXT            = src.TEXT
        cls.TEXT_SECONDARY  = src.TEXT_SECONDARY
        cls.TEXT_DISABLED   = src.TEXT_DISABLED
        cls.TEXT_INVERSE    = src.TEXT_INVERSE

        cls.ACCENT          = src.ACCENT
        cls.ACCENT_HOVER    = src.ACCENT_HOVER
        cls.ACCENT_PRESSED  = src.ACCENT_PRESSED
        cls.ACCENT_SUBTLE   = src.ACCENT_SUBTLE
        cls.ACCENT_GLOW     = src.ACCENT_GLOW

        cls.SUCCESS         = src.SUCCESS
        cls.SUCCESS_SUBTLE  = src.SUCCESS_SUBTLE
        cls.WARNING         = src.WARNING
        cls.WARNING_SUBTLE  = src.WARNING_SUBTLE
        cls.DANGER          = src.DANGER
        cls.DANGER_SUBTLE   = src.DANGER_SUBTLE
        cls.INFO            = src.INFO

        cls.GRID            = src.GRID
        cls.GRID_MAJOR      = src.GRID_MAJOR
        cls.CANVAS_BG       = src.CANVAS_BG
        cls.CANVAS_AXIS     = src.CANVAS_AXIS
        cls.PLOT_LINE_1     = src.PLOT_LINE_1
        cls.PLOT_LINE_2     = src.PLOT_LINE_2
        cls.PLOT_LINE_3     = src.PLOT_LINE_3
        cls.PLOT_LINE_4     = src.PLOT_LINE_4

        cls.PLOT_COLOURS = (
            src.PLOT_LINE_1,
            src.PLOT_LINE_2,
            src.PLOT_LINE_3,
            src.PLOT_LINE_4,
        )

        # Backwards-compat aliases
        cls.BG_BASE       = src.BACKGROUND
        cls.BG_SURFACE    = src.CARD
        cls.BG_ELEVATED   = src.SURFACE_RAISED
        cls.BG_WAVE_1     = src.SURFACE
        cls.BG_WAVE_2     = src.SURFACE_RAISED
        cls.BG_WAVE_3     = src.SURFACE_OVERLAY
        cls.BG_HEADER     = src.BACKGROUND
        cls.ACCENT_DIM    = src.ACCENT_SUBTLE
        cls.AMBER         = src.WARNING
        cls.GREEN         = src.SUCCESS
        cls.ROSE          = src.DANGER
        cls.TEXT_PRIMARY  = src.TEXT
        cls.TEXT_DISABLED = src.TEXT_DISABLED
        cls.BORDER_GLOW   = src.BORDER_FOCUS

    @classmethod
    def toggle(cls) -> str:
        """Toggle between dark and light; returns the new mode string."""
        new_mode = "light" if cls._mode == "dark" else "dark"
        cls.set_mode(new_mode)
        return new_mode

    @classmethod
    def is_dark(cls) -> bool:
        return cls._mode == "dark"

    @classmethod
    def mode(cls) -> str:
        return cls._mode

    # â”€â”€ Plot colour helpers â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    @classmethod
    def plot_colour(cls, index: int) -> str:
        """Return the plot series colour for the given zero-based series index."""
        return cls.PLOT_COLOURS[index % len(cls.PLOT_COLOURS)]

    @classmethod
    def domain_colour(cls, domain: str) -> str:
        """Return the accent colour for a physics domain name."""
        return cls.DOMAIN_COLOURS.get(domain, cls.ACCENT)

    # â”€â”€ Style string helpers â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # These return QSS-compatible style snippet strings so individual
    # widgets can compose their own stylesheets without duplicating logic.

    @classmethod
    def card_style(
        cls,
        bg:     str | None = None,
        border: str | None = None,
        radius: int | None = None,
    ) -> str:
        """
        Return a QFrame / QWidget QSS block for a card-style panel.

        All parameters are optional â€” defaults pull from the current palette.
        """
        bg_val     = bg     or cls.CARD
        border_val = border or cls.BORDER
        r          = radius if radius is not None else cls.RADIUS_LARGE
        return (
            f"background: {bg_val};"
            f" border: 1px solid {border_val};"
            f" border-radius: {r}px;"
        )

    @classmethod
    def button_style(
        cls,
        accent:  str | None = None,
        variant: str         = "default",
    ) -> str:
        """
        Return a QPushButton QSS block.

        variant options:
            "default"  â€” filled accent button
            "outline"  â€” transparent with accent border
            "ghost"    â€” no border, subtle hover
            "danger"   â€” red filled button
            "success"  â€” green filled button
        """
        a = accent or cls.ACCENT

        if variant == "default":
            return f"""
                QPushButton {{
                    background: {a};
                    border: 1px solid {a};
                    border-radius: {cls.RADIUS_MEDIUM}px;
                    color: {cls.TEXT_INVERSE};
                    font-size: {cls.FONT_NORMAL}px;
                    font-weight: {cls.WEIGHT_SEMIBOLD};
                    padding: 6px 18px;
                }}
                QPushButton:hover {{
                    background: {cls.ACCENT_HOVER};
                    border-color: {cls.ACCENT_HOVER};
                }}
                QPushButton:pressed {{
                    background: {cls.ACCENT_PRESSED};
                }}
                QPushButton:disabled {{
                    background: {cls.SURFACE_RAISED};
                    color: {cls.TEXT_DISABLED};
                    border-color: {cls.BORDER};
                }}
            """
        elif variant == "outline":
            return f"""
                QPushButton {{
                    background: transparent;
                    border: 1px solid {a};
                    border-radius: {cls.RADIUS_MEDIUM}px;
                    color: {a};
                    font-size: {cls.FONT_NORMAL}px;
                    font-weight: {cls.WEIGHT_SEMIBOLD};
                    padding: 6px 18px;
                }}
                QPushButton:hover {{
                    background: {cls.ACCENT_GLOW};
                }}
                QPushButton:pressed {{
                    background: {cls.ACCENT_SUBTLE};
                }}
                QPushButton:disabled {{
                    color: {cls.TEXT_DISABLED};
                    border-color: {cls.BORDER};
                }}
            """
        elif variant == "ghost":
            return f"""
                QPushButton {{
                    background: transparent;
                    border: 1px solid transparent;
                    border-radius: {cls.RADIUS_MEDIUM}px;
                    color: {cls.TEXT_SECONDARY};
                    font-size: {cls.FONT_NORMAL}px;
                    padding: 6px 18px;
                }}
                QPushButton:hover {{
                    background: {cls.SURFACE_RAISED};
                    color: {cls.TEXT};
                }}
                QPushButton:pressed {{
                    background: {cls.SURFACE_OVERLAY};
                }}
                QPushButton:disabled {{
                    color: {cls.TEXT_DISABLED};
                }}
            """
        elif variant == "danger":
            return f"""
                QPushButton {{
                    background: {cls.DANGER};
                    border: 1px solid {cls.DANGER};
                    border-radius: {cls.RADIUS_MEDIUM}px;
                    color: #FFFFFF;
                    font-size: {cls.FONT_NORMAL}px;
                    font-weight: {cls.WEIGHT_SEMIBOLD};
                    padding: 6px 18px;
                }}
                QPushButton:hover {{
                    background: {cls.DANGER_SUBTLE};
                    color: {cls.DANGER};
                }}
                QPushButton:disabled {{
                    background: {cls.SURFACE_RAISED};
                    color: {cls.TEXT_DISABLED};
                    border-color: {cls.BORDER};
                }}
            """
        elif variant == "success":
            return f"""
                QPushButton {{
                    background: {cls.SUCCESS};
                    border: 1px solid {cls.SUCCESS};
                    border-radius: {cls.RADIUS_MEDIUM}px;
                    color: #FFFFFF;
                    font-size: {cls.FONT_NORMAL}px;
                    font-weight: {cls.WEIGHT_SEMIBOLD};
                    padding: 6px 18px;
                }}
                QPushButton:hover {{
                    background: {cls.SUCCESS_SUBTLE};
                    color: {cls.SUCCESS};
                }}
                QPushButton:disabled {{
                    background: {cls.SURFACE_RAISED};
                    color: {cls.TEXT_DISABLED};
                    border-color: {cls.BORDER};
                }}
            """
        return ""

    @classmethod
    def input_style(cls) -> str:
        """Return QSS for QLineEdit / QSpinBox / QDoubleSpinBox / QComboBox."""
        return f"""
            background: {cls.SURFACE_RAISED};
            border: 1px solid {cls.BORDER};
            border-radius: {cls.RADIUS_MEDIUM}px;
            color: {cls.TEXT};
            font-size: {cls.FONT_NORMAL}px;
            padding: 5px 10px;
            selection-background-color: {cls.ACCENT_GLOW};
        """

    @classmethod
    def canvas_style(cls) -> str:
        """Return QSS background string for a simulation canvas widget."""
        return (
            f"background: {cls.CANVAS_BG};"
            f" border: 1px solid {cls.BORDER};"
            f" border-radius: {cls.RADIUS_MEDIUM}px;"
        )

    @classmethod
    def label_style(
        cls,
        size:   int  | None = None,
        colour: str  | None = None,
        weight: int  | None = None,
        mono:   bool         = False,
    ) -> str:
        """Return an inline QSS style string for a QLabel."""
        sz  = size   or cls.FONT_NORMAL
        col = colour or cls.TEXT
        wt  = weight or cls.WEIGHT_REGULAR
        ff  = cls.FONT_MONO if mono else cls.FONT_PRIMARY
        return (
            f"color: {col};"
            f" font-size: {sz}px;"
            f" font-weight: {wt};"
            f" font-family: {ff};"
            f" background: transparent;"
            f" border: none;"
            f" outline: none;"
        )

    @classmethod
    def slider_style(cls) -> str:
        """Return QSS for QSlider (horizontal)."""
        return f"""
            QSlider::groove:horizontal {{
                background: {cls.SURFACE_RAISED};
                height: 4px;
                border-radius: 2px;
            }}
            QSlider::handle:horizontal {{
                background: {cls.ACCENT};
                border: 2px solid {cls.ACCENT};
                width: 14px;
                height: 14px;
                margin: -5px 0;
                border-radius: 7px;
            }}
            QSlider::handle:horizontal:hover {{
                background: {cls.ACCENT_HOVER};
                border-color: {cls.ACCENT_HOVER};
            }}
            QSlider::sub-page:horizontal {{
                background: {cls.ACCENT};
                border-radius: 2px;
            }}
        """

    @classmethod
    def scrollbar_style(cls) -> str:
        """Return QSS for QScrollBar (vertical and horizontal)."""
        return f"""
            QScrollBar:vertical {{
                background: {cls.SURFACE};
                width: 6px;
                border-radius: 3px;
                margin: 0;
            }}
            QScrollBar::handle:vertical {{
                background: {cls.BORDER};
                border-radius: 3px;
                min-height: 20px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {cls.ACCENT};
            }}
            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {{ height: 0; }}
            QScrollBar:horizontal {{
                background: {cls.SURFACE};
                height: 6px;
                border-radius: 3px;
                margin: 0;
            }}
            QScrollBar::handle:horizontal {{
                background: {cls.BORDER};
                border-radius: 3px;
                min-width: 20px;
            }}
            QScrollBar::handle:horizontal:hover {{
                background: {cls.ACCENT};
            }}
            QScrollBar::add-line:horizontal,
            QScrollBar::sub-line:horizontal {{ width: 0; }}
        """

    # â”€â”€ Full global stylesheet â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    @classmethod
    def stylesheet(cls) -> str:
        """
        Return the complete global QSS stylesheet for QApplication.

        Apply once at startup and after every theme switch:
            app.setStyleSheet(DS.stylesheet())
        """
        return f"""
        /* â”€â”€ Base â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ */
        QWidget {{
            background: {cls.BACKGROUND};
            color: {cls.TEXT};
            font-family: 'Segoe UI', 'Arial', sans-serif;
            font-size: {cls.FONT_NORMAL}px;
        }}
        QFrame, QGroupBox {{
            background: transparent;
        }}
        QScrollArea, QScrollArea > QWidget > QWidget {{
            background: transparent;
        }}

        /* â”€â”€ Scrollbars â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ */
        {cls.scrollbar_style()}

        /* â”€â”€ Inputs â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ */
        QLineEdit, QSpinBox, QDoubleSpinBox {{
            {cls.input_style()}
        }}
        QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
            border-color: {cls.BORDER_FOCUS};
        }}
        QComboBox {{
            {cls.input_style()}
        }}
        QComboBox::drop-down {{
            border: none;
            padding-right: 8px;
        }}
        QComboBox QAbstractItemView {{
            background: {cls.SURFACE_OVERLAY};
            border: 1px solid {cls.BORDER};
            border-radius: {cls.RADIUS_MEDIUM}px;
            color: {cls.TEXT};
            selection-background-color: {cls.ACCENT_GLOW};
            selection-color: {cls.ACCENT};
        }}

        /* â”€â”€ Buttons â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ */
        QPushButton {{
            background: {cls.SURFACE_RAISED};
            border: 1px solid {cls.BORDER};
            border-radius: {cls.RADIUS_MEDIUM}px;
            color: {cls.TEXT};
            font-size: {cls.FONT_NORMAL}px;
            padding: 6px 16px;
        }}
        QPushButton:hover {{
            background: {cls.SURFACE_OVERLAY};
            border-color: {cls.ACCENT};
            color: {cls.ACCENT};
        }}
        QPushButton:pressed {{
            background: {cls.ACCENT_GLOW};
        }}
        QPushButton:disabled {{
            color: {cls.TEXT_DISABLED};
            border-color: {cls.BORDER_SUBTLE};
            background: {cls.SURFACE};
        }}

        /* â”€â”€ Sliders â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ */
        {cls.slider_style()}

        /* â”€â”€ Labels â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ */
        QLabel {{
            background: transparent;
            color: {cls.TEXT};
            border: none;
            outline: none;
        }}
        QLabel[class="title"] {{
            font-size: {cls.FONT_XL}px;
            font-weight: {cls.WEIGHT_BOLD};
            color: {cls.TEXT};
        }}
        QLabel[class="subtitle"] {{
            font-size: {cls.FONT_LARGE}px;
            font-weight: {cls.WEIGHT_SEMIBOLD};
            color: {cls.TEXT_SECONDARY};
        }}
        QLabel[class="caption"] {{
            font-size: {cls.FONT_SMALL}px;
            color: {cls.TEXT_SECONDARY};
        }}
        QLabel[class="mono"] {{
            font-family: 'JetBrains Mono', 'Consolas', monospace;
            font-size: {cls.FONT_NORMAL}px;
            color: {cls.ACCENT};
        }}
        QLabel[class="section"] {{
            font-size: {cls.FONT_MEDIUM}px;
            font-weight: {cls.WEIGHT_SEMIBOLD};
            color: {cls.ACCENT};
            letter-spacing: 0.5px;
        }}

        /* â”€â”€ Lists â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ */
        QListWidget {{
            background: {cls.CARD};
            border: 1px solid {cls.BORDER};
            border-radius: {cls.RADIUS_MEDIUM}px;
            padding: 4px;
            outline: none;
        }}
        QListWidget::item {{
            padding: 8px 12px;
            border-radius: {cls.RADIUS_SMALL}px;
            color: {cls.TEXT_SECONDARY};
        }}
        QListWidget::item:selected {{
            background: {cls.ACCENT_GLOW};
            color: {cls.ACCENT};
        }}
        QListWidget::item:hover:!selected {{
            background: {cls.SURFACE_RAISED};
            color: {cls.TEXT};
        }}

        /* â”€â”€ Tab widget â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ */
        QTabWidget::pane {{
            border: 1px solid {cls.BORDER};
            border-radius: {cls.RADIUS_MEDIUM}px;
            background: {cls.CARD};
        }}
        QTabBar::tab {{
            background: {cls.SURFACE};
            border: 1px solid {cls.BORDER};
            border-bottom: none;
            border-top-left-radius: {cls.RADIUS_SMALL}px;
            border-top-right-radius: {cls.RADIUS_SMALL}px;
            padding: 6px 14px;
            color: {cls.TEXT_SECONDARY};
            font-size: {cls.FONT_NORMAL}px;
        }}
        QTabBar::tab:selected {{
            background: {cls.CARD};
            color: {cls.ACCENT};
            font-weight: {cls.WEIGHT_SEMIBOLD};
        }}
        QTabBar::tab:hover:!selected {{
            color: {cls.TEXT};
            background: {cls.SURFACE_RAISED};
        }}

        /* â”€â”€ Tooltips â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ */
        QToolTip {{
            background: {cls.SURFACE_OVERLAY};
            color: {cls.TEXT};
            border: 1px solid {cls.BORDER};
            border-radius: {cls.RADIUS_SMALL}px;
            padding: 4px 8px;
            font-size: {cls.FONT_SMALL}px;
        }}

        /* â”€â”€ Progress bar â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ */
        QProgressBar {{
            background: {cls.SURFACE_RAISED};
            border: 1px solid {cls.BORDER};
            border-radius: {cls.RADIUS_SMALL}px;
            text-align: center;
            color: {cls.TEXT};
            font-size: {cls.FONT_SMALL}px;
        }}
        QProgressBar::chunk {{
            background: {cls.ACCENT};
            border-radius: {cls.RADIUS_SMALL}px;
        }}

        /* â”€â”€ Separators â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ */
        QFrame[frameShape="4"], QFrame[frameShape="5"] {{
            color: {cls.BORDER_SUBTLE};
            background: {cls.BORDER_SUBTLE};
        }}

        /* â”€â”€ CheckBox & RadioButton â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ */
        QCheckBox, QRadioButton {{
            color: {cls.TEXT};
            font-size: {cls.FONT_NORMAL}px;
            spacing: {cls.SPACE_SM}px;
            background: transparent;
        }}
        QCheckBox::indicator, QRadioButton::indicator {{
            width: 16px;
            height: 16px;
            border: 1px solid {cls.BORDER};
            border-radius: {cls.RADIUS_SMALL}px;
            background: {cls.SURFACE_RAISED};
        }}
        QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
            background: {cls.ACCENT};
            border-color: {cls.ACCENT};
        }}

        /* â”€â”€ Matplotlib canvases â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ */
        FigureCanvasQTAgg {{
            font-family: Arial;
        }}
        """

    # â”€â”€ get_stylesheet alias (required by ThemeManager interface) â”€â”€â”€â”€â”€â”€â”€â”€â”€

    @classmethod
    def get_stylesheet(cls) -> str:
        """Alias for ``stylesheet()`` â€” matches ThemeManager API."""
        return cls.stylesheet()

