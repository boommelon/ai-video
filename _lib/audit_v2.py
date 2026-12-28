"""通用发布前特征体检脚本 v2（读取 av_feats_v2 + feature_targets_v2.json，可选 voice_metrics.json / timeline.json）。
用法：
  ~/.venvs/tools/bin/python _lib/audit_v2.py <video.mp4> [--voice voice_metrics.json] [--timeline timeline.json] [--out report.json]
"""
import argparse, json, os, re, subprocess, sys, tempfile

TOOLS_DIR = os.path.expanduser('~/assistant-home/work/video-ops/tools')
sys.path.insert(0, TOOLS_DIR)
import av_feats_v2 as AV2  # noqa: E402

FF = os.environ.get('FFMPEG') or os.path.expanduser('~/bin/ffmpeg')
DEFAULT_TARGETS = os.path.expanduser('~/assistant-home/work/ai-video/feature_targets_v2.json')


def lufs(path):
    st = subprocess.run([FF, '-i', path, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True, errors='replace').stderr
    vals = re.findall(r'I:\s+(-?[\d.]+) LUFS', st)
    return float(vals[-1]) if vals else None


def check_rule(checks, av, key, op, thr, category):
    if key not in av or av[key] is None:
        return
    val = float(av[key])
    ok = (val >= thr) if op == '>=' else (val <= thr)
    checks.append({
        'category': category,
        'metric': key,
        'value': round(val, 4),
        'rule': f'{op} {thr}',
        'ok': bool(ok),
    })


def audit(mp4, targets_path=DEFAULT_TARGETS, voice_json=None, timeline_json=None):
    targets = json.load(open(targets_path, encoding='utf-8'))
    vid, av, err = AV2.one(mp4)
    if err:
        raise RuntimeError(f'av_feats_v2 failed: {err}')

    checks = []
    vs = targets['visual_spatial_targets']
    check_rule(checks, av, 'v_bright', '>=', vs['v_bright']['hard_min'], 'visual_spatial')
    check_rule(checks, av, 'v_dark_ratio', '<=', vs['v_dark_ratio']['hard_max'], 'visual_spatial')
    check_rule(checks, av, 'v_fg', '>=', vs['v_fg']['hard_min'], 'visual_spatial')
    check_rule(checks, av, 'v_fg_center', '>=', vs['v_fg_center']['hard_min'], 'visual_spatial')
    check_rule(checks, av, 'v_edge', '>=', vs['v_edge']['hard_min'], 'visual_spatial')
    check_rule(checks, av, 'v_edge', '<=', vs['v_edge']['hard_max'], 'visual_spatial')
    check_rule(checks, av, 'v_edge_p95', '<=', vs['v_edge_p95']['hard_max'], 'visual_spatial')
    check_rule(checks, av, 'v_center_motion_ratio', '>=', vs['v_center_motion_ratio']['hard_min'], 'visual_spatial')
    check_rule(checks, av, 'v_color_std_t', '>=', vs['v_color_std_t']['hard_min'], 'visual_spatial')

    tr = targets['temporal_rhythm_targets']
    check_rule(checks, av, 'v_motion', '>=', tr['v_motion']['hard_min'], 'temporal_rhythm')
    check_rule(checks, av, 'v_motion_3s', '>=', tr['v_motion_3s']['hard_min'], 'temporal_rhythm')
    check_rule(checks, av, 'v_motion_hook_ratio', '>=', tr['v_motion_hook_ratio']['hard_min'], 'temporal_rhythm')
    check_rule(checks, av, 'v_static_ratio', '<=', tr['v_static_ratio']['hard_max'], 'temporal_rhythm')
    check_rule(checks, av, 'v_max_static_run', '<=', tr['v_max_static_run']['hard_max'], 'temporal_rhythm')
    check_rule(checks, av, 'v_change_1s', '>=', tr['v_change_1s']['hard_min'], 'temporal_rhythm')
    check_rule(checks, av, 'v_active_ratio', '>=', tr['v_active_ratio']['hard_min'], 'temporal_rhythm')
    check_rule(checks, av, 'v_scene_diversity', '>=', tr['v_scene_diversity']['hard_min'], 'temporal_rhythm')
    check_rule(checks, av, 'cuts_per_min', '>=', tr['cuts_per_min']['hard_min'], 'temporal_rhythm')
    check_rule(checks, av, 'first_cut_t', '<=', tr['first_cut_t']['hard_max'], 'temporal_rhythm')
    check_rule(checks, av, 'cut_on_beat', '>=', tr['cut_on_beat']['hard_min'], 'temporal_rhythm')
    check_rule(checks, av, 'v_shot_cv', '>=', tr['v_shot_cv']['hard_min'], 'temporal_rhythm')

    ru = targets['readability_ui_targets']
    check_rule(checks, av, 'v_sub_contrast', '>=', ru['v_sub_contrast']['hard_min'], 'readability_ui')
    check_rule(checks, av, 'v_first_3s_high_contrast', '>=', ru['v_first_3s_high_contrast']['hard_min'], 'readability_ui')
    if av.get('vertical'):
        uz = ru['vertical_ui_safe_zone']
        check_rule(checks, av, 'v_ui_bot_bright_ratio', '<=', uz['v_ui_bot_bright_ratio_max'], 'readability_ui')
        check_rule(checks, av, 'v_ui_bot_bright_max', '<=', uz['v_ui_bot_bright_max_cap'], 'readability_ui')
        check_rule(checks, av, 'v_ui_right_bright_ratio', '<=', uz['v_ui_right_bright_ratio_max'], 'readability_ui')

    ac = targets['audio_clarity_targets']
    check_rule(checks, av, 'a_onset_rate', '>=', ac['a_onset_rate']['hard_min'], 'audio_clarity')
    check_rule(checks, av, 'a_onset_3s', '>=', ac['a_onset_3s']['hard_min'], 'audio_clarity')
    check_rule(checks, av, 'a_first_onset_t', '<=', ac['a_first_onset_t']['hard_max'], 'audio_clarity')
    check_rule(checks, av, 'a_onset_cv', '>=', ac['a_onset_cv']['hard_min'], 'audio_clarity')
    check_rule(checks, av, 'a_centroid', '>=', ac['a_centroid']['hard_min'], 'audio_clarity')
    check_rule(checks, av, 'a_voice_ratio', '>=', ac['a_voice_ratio']['hard_min'], 'audio_clarity')
    check_rule(checks, av, 'a_high_ratio', '>=', ac['a_high_ratio']['hard_min'], 'audio_clarity')
    check_rule(checks, av, 'a_voice_snr_proxy', '>=', ac['a_voice_snr_proxy']['hard_min'], 'audio_clarity')
    check_rule(checks, av, 'a_silence', '<=', ac['a_silence']['hard_max'], 'audio_clarity')

    lu = lufs(mp4)
    lufs_ok = (lu is not None) and abs(lu - ac['a_db']['lufs_target']) <= ac['a_db']['lufs_tolerance']

    voice_checks = []
    if voice_json and os.path.exists(voice_json):
        vm = json.load(open(voice_json, encoding='utf-8'))
        vp = targets['voice_prosody_targets']
        voice_checks = [
            {'metric': 'rate', 'value': vm['rate'], 'rule': '3.8..5.0', 'ok': 3.8 <= vm['rate'] <= 5.0},
            {'metric': 'pause_n_min', 'value': vm['pause_n_min'], 'rule': f"<= {vp['pause_n_min']['hard_max']}", 'ok': vm['pause_n_min'] <= vp['pause_n_min']['hard_max']},
            {'metric': 'run_mean', 'value': vm['run_mean'], 'rule': f">= {vp['run_mean_sec']['hard_min']}", 'ok': vm['run_mean'] >= vp['run_mean_sec']['hard_min']},
            {'metric': 'pause_cv', 'value': vm['pause_cv'], 'rule': f">= {vp['pause_cv']['hard_min']}", 'ok': vm['pause_cv'] >= vp['pause_cv']['hard_min']},
            {'metric': 'f0_std_st', 'value': vm['f0_std_st'], 'rule': f">= {vp['f0_std_st']['hard_min']}", 'ok': vm['f0_std_st'] >= vp['f0_std_st']['hard_min']},
        ]

    dsl_errors = []
    if timeline_json and os.path.exists(timeline_json):
        tl = json.load(open(timeline_json, encoding='utf-8'))
        segs = tl.get('segments', [])
        for i in range(len(segs) - 1):
            if segs[i]['t'] >= segs[i + 1]['t']:
                dsl_errors.append(f"segment order error at {segs[i]['id']}")
        cues = tl.get('cues', [])
        for i in range(len(cues) - 1):
            if cues[i]['t1'] > cues[i + 1]['t0'] + 1e-3:
                dsl_errors.append(f"cue overlap {cues[i]['id']} -> {cues[i+1]['id']}")

    passed = sum(1 for c in checks if c['ok'])
    failed = [c for c in checks if not c['ok']]
    return {
        'id': vid,
        'summary': {'passed': passed, 'total': len(checks), 'lufs': lu, 'lufs_ok': lufs_ok, 'dsl_errors': dsl_errors},
        'failed_checks': failed,
        'voice_checks': voice_checks,
        'all_checks': checks,
        'av_feats_v2': av,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('video')
    ap.add_argument('--targets', default=DEFAULT_TARGETS)
    ap.add_argument('--voice')
    ap.add_argument('--timeline')
    ap.add_argument('--out')
    args = ap.parse_args()

    rep = audit(args.video, args.targets, args.voice, args.timeline)
    if args.out:
        json.dump(rep, open(args.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    s = rep['summary']
    print(f"[{rep['id']}] v2 audit: {s['passed']}/{s['total']} passed | LUFS={s['lufs']} ({'ok' if s['lufs_ok'] else 'FAIL'})")
    if rep['failed_checks']:
        print('Failed items:')
        for c in rep['failed_checks']:
            print(f"  - [{c['category']}] {c['metric']} = {c['value']} (need {c['rule']})")


if __name__ == '__main__':
    main()
