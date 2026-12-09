"""Render terminal screenshots from real repo-memory output.

Writes docs/screenshot-*.png at 1800x1200 (3:2) with headless Chrome.
"""

import html
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs"
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
W, H = 1800, 1200

SHOTS = [
    ("context", "python -m repo_memory context app/pricing.py"),
    ("impact", "python -m repo_memory impact app/cart.py"),
    ("risks", "python -m repo_memory risks"),
    ("search", 'python -m repo_memory search "cart total"'),
    ("stats", "python -m repo_memory stats"),
]

PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><style>
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; width: {w}px; height: {h}px; background: #0b1020; }}
  body {{ display: flex; align-items: center; justify-content: center;
          font-family: "Cascadia Mono", Consolas, monospace; }}
  .win {{ width: {ww}px; height: {wh}px; background: #0f1629; border-radius: 14px;
          border: 1px solid #26304a; box-shadow: 0 24px 60px rgba(0,0,0,.55);
          overflow: hidden; display: flex; flex-direction: column; }}
  .bar {{ height: 46px; background: #0a0f1e; border-bottom: 1px solid #26304a;
          display: flex; align-items: center; gap: 8px; padding: 0 16px;
          font-size: 15px; color: #8b98b8; }}
  .dot {{ width: 12px; height: 12px; border-radius: 50%; }}
  .r {{ background: #ff5f57; }} .y {{ background: #febc2e; }} .g {{ background: #28c840; }}
  .title {{ margin-left: 12px; }}
  pre {{ margin: 0; padding: 22px 24px; font-size: {fs}px; line-height: 1.42;
         color: #d6deeb; white-space: pre; }}
  .p {{ color: #7ee787; }} .c {{ color: #ffffff; font-weight: 700; }}
</style></head><body>
<div class="win">
  <div class="bar"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>
    <span class="title">{title}</span></div>
  <pre><span class="p">PS C:\\Users\\hp\\Desktop\\hachathon neon&gt;</span> <span class="c">{cmd}</span>
{body}</pre>
</div></body></html>
"""


def run(cmd: str) -> str:
    result = subprocess.run(shlex.split(cmd), cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"command failed: {cmd}\n{result.stderr}")
    return result.stdout.replace("\r\n", "\n").rstrip("\n")


def main() -> int:
    OUT.mkdir(exist_ok=True)
    for name, cmd in SHOTS:
        body = html.escape(run(cmd))
        lines = body.count("\n") + 1
        widest = max(len(line) for line in body.split("\n"))
        fs = int(min(22, (H - 220) / (1.42 * lines), (W - 200) / (0.60 * max(widest, 1))))
        fs = max(fs, 9)
        page = PAGE.format(w=W, h=H, ww=W - 120, wh=H - 120, fs=fs,
                           title=f"repo-memory - {name}", cmd=html.escape(cmd), body=body)
        tmp = Path(tempfile.mkdtemp())
        (tmp / "page.html").write_text(page, encoding="utf-8")
        png = OUT / f"screenshot-{name}.png"
        subprocess.run([
            str(CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--force-device-scale-factor=1", f"--window-size={W},{H}",
            f"--screenshot={png}", (tmp / "page.html").as_uri(),
        ], check=True, capture_output=True)
        print(f"{png.name}  font {fs}px  {lines} lines")
    return 0


if __name__ == "__main__":
    sys.exit(main())
