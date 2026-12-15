#!/usr/bin/env python3
"""Build the GitHub Pages site from README.md.

The site is generated on every push to main by .github/workflows/pages.yml.
"""

from __future__ import annotations

import html
import shutil
from pathlib import Path

import markdown
from markdown.extensions.toc import slugify_unicode

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "_site"
REPO_URL = "https://github.com/jxiot/jd-screen-mcp"
BRAND_ICON = ROOT / "assets/icon.png"
BRAND_ICON_2X = ROOT / "assets/icon@2x.png"

TITLE = "jd-screen-mcp · 京东中控屏 MCP 服务接入指南"
SUBTITLE = "京东中控屏在局域网内提供 MCP 服务，Agent 连上后即可查询房间、设备状态并控制全屋设备。"
DESCRIPTION = "京东中控屏（智能家居网关）MCP 服务接入指南：服务发现、传输约定、JSON-RPC 方法、工具与错误处理。"

NAV = [
    ("服务发现", "#服务发现"),
    ("传输约定", "#传输约定"),
    ("工具", "#工具"),
    ("错误处理", "#错误处理"),
    ("完整示例", "#完整示例"),
]

CSS = """
:root {
  color-scheme: light dark;
  --bg: #f6f7f9;
  --card: #ffffff;
  --text: #1a1d21;
  --muted: #5b6470;
  --border: #e3e6ea;
  --accent: #d81e06;
  --accent-soft: #fdeceb;
  --code-bg: #f3f4f6;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #0f1216;
    --card: #161b22;
    --text: #e6e9ee;
    --muted: #9aa4b2;
    --border: #2a313a;
    --accent: #ff6b5e;
    --accent-soft: #2a1715;
    --code-bg: #1b2129;
  }
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC",
    "Hiragino Sans GB", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif;
  line-height: 1.7;
}
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.topbar {
  position: sticky;
  top: 0;
  z-index: 10;
  background: color-mix(in srgb, var(--bg) 88%, transparent);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--border);
}
.topbar-inner {
  max-width: 960px;
  margin: 0 auto;
  padding: 12px 24px;
  display: flex;
  align-items: center;
  gap: 16px;
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  font-weight: 700;
  font-size: 17px;
  color: var(--text);
}
.brand:hover { text-decoration: none; }
.brand img { width: 28px; height: 28px; border-radius: 8px; }
.topbar nav { margin-left: auto; display: flex; gap: 18px; font-size: 14px; }
.topbar nav a { color: var(--muted); }
.topbar nav a:hover { color: var(--accent); text-decoration: none; }
.wrap { max-width: 960px; margin: 0 auto; padding: 0 24px; }
.hero {
  display: flex;
  align-items: center;
  gap: 22px;
  padding: 48px 0 8px;
}
.hero-icon {
  flex: none;
  width: 88px;
  height: 88px;
  border-radius: 22px;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -2px rgba(0, 0, 0, 0.06);
}
.hero h1 {
  margin: 0 0 10px;
  font-size: clamp(28px, 4.2vw, 40px);
  line-height: 1.2;
  letter-spacing: -0.02em;
}
.hero p { margin: 0 0 20px; color: var(--muted); font-size: 16px; max-width: 720px; }
.actions { display: flex; flex-wrap: wrap; gap: 10px; }
.btn {
  display: inline-block;
  padding: 9px 18px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--card);
  color: var(--text);
  font-size: 14px;
  font-weight: 600;
}
.btn:hover { text-decoration: none; border-color: var(--accent); color: var(--accent); }
.btn.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
.btn.primary:hover { color: #fff; opacity: 0.9; }
.doc {
  margin: 28px 0 48px;
  padding: clamp(20px, 4vw, 44px);
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 16px;
}
.doc h2 {
  margin: 40px 0 12px;
  padding-top: 8px;
  font-size: 24px;
  border-top: 1px solid var(--border);
  scroll-margin-top: 72px;
}
.doc h2:first-child { margin-top: 0; border-top: 0; }
.doc h3 { margin: 28px 0 8px; font-size: 18px; scroll-margin-top: 72px; }
.doc p { margin: 10px 0; }
.doc ul, .doc ol { padding-left: 24px; }
.doc li { margin: 4px 0; }
.doc blockquote {
  margin: 16px 0;
  padding: 10px 16px;
  border-left: 3px solid var(--accent);
  background: var(--accent-soft);
  border-radius: 0 8px 8px 0;
  color: var(--muted);
}
.doc blockquote p { margin: 4px 0; }
.doc table { width: 100%; border-collapse: collapse; margin: 16px 0; font-size: 14px; }
.doc th, .doc td { border: 1px solid var(--border); padding: 8px 12px; text-align: left; }
.doc th { background: var(--code-bg); }
.doc code {
  background: var(--code-bg);
  padding: 2px 6px;
  border-radius: 6px;
  font-size: 0.9em;
}
.doc pre {
  background: var(--code-bg);
  padding: 16px;
  border-radius: 10px;
  overflow-x: auto;
  border: 1px solid var(--border);
}
.doc pre code { background: none; padding: 0; }
footer {
  max-width: 960px;
  margin: 0 auto;
  padding: 0 24px 48px;
  color: var(--muted);
  font-size: 13px;
}
footer a { color: var(--muted); text-decoration: underline; }
@media (max-width: 640px) {
  .hero { flex-direction: column; align-items: flex-start; padding-top: 32px; }
  .topbar nav { gap: 12px; }
  .topbar nav a:not(:last-child):not(:first-child) { display: none; }
}
"""

TEMPLATE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{description}">
<link rel="icon" href="icon.png">
<link rel="apple-touch-icon" href="icon@2x.png">
<style>{css}</style>
</head>
<body>
<header class="topbar">
  <div class="topbar-inner">
    <a class="brand" href="./"><img src="icon.png" alt="京东小家">jd-screen-mcp</a>
    <nav>{nav}<a href="{repo}">GitHub</a></nav>
  </div>
</header>
<main class="wrap">
  <section class="hero">
    <img class="hero-icon" src="icon.png" alt="京东小家图标">
    <div>
      <h1>{heading}</h1>
      <p>{subtitle}</p>
      <div class="actions">{actions}</div>
    </div>
  </section>
  <article class="doc">
{body}
  </article>
</main>
<footer>
  <a href="{repo}">GitHub</a> ·
  <a href="{repo}/issues">Issues</a> ·
  <a href="{repo}/blob/main/LICENSE">MIT License</a>
</footer>
</body>
</html>
"""


def readme_body(path: Path) -> str:
    """Drop the first H1 from the README (it is rendered in the hero)."""
    lines = path.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        if line.startswith("# "):
            return "\n".join(lines[index + 1 :]).strip()
    return "\n".join(lines).strip()


def render() -> str:
    body = markdown.markdown(
        readme_body(ROOT / "README.md"),
        extensions=["tables", "fenced_code", "toc", "sane_lists"],
        extension_configs={"toc": {"slugify": slugify_unicode}},
    )
    nav = "".join(f'<a href="{href}">{html.escape(label)}</a>' for label, href in NAV)
    actions = "".join(
        f'<a class="btn{" " + cls if cls else ""}" href="{href}">{html.escape(label)}</a>'
        for label, href, cls in [
            ("快速开始", "#完整示例", "primary"),
            ("工具", "#工具", ""),
            ("GitHub", REPO_URL, ""),
        ]
    )
    return TEMPLATE.format(
        title=html.escape(TITLE),
        description=html.escape(DESCRIPTION),
        heading=html.escape(TITLE),
        subtitle=html.escape(SUBTITLE),
        repo=REPO_URL,
        nav=nav,
        actions=actions,
        body=body,
        css=CSS,
    )


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    if BRAND_ICON.is_file():
        shutil.copyfile(BRAND_ICON, OUT / "icon.png")
    if BRAND_ICON_2X.is_file():
        shutil.copyfile(BRAND_ICON_2X, OUT / "icon@2x.png")
    (OUT / "index.html").write_text(render(), encoding="utf-8")
    print("built _site/index.html")


if __name__ == "__main__":
    main()
