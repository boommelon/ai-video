#!/usr/bin/env python3
"""Render high-contrast Bilibili (16:9) and Xiaohongshu (3:4) covers using headless Chromium."""
import base64
import subprocess
from pathlib import Path

PROJ = Path("/home/runner/assistant-home/work/ai-video/013-dual-machine-agent")
ASSETS = PROJ / "public" / "assets"
OUT = PROJ / "out"
CHROME = Path.home() / ".cache/ms-playwright/chromium-1248/chrome-linux64/chrome"


def b64_img(p: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode("ascii")


def render_html(html: str, width: int, height: int, out_jpg: Path):
    tmp_html = OUT / f"_tmp_{out_jpg.stem}.html"
    tmp_png = OUT / f"_tmp_{out_jpg.stem}.png"
    tmp_html.write_text(html, encoding="utf-8")
    subprocess.run(
        [
            str(CHROME),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            f"--window-size={width},{height}",
            "--force-device-scale-factor=1",
            "--hide-scrollbars",
            f"--screenshot={tmp_png}",
            f"file://{tmp_html}",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    from PIL import Image
    im = Image.open(tmp_png).convert("RGB")
    im.save(out_jpg, quality=94, subsampling=0)
    tmp_html.unlink(missing_ok=True)
    tmp_png.unlink(missing_ok=True)
    print(f"Saved {out_jpg} ({im.size}, {out_jpg.stat().st_size // 1024} KB)")


def main():
    mob_uri = b64_img(ASSETS / "proof_mobile_chat.png")
    pc_uri = b64_img(ASSETS / "proof_pc_terminal.png")

    bili_html = f"""<!doctype html>
<html><head><meta charset="utf-8"><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: 1920px; height: 1080px; overflow: hidden;
  font-family: "Noto Sans CJK SC", "Noto Sans SC", "PingFang SC", sans-serif;
  background: radial-gradient(circle at 18% 18%, rgba(16,185,129,0.20), transparent 45%),
              radial-gradient(circle at 86% 82%, rgba(37,99,235,0.22), transparent 48%),
              linear-gradient(135deg, #F8FAFC 0%, #EFF6FF 55%, #ECFDF5 100%);
  position: relative;
  color: #0F172A;
}}
.grid {{
  position: absolute; inset: 0;
  background-image:
    linear-gradient(rgba(15,23,42,0.055) 1px, transparent 1px),
    linear-gradient(90deg, rgba(15,23,42,0.055) 1px, transparent 1px);
  background-size: 56px 56px;
}}
.wrap {{
  position: relative; z-index: 2;
  display: flex; width: 100%; height: 100%;
  padding: 68px 76px; gap: 48px; align-items: center;
}}
.left {{
  width: 950px; display: flex; flex-direction: column; gap: 28px;
}}
.eyebrow {{
  display: inline-flex; align-items: center; gap: 14px; align-self: flex-start;
  background: #0F172A; color: #FFFFFF;
  padding: 14px 28px; border-radius: 999px;
  font-size: 30px; font-weight: 900; letter-spacing: 1px;
  box-shadow: 0 14px 30px rgba(15,23,42,0.18);
}}
.dot {{ width: 16px; height: 16px; border-radius: 50%; background: #10B981; box-shadow: 0 0 14px #10B981; }}
.h1 {{
  font-size: 112px; font-weight: 900; line-height: 1.12; letter-spacing: -2px;
  color: #0F172A;
}}
.plus {{ color: #2563EB; }}
.highlight-bar {{
  display: inline-flex; align-items: center; gap: 18px; align-self: flex-start;
  background: linear-gradient(90deg, #059669 0%, #2563EB 100%);
  color: #FFFFFF; padding: 18px 38px; border-radius: 26px;
  font-size: 92px; font-weight: 900; line-height: 1.08;
  box-shadow: 0 22px 48px rgba(5,150,105,0.32);
}}
.highlight-bar .gold {{ color: #FEF08A; }}
.pills {{
  display: flex; flex-wrap: wrap; gap: 16px; margin-top: 8px;
}}
.pill {{
  background: rgba(255,255,255,0.94); border: 3px solid #CBD5E1;
  color: #0F172A; padding: 14px 26px; border-radius: 18px;
  font-size: 32px; font-weight: 800;
  box-shadow: 0 10px 24px rgba(15,23,42,0.07);
}}
.pill.green {{ border-color: #10B981; color: #047857; background: #ECFDF5; }}
.right {{
  flex: 1; height: 100%; position: relative;
}}
.pc-card {{
  position: absolute; right: 0; top: 52px; width: 700px;
  background: #FFFFFF; border-radius: 28px; padding: 16px;
  border: 3px solid rgba(37,99,235,0.28);
  box-shadow: 0 36px 80px rgba(15,23,42,0.22);
  transform: perspective(1200px) rotateY(-8deg) rotateX(2deg);
}}
.pc-card img {{ width: 100%; border-radius: 16px; display: block; }}
.mob-card {{
  position: absolute; left: -24px; bottom: 44px; width: 315px;
  background: #0F172A; border-radius: 34px; padding: 12px;
  border: 3px solid #38BDF8;
  box-shadow: 0 32px 68px rgba(15,23,42,0.34);
  transform: perspective(1200px) rotateY(8deg) rotate(-2deg);
}}
.mob-card img {{ width: 100%; border-radius: 22px; display: block; }}
.badge-save {{
  position: absolute; right: 24px; bottom: 48px;
  background: #0F172A; color: #FEF08A;
  padding: 20px 32px; border-radius: 24px;
  border: 3px solid #10B981;
  font-size: 40px; font-weight: 900;
  box-shadow: 0 22px 48px rgba(15,23,42,0.32);
}}
.badge-save span {{ color: #34D399; font-size: 52px; }}
</style></head><body>
<div class="grid"></div>
<div class="wrap">
  <div class="left">
    <div class="eyebrow"><span class="dot"></span>双机 AI 实战架构 · 真机实测跑通</div>
    <div class="h1">几十块云机<br><span class="plus">+</span> 家里电脑</div>
    <div class="highlight-bar">= <span class="gold">24h</span> AI 员工</div>
    <div class="pills">
      <div class="pill">手机发句话远程派活</div>
      <div class="pill green">省下 90% 算力费</div>
      <div class="pill">不关机 · 调 3060 干活</div>
    </div>
  </div>
  <div class="right">
    <div class="pc-card"><img src="{pc_uri}"></div>
    <div class="mob-card"><img src="{mob_uri}"></div>
    <div class="badge-save">算力成本 <span>-90%</span></div>
  </div>
</div>
</body></html>"""

    xhs_html = f"""<!doctype html>
<html><head><meta charset="utf-8"><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: 1200px; height: 1600px; overflow: hidden;
  font-family: "Noto Sans CJK SC", "Noto Sans SC", "PingFang SC", sans-serif;
  background: radial-gradient(circle at 20% 10%, rgba(16,185,129,0.22), transparent 44%),
              radial-gradient(circle at 84% 90%, rgba(37,99,235,0.22), transparent 48%),
              linear-gradient(160deg, #F8FAFC 0%, #EFF6FF 52%, #ECFDF5 100%);
  position: relative;
  color: #0F172A;
}}
.grid {{
  position: absolute; inset: 0;
  background-image:
    linear-gradient(rgba(15,23,42,0.055) 1px, transparent 1px),
    linear-gradient(90deg, rgba(15,23,42,0.055) 1px, transparent 1px);
  background-size: 52px 52px;
}}
.wrap {{
  position: relative; z-index: 2;
  display: flex; flex-direction: column;
  width: 100%; height: 100%;
  padding: 66px 64px 58px; justify-content: space-between;
}}
.top {{ display: flex; flex-direction: column; gap: 26px; align-items: flex-start; }}
.tag {{
  display: inline-flex; align-items: center; gap: 14px;
  background: #0F172A; color: #FFFFFF;
  padding: 16px 32px; border-radius: 999px;
  font-size: 36px; font-weight: 900;
  box-shadow: 0 14px 32px rgba(15,23,42,0.20);
}}
.dot {{ width: 18px; height: 18px; border-radius: 50%; background: #10B981; box-shadow: 0 0 14px #10B981; }}
.title {{
  font-size: 118px; font-weight: 900; line-height: 1.12; letter-spacing: -2px;
  color: #0F172A;
}}
.plus {{ color: #2563EB; }}
.hero-bar {{
  display: inline-flex; align-items: center; gap: 18px;
  background: linear-gradient(90deg, #059669 0%, #2563EB 100%);
  color: #FFFFFF; padding: 22px 44px; border-radius: 28px;
  font-size: 102px; font-weight: 900; line-height: 1.06;
  box-shadow: 0 22px 48px rgba(5,150,105,0.34);
}}
.hero-bar .gold {{ color: #FEF08A; }}
.subrow {{
  display: flex; gap: 16px; flex-wrap: wrap;
}}
.subpill {{
  background: #FFFFFF; border: 3px solid #CBD5E1;
  padding: 14px 26px; border-radius: 18px;
  font-size: 34px; font-weight: 800; color: #0F172A;
}}
.subpill.green {{ background: #ECFDF5; border-color: #10B981; color: #047857; }}
.stage {{
  position: relative; height: 730px; width: 100%; margin-top: 10px;
}}
.pc {{
  position: absolute; right: 0; top: 20px; width: 810px;
  background: #FFFFFF; border-radius: 30px; padding: 16px;
  border: 3px solid rgba(37,99,235,0.28);
  box-shadow: 0 34px 72px rgba(15,23,42,0.20);
}}
.pc img {{ width: 100%; border-radius: 18px; display: block; }}
.mob {{
  position: absolute; left: 0; bottom: 18px; width: 350px;
  background: #0F172A; border-radius: 36px; padding: 12px;
  border: 4px solid #38BDF8;
  box-shadow: 0 30px 64px rgba(15,23,42,0.34);
}}
.mob img {{ width: 100%; border-radius: 24px; display: block; }}
.float-cost {{
  position: absolute; right: 20px; bottom: 28px;
  background: #0F172A; color: #FEF08A;
  padding: 20px 34px; border-radius: 24px;
  border: 3px solid #10B981;
  font-size: 44px; font-weight: 900;
  box-shadow: 0 22px 48px rgba(15,23,42,0.30);
}}
.float-cost span {{ color: #34D399; font-size: 56px; }}
.footer {{
  background: rgba(15,23,42,0.95); color: #FFFFFF;
  padding: 24px 36px; border-radius: 22px;
  display: flex; justify-content: space-between; align-items: center;
  font-size: 34px; font-weight: 800;
}}
.footer .accent {{ color: #34D399; }}
</style></head><body>
<div class="grid"></div>
<div class="wrap">
  <div class="top">
    <div class="tag"><span class="dot"></span>实测跑通 · 手机远程唤醒家里电脑</div>
    <div class="title">几十块云机<br><span class="plus">+</span> 家里电脑</div>
    <div class="hero-bar">= <span class="gold">24h</span> AI 员工</div>
    <div class="subrow">
      <div class="subpill">不关机待命</div>
      <div class="subpill green">省下 90% 算力费</div>
      <div class="subpill">调本地 3060 干活</div>
    </div>
  </div>
  <div class="stage">
    <div class="pc"><img src="{pc_uri}"></div>
    <div class="mob"><img src="{mob_uri}"></div>
    <div class="float-cost">算力费 <span>-90%</span></div>
  </div>
  <div class="footer">
    <span>手机发句话 → 云机接单 → 穿透回家干活</span>
    <span class="accent">架构拆解 →</span>
  </div>
</div>
</body></html>"""

    render_html(bili_html, 1920, 1080, OUT / "cover_013_bili_16x9.jpg")
    render_html(xhs_html, 1200, 1600, OUT / "cover_013_xhs_3x4.jpg")


if __name__ == "__main__":
    main()
