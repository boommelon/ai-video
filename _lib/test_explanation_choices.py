"""Regression for the false variety seen in the original seven-shot demo."""
import json
import pathlib
import subprocess
import sys

import style_packs
from visual_atoms.check_recipe import check_explanation_choices

ROOT = pathlib.Path(__file__).resolve().parent
LAB = ROOT/'showcase'/'directions'


def test_choices():
    choices = json.loads((LAB/'choices.json').read_text(encoding='utf-8'))
    assert check_explanation_choices(choices)['ok']
    same = [dict(c, layout="four corners", overlays=["title@top-left", "stamp@top-right"], skin=s)
            for c, s in zip(choices, style_packs.list_visual_skins())]
    report = check_explanation_choices(same)
    assert not report['ok']
    assert report['repeated']['overlays']['title@top-left'] == [1, 2, 3]
    assert report['repeated']['layouts']['four corners'] == [1, 2, 3]
    book = json.loads((ROOT/'visual_atoms'/'directions.json').read_text(encoding='utf8'))
    assert check_explanation_choices([dict(direction=k) for k in book])['ok']
    for topic in ['并发测试', '日志实测', '压力', '招聘决策', '陌生题']:
        rec = style_packs.recommend_explanations(topic)
        assert len(rec) == len({x['text'] for x in rec}) == len({x['family'] for x in rec}) == 3
    assert style_packs.recommend_explanations('订单日志延迟')[0]['id'] == 'receipt'
    assert style_packs.recommend_explanations('订单日志延迟', recent=('receipt',))[0]['id'] != 'receipt'
    for broken in [[], [dict(direction='bogus')]*2, [dict(direction='edit', overlays='banner')]*3]:
        try:
            check_explanation_choices(broken)
        except ValueError:
            continue
        raise AssertionError(broken)
    print('Choice checks OK')


def test_audition_cut_in_exported_files():
    """The two-scene fixture has one unambiguous cut. Verify it in decoded media."""
    if not (LAB.parent / "out/directions/synced/sample_plan.json").is_file():
        print("[SKIP] exported study not packaged")
        return
    import av
    import numpy as np
    import audio_anatomy

    folder = LAB.parent / "out/directions"
    synced = folder / "synced"
    plan = json.loads((synced / "sample_plan.json").read_text(encoding="utf8"))
    _, target, end = plan["audio_plan"]["boundaries_frames"]
    assert (target, end) == (91, 150)
    for path, expected in ((folder / "kitchen_study_720p.mp4", 75),
                           (synced / "kitchen_study_720p.mp4", target),
                           (synced / "kitchen_study_1080p.mp4", target)):
        gray, pts = [], []
        with av.open(str(path)) as container:
            container.streams.video[0].thread_count = 1
            for frame in container.decode(video=0):
                gray.append(frame.reformat(128, 72, format="gray").to_ndarray())
                pts.append(frame.time)
        jumps = np.abs(np.diff(np.asarray(gray, dtype="float32"), axis=0)).mean(axis=(1, 2))
        cut = 1 + int(np.argmax(jumps))
        assert len(pts) == end and cut == expected, (path, cut, len(pts))
        if expected == target:
            report = audio_anatomy.analyze_audio(path)[0]
            nearest = min(abs(pts[cut] - d["t"]) for d in report["drop_candidates"])
            assert nearest <= 0.5 / plan["fps"], (path, nearest)
        print(path.relative_to(folder), "cut", cut, "PTS", round(pts[cut], 6))


if __name__ == '__main__':
    test_choices()
    test_audition_cut_in_exported_files()
    subprocess.run(['node', str(LAB/'test.mjs')],check=True)
    subprocess.run([sys.executable, str(ROOT/'shotlist_gate.py'), '--validate',str(LAB/'shotlist.json'), '--strict'],check=True,stdout=subprocess.DEVNULL)
