"""Theme and icon helpers for the DataMentor desktop client.

Legacy theme helpers remain available lazily so importing the package stays
fast and does not pull optional icon/animation code into startup.
"""

from app.theme.theme_manager import apply_theme, mode_label, resolve_mode

__all__ = [
    "apply_theme",
    "mode_label",
    "resolve_mode",
    "LightTheme",
    "IconManager",
    "icon_manager",
    "SVGIconGenerator",
    "svg_icon_generator",
    "AnimationManager",
    "animation_manager",
]


def __getattr__(name: str):
    if name == "LightTheme":
        from app.theme.light_theme import LightTheme

        return LightTheme
    if name in {"IconManager", "icon_manager"}:
        from app.theme.icon_manager import IconManager, icon_manager

        return {"IconManager": IconManager, "icon_manager": icon_manager}[name]
    if name in {"SVGIconGenerator", "svg_icon_generator"}:
        from app.theme.svg_icons import SVGIconGenerator, svg_icon_generator

        return {"SVGIconGenerator": SVGIconGenerator, "svg_icon_generator": svg_icon_generator}[name]
    if name in {"AnimationManager", "animation_manager"}:
        from app.theme.animation_manager import AnimationManager, animation_manager

        return {"AnimationManager": AnimationManager, "animation_manager": animation_manager}[name]
    raise AttributeError(name)
