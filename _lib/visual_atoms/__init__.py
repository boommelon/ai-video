"""Composable Visual Atoms Library (_lib/visual_atoms · V2.0).

Breaks AI aesthetic convergence with 8 unified cross-engine Style Skins
(shared 1:1 with Remotion `_lib/src/StyleSkins.tsx`), plus PyTorch CUDA surfaces,
non-pill telemetry, anti-box typography, and species-switch transitions.
"""
from .skins_py import (
    get_skin,
    list_skin_ids,
    load_skins,
    render_skin_surface,
)
from .telemetry import (
    draw_arch_leader_callout,
    draw_film_edge_code,
    draw_swiss_hairline_header,
)
from .typography import (
    draw_behind_subject_giant,
    draw_editorial_split_quote,
    draw_rubber_stamp_seal,
)

# Optional PyTorch CUDA surfaces & transitions (remain 100% backwards-compatible when torch is installed)
__all__ = [
    "load_skins",
    "list_skin_ids",
    "get_skin",
    "render_skin_surface",
    "draw_swiss_hairline_header",
    "draw_arch_leader_callout",
    "draw_film_edge_code",
    "draw_behind_subject_giant",
    "draw_editorial_split_quote",
    "draw_rubber_stamp_seal",
]

try:
    from .surfaces import (
        render_surface_daylight_concrete,
        render_surface_klein_blueprint,
        render_surface_swiss_porcelain,
    )
    from .transitions import (
        apply_blueprint_curtain,
        apply_invert_beat_flash,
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
