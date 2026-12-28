"""Read the published, offline research snapshot and rebuild its four tables.

No account, media, weights, or live platform data are accessed. All paths are
relative to the repository except the explicitly selected output directory.
"""

from __future__ import annotations

import argparse
import csv
import json
from io import StringIO
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

STUDY = Path(__file__).resolve().parents[1] / "docs" / "staging" / "research"
BOOK = "动作研究数据.xlsx"
FILMS = "镜头变化采样.csv"
RETURNS = "公开回片检出对照.csv"
MOTION = "真人动作留一人验证.csv"


def read_snapshot():
    text = (STUDY / "动作研究台.html").read_text(encoding="utf-8")
    data = text.split('<script id="study-data" type="application/json">', 1)[1].split("</script>", 1)[0]
    return json.loads(data)


def tables(data):
    """Use the same observation rows as the browser, including genuine zeros."""
    films = [
        [
            "抖音作品编号",
            "时刻 s",
            "RGB 加权亮度",
            "亮区 %",
            "暗区 %",
            "R−B>30 占比 %",
            "B−R>30 占比 %",
            "通道极差均值",
            "相邻 RGB 绝对差均值",
        ]
    ]
    for film in data["films"]:
        for stamp, *values in film["series"]:
            films.append(["DY" + film["id"], stamp, *values])

    motion = [
        [
            "平滑窗口",
            "取段速度比例",
            "部位",
            "线性误差 mm",
            "平滑误差 mm",
            "最小加加速度误差 mm",
            "留出误差 mm",
            "改善人数",
            "退化人数",
            "总人数",
            "最小差 mm",
            "P25 mm",
            "中位差 mm",
            "P75 mm",
            "最大差 mm",
        ]
    ]
    for experiment in data["sets"]:
        for part, stats in experiment["errors"].items():
            errors = stats["mean_abs_mm"]
            motion.append(
                [
                    experiment["window"],
                    experiment["threshold"],
                    part,
                    *[errors[k] for k in ("linear", "smooth", "minimum_jerk", "held_out")],
                    stats["better_than_smooth_people"],
                    stats["worse_than_smooth_people"],
                    12,
                    *stats["delta_summary_mm"],
                ]
            )

    returns = [
        [
            "VideoPhy-2 记录号(首条为1)",
            "来源模型简称",
            "同题组(0至2)",
            "帧数",
            "有检出 0.30",
            "有检出 0.45",
            "有检出 0.65",
            "至少两框 0.45",
            "同侧肩腕候选 0.45",
            "语义人评",
            "物理人评",
            "源片 SHA-256",
        ],
        *data["takeTable"],
    ]
    return {FILMS: films, MOTION: motion, RETURNS: returns}


def as_csv(rows):
    stream = StringIO(newline="")
    csv.writer(stream, lineterminator="\n").writerows(rows)
    return stream.getvalue().encode("utf-8-sig")


def windows(data):
    """Return medians for 2–5 s end windows. Round only to the input half-step."""
    by_id = {r[2]: r[0] for r in data["records"]}
    for film in data["films"]:
        for seconds in (2, 3, 4, 5):
            limit = film["duration"] - seconds
            middle = [r[-1] for r in film["series"][1:] if seconds <= r[0] <= limit]
            tail = [r[-1] for r in film["series"][1:] if r[0] > limit]
            a, b = round(median(middle), 3), round(median(tail), 3)
            yield [by_id[film["id"]], film["id"], seconds, len(middle), a, len(tail), b, round(b - a, 3)]


def sheet_data(data, exports):
    """The workbook, with captions and column hints kept next to their inputs."""
    yield (
        "读数说明",
        "数据索引",
        "观察日为 2026-12-28。仅用于导演设计和工程测量，作品号供站内复核。",
        ["分组", "观察单位", "可以复算什么", "限制与反例"],
        [
            [
                "同类作品",
                "9 位作者，7 条短片，6 条教程",
                "看同一件道具的用途、动作后果和结尾",
                "定向抽样，公开互动量为近似值，无法推算留存。",
            ],
            [
                "镜头变化",
                "7 段共 284.04 秒，569 点，562 个相邻差",
                "改变窗口长度，比较片尾和中段",
                "受剪接、光效、暗场和摇移影响，可能漏掉极短动作。",
            ],
            [
                "真人时序",
                "12 人 × 3 种站姿 × 5 次",
                "留一人验证中，偏差减小为正",
                "只量起终点连线方向位移，不测主观喜好。",
            ],
            [
                "回片",
                "3 组同题 × 5 个系统，972 帧",
                "只换检测阈值时，多少帧有人体框",
                "人评来自公开表。姿态检测不能判断是否命中。",
            ],
            [
                "来源与复验",
                "固定版本、表号和单位",
                "见资料索引和实操手册",
                "同一来源重复取样不等于新增独立创作者。",
            ],
        ],
        [20, 36, 45, 54],
        (),
    )
    yield (
        "作品索引",
        "创作者与方法",
        "只抽看画面，未听审。除两条有集名的记录外，题名为内容摘要。互动量来自不同页的当时快照。",
        [
            "作者",
            "索引",
            "作品编号",
            "日期",
            "时长 s",
            "类型",
            "互动快照",
            "抽样口径",
            "制作观察",
            "可试方法",
            "不能推断",
        ],
        [r[:-1] for r in data["records"]],
        [20, 32, 26, 20, 14, 12, 23, 30, 54, 51, 46],
        (),
    )
    moments = [
        [*r[:3], *point.split(" ", 1)]
        for r in data["records"]
        for point in r[-1].split("|")
        if point.strip()
    ]
    yield (
        "观察时刻",
        "观察位置",
        "按播放器秒数定位。一行可能概括一段，不能当作精确切点或首次接触帧。",
        ["作者", "索引", "作品编号", "时间范围 s", "画面或教程观察"],
        moments,
        [20, 37, 27, 22, 64],
        (),
    )
    yield (
        "片尾窗口",
        "收尾变化",
        "中段去掉相同长度的头尾。按相邻样本中的后一个时刻归段。末号 414582 含片尾黑场。",
        ["作者", "作品编号", "窗口 s", "中段项数", "中段中位数", "尾段项数", "尾段中位数", "尾减中"],
        list(windows(data)),
        [23, 27, 14, 16, 20, 16, 20, 18],
        (5, 7),
    )
    frames, motion, clips = (exports[k] for k in (FILMS, MOTION, RETURNS))
    names = {r[2]: r[0] for r in data["records"]}
    yield (
        "变化采样",
        "画面变化",
        "采样从 0.2 秒起，间隔 0.5 秒，左右各去 5%，上下各去 9%。亮区至少 220，暗区低于 35。各段首行无相邻差。",
        ["作者", "作品编号", *frames[0][1:]],
        [[names[key[2:]], key[2:], *values] for key, *values in frames[1:]],
        [21, 28, 15, 21, 15, 15, 20, 20, 21, 28],
        (10,),
    )
    yield (
        "留一人验证",
        "跨个体沿程误差",
        "主分析为 15 点、门限 0.1。差值为平滑误差减留出误差。统计 12 人的分布，负值表示退化。",
        motion[0],
        motion[1:],
        [16, 19, 18, 18, 18, 25, 19, 15, 15, 14, 18, 16, 18, 16, 18],
        (),
    )
    curves = data["curves"]
    yield (
        "动作曲线",
        "归一化位移",
        "12 人合并曲线。各自起终点为 0 和 1。上臂为段原点投影。留出检验另见上一表。",
        ["相位", "伸出的手", "收回的手", "伸出侧上臂", "收回侧上臂"],
        [[i / 16, *[curves[k][i] for k in ("reach", "withdraw", "drive", "turn")]] for i in range(17)],
        [21, 22, 22, 24, 24],
        (2, 3, 4, 5),
    )
    yield (
        "回片检出",
        "检测阈值与可观察性",
        "含未分配候选。记录 2280 的 F55 有三框，不分配角色。同题组依次为接续出手、连击、逐次冲击。关节分数至少 0.30。",
        clips[0],
        clips[1:],
        [31, 20, 20, 12, 18, 18, 18, 22, 25, 15, 15, 80],
        (),
    )
    yield (
        "来源与复验",
        "资料和版本",
        "仅含编辑整理后的记录、统计和模型输出特征，未打包原始记录、模型或视频。",
        ["内容", "出处", "版本与计量"],
        [
            [
                "动作",
                "github.com/johandres17/segmenta-karate-data",
                "e664c7ef078d22f6452f6f76158d64052b83ef06。Robalino、Goethel 和 Vilas-Boas，CC BY 4.0。归一化汇总，见 tools/gesture_study.py。",
            ],
            [
                "公开人评",
                "huggingface.co/datasets/videophysics/videophy2_test",
                "90b81ffa54f565d9e40e83b7a2c247ba1dccfa2b。CSV 记录从 1 起算。见 tools/motion_evidence.py。",
            ],
            [
                "双人互动",
                "arxiv.org/html/2612.13992v1",
                "ANIMACT 的 840 次预定互动中有 339 次缺失。不能推算某个打斗镜头的成功率。",
            ],
            [
                "检测",
                "github.com/open-mmlab/mmpose/tree/main/projects/rtmo",
                "RTMO-S Body7 640×640。rtmlib 0.0.16 跑三档，pose-read 复验中间档。无逐帧真值。",
            ],
            [
                "作者",
                "抖音公开播放页，2026-12-28",
                "作品编号见作品索引。互动量有取整和时间差，不作因果推断。",
            ],
        ],
        [22, 60, 73],
        (),
    )


def write_book(path, data, exports):
    """openpyxl is optional and loaded only for a new export or a cell audit."""
    from openpyxl import Workbook
    from openpyxl.formatting.rule import DataBarRule
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    book = Workbook()
    book.remove(book.active)
    book.properties.title = "动作研究数据"
    colors = ["153C3A", "AC4523", "176C70", "254961"]
    for i, (name, title, note, labels, rows, widths, bars) in enumerate(sheet_data(data, exports)):
        page = book.create_sheet(name)
        ink = colors[i % len(colors)]
        page.sheet_view.showGridLines = False
        page.sheet_properties.tabColor = ink
        page.print_title_rows = "1:4"
        page.sheet_properties.pageSetUpPr.fitToPage = True
        page.page_setup.fitToWidth, page.page_setup.fitToHeight = 1, 0
        page.page_setup.orientation = "landscape"
        for col, width in enumerate(widths, 1):
            page.column_dimensions[get_column_letter(col)].width = width
        for line, value, color, fill, height, size in [
            (1, f"{i:02}   /   {title}", "FFFFFF", ink, 36, 16),
            (2, note, "24433D", "E8F3EF", 60, 11),
        ]:
            page.merge_cells(start_row=line, end_row=line, start_column=1, end_column=min(8, len(labels)))
            cell = page.cell(line, 1, value)
            cell.font = Font(name="Microsoft YaHei", size=size, bold=line == 1, color=color)
            cell.fill = PatternFill("solid", fgColor=fill)
            cell.alignment = Alignment(wrap_text=True, vertical="center", indent=1)
            page.row_dimensions[line].height = height
        page.row_dimensions[3].height = 7
        for line, values in enumerate([labels, *rows], 4):
            lines = 1
            for col, (value, width) in enumerate(zip(values, widths, strict=True), 1):
                cell = page.cell(line, col, value)
                if isinstance(value, str):
                    cell.data_type = "s"
                    chars = sum(2 if ord(ch) > 127 else 1 for ch in value)
                    lines = max(lines, (chars + width - 5) // (width - 4))
                if isinstance(value, float):
                    cell.number_format = "0.00000" if name in ("动作曲线", "留一人验证") else "0.000"
                cell.font = Font(
                    name="Microsoft YaHei",
                    size=10,
                    color="FFFFFF" if line == 4 else "183538",
                    bold=line == 4 or col == 1,
                )
                cell.fill = PatternFill(
                    "solid", fgColor=ink if line == 4 else ("F2F7F5" if line % 2 == 0 else "FFFFFF")
                )
                cell.alignment = Alignment(wrap_text=True, vertical="center", indent=1)
            page.row_dimensions[line].height = 16 * lines + 12
        page.freeze_panes = "C5" if name in ("作品索引", "变化采样", "回片检出") else "B5"
        page.auto_filter.ref = f"A4:{get_column_letter(len(labels))}{len(rows) + 4}"
        for ix in bars:
            col = get_column_letter(ix)
            page.conditional_formatting.add(
                f"{col}5:{col}{len(rows) + 4}",
                DataBarRule(
                    start_type="num", start_value=0, end_type="max", color="97D6C3", showValue=True
                ),
            )
    book.save(path)


def check_cells(path, data, exports):
    from math import isclose

    from openpyxl import load_workbook

    book = load_workbook(path, read_only=True)
    try:
        sheets = list(sheet_data(data, exports))
        if book.sheetnames != [s[0] for s in sheets]:
            raise ValueError(f"unexpected sheets in {path.name}")
        for name, _, _, labels, rows, _, _ in sheets:
            actual = book[name].iter_rows(min_row=4, values_only=True)
            for line, (cells, wanted) in enumerate(zip(actual, [labels, *rows], strict=True), 4):
                for col, (v, w) in enumerate(zip(cells, wanted, strict=True), 1):
                    if isinstance(w, float) and isinstance(v, (float, int)) and isclose(v, w, abs_tol=1e-9):
                        continue
                    if v != w:
                        raise ValueError(f"{name} row {line} column {col} differs")
    finally:
        book.close()


def verify_ratings(data, path):
    """Recompute the dashboard columns independently of its own spreadsheet."""
    import hashlib
    if __package__:
        from . import motion_evidence as ratings
    else:
        import motion_evidence as ratings

    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != (
                "85a6690b9508b7e69c592f3cbcbc4113efd3a573eb5ec69d6ae030a8ffb8a4e7"):
            raise ValueError("expected the documented VideoPhy-2 CSV (90b81ff)")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream, strict=True))
    _, _, matched = ratings.match(rows, ratings.MODELS)
    for group, category in enumerate((None, ratings.PA, ratings.OI)):
        for col, model in enumerate(ratings.MODELS):
            scores = [r[model] for kind, _, r in matched if not category or category == kind]
            bins = [0]*5
            for score in scores:
                bins[2*(score.sa < 4) + (score.pc < 4)] += 1
                bins[4] += int(score.joint and score.flagged)
            if data["scores"][group][col] != bins:
                raise ValueError(f"dashboard score mismatch: {model}, {category}")
    for num, model, _, *_, sa, pc, digest in data["takeTable"]:
        row = rows[num-1]
        if (model, sa, pc) != (row["model_name"],int(row["sa"]),int(row["pc"])):
            raise ValueError(f"rating mismatch at record {num}")
    return ratings.joint_flags(matched,rows)


def verify_gestures(data, report):
    """Compare all public aggregates with a fresh gesture_study.py run."""
    from math import floor, ceil
    runs = [report["primary"], *report["sensitivity"]]
    for expected, run in zip(data["sets"], runs, strict=True):
        if set(run["errors"]) != set(expected["errors"]):
            raise ValueError("unexpected motion tracks")
        for key, row in run["errors"].items():
            values = sorted(row["per_person_delta_mm"])
            if len(values) != 12:
                raise ValueError("expected 12 participants")
            quantiles = []
            for q in (0, .25, .5, .75, 1):
                t = q * (len(values)-1)
                lo, hi = values[floor(t)], values[ceil(t)]
                quantiles.append(round(lo + (hi-lo)*(t-floor(t)), 5))
            published = expected["errors"][key]
            if (row["mean_abs_mm"] != published["mean_abs_mm"]
                    or sum(x>0 for x in values) != published["better_than_smooth_people"]
                    or sum(x<0 for x in values) != published["worse_than_smooth_people"]
                    or quantiles != [round(x,5) for x in published["delta_summary_mm"]]):
                raise ValueError(f"motion summary mismatch: {key}, {run['window']}, {run['threshold']}")
        if any(run[k] != v for k,v in expected.items() if k != "errors"):
            raise ValueError("gesture timing or drawing budget changed")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, help="build all four tables in a new directory")
    ap.add_argument("--check-book", action="store_true", help="also compare worksheet cells (openpyxl)")
    ap.add_argument("--ratings", type=Path, help="verify the pinned VideoPhy-2 ratings against the HTML")
    ap.add_argument("--gesture-report", type=Path, help="verify the JSON output of gesture_study.py")
    args = ap.parse_args()
    data = read_snapshot()
    exports = tables(data)
    if args.ratings:
        print("Verified VideoPhy-2 ratings:", verify_ratings(data, args.ratings))
    if args.gesture_report:
        verify_gestures(data, json.loads(args.gesture_report.read_bytes()))
        print("Verified gesture study across all settings")
    if args.out is not None:
        dest = args.out.resolve()
        if args.out.is_symlink() or dest.exists():
            ap.error("choose a new directory")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=dest.parent) as tmp:
            stage = Path(tmp) / "study"
            stage.mkdir()
            for name, rows in exports.items():
                (stage / name).write_bytes(as_csv(rows))
            write_book(stage / BOOK, data, exports)
            check_cells(stage / BOOK, data, exports)
            stage.rename(dest)
    else:
        for name, rows in exports.items():
            with (STUDY / name).open(encoding="utf-8-sig", newline="") as file:
                expected = csv.reader(StringIO(as_csv(rows).decode("utf-8-sig")))
                if list(csv.reader(file)) != list(expected):
                    ap.error(f"{name} does not match the snapshot")
        if args.check_book:
            check_cells(STUDY / BOOK, data, exports)
    for name, rows in exports.items():
        print(f"{name}: {len(rows) - 1} rows")


if __name__ == "__main__":
    main()
