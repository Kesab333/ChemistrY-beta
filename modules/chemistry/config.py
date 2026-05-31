"""ChemistrY application runtime metadata."""

CHEMISTRY_MODULE_CONFIG = {
    "id": "chemistry",
    "name": "ChemistrY",
    "display_name": "ChemistrY Simulation Software",
    "version": "1.0.0",
    "entry_point": "modules.chemistry.main:run",
    "icon": "assets/icons/chemistry.png",
    "license_product_code": "CHEMISTRY",
    "settings_namespace": "chemistry",
    "enabled": True,
    "selector_description": (
        "Launch ChemistrY Simulation Software with the existing licensing, "
        "settings, update, and logging infrastructure."
    ),
    "hero_title": "ChemistrY Simulation Software",
    "hero_subtitle": (
        "Explore simulations, labs, and interactive experiments in the "
        "dedicated ChemistrY desktop experience."
    ),
    "about_description": (
        "ChemistrY is the standalone desktop experience built on the existing "
        "platform infrastructure. It reuses the same account, licensing, "
        "settings, update, and logging systems without changing the backend."
    ),
    "splash_tagline": "Observe. React. Understand.",
    "splash_footer": "© 2026 ChemistrY · Simulation Software",
    "application_info_name": "ChemistrY Simulation Software",
    "update_service_name": "ChemistrY update service",
    "empty_catalog_message": (
        "No ChemistrY simulations are available right now.\n"
        "Add modules to the 'simulation/' folder to populate this catalog."
    ),
    "default_domains": (),
    "show_grade_grid": False,
}
