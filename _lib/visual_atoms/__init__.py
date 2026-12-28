"""Composable Visual Atoms Library (_lib/visual_atoms · V2.0).

Breaks AI aesthetic convergence with 8 unified cross-engine Style Skins
(shared 1:1 with Remotion `_lib/src/StyleSkins.tsx`), plus PyTorch CUDA surfaces,
non-pill telemetry, anti-box typography, and species-switch transitions.
"""
from importlib import import_module

# Python's test discovery visits packages even for an unrelated file pattern.
# Import each optional renderer only when its first public function is used.
_EXPORTS = {
    "skins_py": ("load_skins", "list_skin_ids", "get_skin", "render_skin_surface"),
    "telemetry": ("draw_swiss_hairline_header", "draw_arch_leader_callout", "draw_film_edge_code"),
    "typography": ("draw_behind_subject_giant", "draw_editorial_split_quote", "draw_rubber_stamp_seal"),
}
__all__ = [name for group in _EXPORTS.values() for name in group]


def __getattr__(name):
    for module, functions in _EXPORTS.items():
        if name in functions:
            value = getattr(import_module(f".{module}", __name__), name)
            globals()[name] = value
            return value
    raise AttributeError(name)


try:
    from .surfaces import (
        render_surface_daylight_concrete as render_surface_daylight_concrete,
        render_surface_klein_blueprint as render_surface_klein_blueprint,
        render_surface_swiss_porcelain as render_surface_swiss_porcelain,
    )
    from .transitions import (
        apply_blueprint_curtain as apply_blueprint_curtain,
        apply_invert_beat_flash as apply_invert_beat_flash,
    )
    __all__.extend([
        "render_surface_daylight_concrete",
        "render_surface_klein_blueprint",
        "render_surface_swiss_porcelain",
        "apply_invert_beat_flash",
        "apply_blueprint_curtain",
    ])
except ImportError:
    pass
