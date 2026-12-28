"""Turn a two-party action brief into exploratory and shot-directed prompts."""


def _object(value, path):
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected an object")
    return value


def _text(value, path):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{path}: expected nonempty text")
    return value.strip()


def _fields(obj, path, required, optional=""):
    _object(obj, path)
    return {key: _text(obj.get(key), f"{path}.{key}")
            for key in (required + " " + optional).split()
            if key in obj or key in required.split()}


def _shots(brief, names):
    rows = brief.get("shots")
    if not isinstance(rows, list) or not rows:
        raise ValueError("shots: expected a nonempty list")
    last_end = 0
    seen = set()
    for index, row in enumerate(rows):
        path = f"shots[{index}]"
        shot = _fields(row, path, "name lead action response result watch", "focus")
        if shot["name"] in seen:
            raise ValueError(f"{path}.name: duplicate shot")
        seen.add(shot["name"])
        if shot["lead"] not in names:
            raise ValueError(f"{path}.lead: unknown cast member")
        shot["other"] = next(name for name in names if name != shot["lead"])
        shot["turn"] = row.get("turn", False)
        if type(shot["turn"]) is not bool:
            raise ValueError(f"{path}.turn: expected boolean")
        if "start" in row or "end" in row:
            start, end = row.get("start"), row.get("end")
            if type(start) is not int or type(end) is not int or not last_end <= start < end:
                raise ValueError(f"{path}: expected ordered, disjoint [start, end) frames")
            shot.update(start=start, end=end)
            last_end = end
        yield shot


def direct(brief):
    """Return Chinese prompts, shot notes and review questions without I/O."""
    story = _fields(brief, "brief", "intent direction evidence", "prop scale")
    cast = _object(brief.get("cast"), "cast")
    if len(cast) != 2:
        raise ValueError("cast: expected two distinct names")
    common = [story["intent"]]
    for name, actor in cast.items():
        if _text(name, "cast name") != name:
            raise ValueError("cast name: unexpected outer spaces")
        detail = _fields(actor, f"cast.{name}", "role weakness")
        common.append(f"{name}是{detail['role']}，{detail['weakness']}")
    for key in ("prop", "scale", "direction"):
        if key in story:
            common.append(story[key])
    refs = _fields(brief.get("references", {}), "references", "", "board first_frame pose_video")
    for key, label, purpose in (("board", "设定板", "核对造型和身份，不入镜"),
                                ("first_frame", "首帧", "确定开场站位和构图"),
                                ("pose_video", "姿态视频", "只参考走位和节奏")):
        if key in refs:
            common.append(f"若提供且支持{label}《{refs[key]}》，用它{purpose}")
    header = "。".join(common) + "。"
    shots = list(_shots(brief, cast))
    short = [header]
    guided = [header]
    review = [f"换景别后是否仍能辨清两人和方向？{story['direction']}"]
    if "scale" in story:
        review.append(f"同景深下对照实物和人物，比例是否保持？{story['scale']}")
    previous = None
    for i, shot in enumerate(shots, 1):
        move = f"{shot['lead']}{shot['action']}时，{shot['other']}{shot['response']}"
        beat = ("转势，" if shot["turn"] else "") + move + "，" + shot["result"] + "。"
        if i == 1 or shot["turn"]:
            short.append(beat)
        title = f"镜{i}·{shot['name']}"
        if "start" in shot:
            title += f" [{shot['start']},{shot['end']})帧"
        setup = f"{shot['focus']}。" if "focus" in shot else ""
        if previous:
            shot["carry"] = previous["watch"]
            setup += f"承接上镜，{shot['carry']}。"
        shot["prompt"] = setup + beat + f"镜尾看清{shot['watch']}。"
        guided.append(f"{title}｜{shot['prompt']}")
        cut = f"镜{i}→{i+1}" if i < len(shots) else "收尾"
        review.append(f"{cut}，能否看清{shot['result']}？核对{shot['watch']}。")
        previous = shot
    ending = f"给结果留一拍，{story['evidence']}。"
    short.append(ending)
    guided.append(ending)
    review.append(f"不用旁白能否看出结果？{story['evidence']}")
    return {"open": "".join(short), "guided": "\n".join(guided),
            "shots": shots, "review": review}
