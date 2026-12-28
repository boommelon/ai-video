"""Style Component Library V2.0 Verification & Regression Tests (_lib/test_style_library_v2.py)."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import style_packs  # noqa: E402
from visual_atoms import check_recipe, skins_py  # noqa: E402


def test_catalog_and_skins_json_valid():
    cat_path = HERE / "visual_atoms" / "catalog.json"
    skins_path = HERE / "visual_atoms" / "skins.json"
    cat = json.loads(cat_path.read_text(encoding="utf-8"))
    skins = json.loads(skins_path.read_text(encoding="utf-8"))
    assert cat["schema_version"] == "2.0"
    assert skins["schema_version"] == "2.0"
    assert len(skins["skins"]) == 8
    assert set(cat["style_skins"]) == set(skins["skins"].keys())
    for slot in ("surface", "telemetry", "typography", "metaphor", "animation", "transition"):
        assert slot in cat["slots"] and len(cat["slots"][slot]) >= 2
    assert len(cat["slots"]["metaphor"]) >= 7
    print("[PASS] test_catalog_and_skins_json_valid")


def test_python_skins_render_all_8():
    ids = skins_py.list_skin_ids()
    assert len(ids) == 8
    for sid in ids:
        img = skins_py.render_skin_surface(sid, width=320, height=240, seed=3)
        assert img.size == (320, 240)
        assert img.mode == "RGB"
        ext = img.getextrema()
        # Non-blank visual range check on every skin
        spread = max(hi - lo for lo, hi in ext)
        assert spread >= 25, f"Skin {sid} looks suspiciously flat: extrema={ext}"
    print("[PASS] test_python_skins_render_all_8")


def test_anti_repetition_and_style_packs_bridge():
    # Legacy STYLE_PACKS must stay intact for studio.py
    for legacy in ("daylight_bento", "noir_terminal", "editorial_neopop", "infinite_whiteboard", "iso_3d_factory", "vibe_cinema_9x16"):
        assert legacy in style_packs.STYLE_PACKS

    fresh = check_recipe.list_fresh_skins(lookback=3)
    assert len(fresh["fresh_skins"]) >= 5
    # Recent episode b004 used pop_manga_zine -> must trigger skin collision!
    col = check_recipe.check_recipe_freshness([], lookback=3, proposed_skin="pop_manga_zine")
    assert col["ok"] is False and col["skin_collision"] is True

    # A brand new skin like risograph_editorial must pass
    ok = check_recipe.check_recipe_freshness(["wall_and_gap_fresh"], lookback=3, proposed_skin="risograph_editorial")
    assert ok["ok"] is True

    # Cross-species recommendation must pick distinct families
    rec = style_packs.recommend_visual_skins("哲理寓言反转", top_k=3)
    fams = [r["family"] for r in rec["recommended"]]
    assert len(fams) == len(set(fams)) == 3
    print("[PASS] test_anti_repetition_and_style_packs_bridge")


def test_remotion_exports_bundle_cleanly():
    esbuild = HERE / "node_modules" / ".bin" / "esbuild"
    if not esbuild.is_file():
        print("[SKIP] test_remotion_exports_bundle_cleanly (esbuild missing)")
        return
    p1 = subprocess.run(
        [
            str(esbuild),
            str(HERE / "src" / "index.ts"),
            "--bundle",
            "--platform=browser",
            "--format=esm",
            "--external:react",
            "--external:react-dom",
            "--external:remotion",
            "--external:@remotion/paths",
            "--external:@remotion/three",
            "--external:three",
            "--external:@react-three/fiber",
            "--external:@react-three/drei",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "AnimationCraft" in p1.stdout or len(p1.stdout) > 50_000
    p2 = subprocess.run(
        [
            str(esbuild),
            str(HERE / "visual_atoms" / "comic_pop_kit.tsx"),
            "--bundle",
            "--platform=browser",
            "--format=esm",
            "--external:react",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "SlicedValue" in p2.stdout and "SlicedScore83" in p2.stdout
    print("[PASS] test_remotion_exports_bundle_cleanly")


if __name__ == "__main__":
    test_catalog_and_skins_json_valid()
    test_python_skins_render_all_8()
    test_anti_repetition_and_style_packs_bridge()
    test_remotion_exports_bundle_cleanly()
    print("ALL STYLE LIBRARY V2.0 TESTS PASSED")
