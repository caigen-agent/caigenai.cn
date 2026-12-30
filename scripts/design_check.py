#!/usr/bin/env python3
"""菜根AI 空间 · 视觉审查脚本

用法：
  python3 站点源码/scripts/design_check.py                 # 全部页面，五档宽度，出截图
  python3 站点源码/scripts/design_check.py --no-shots      # 只审查不出图
  python3 站点源码/scripts/design_check.py --pages index.html guides/cases.html

检查项：
  1. 横向溢出（整页 / 单个元素越界）
  2. 文字被裁切（overflow:hidden 且内容更宽）
  3. 移动端触控目标过小（< 44px）
  4. 图片加载失败
  5. 移动端字号过小（< 11px）
  6. 颜色对比度（Token 层静态校验，WCAG AA）
  7. 硬编码颜色 / 非 Token 字号（设计规范一致性）
截图输出：文档/视觉审查/<日期>/<页面>-<宽度>.png（仅本地，不进部署仓库）
退出码：有错误为 1，仅警告为 0。
"""

from __future__ import annotations

import argparse
import datetime as dt
import functools
import http.server
import json
import re
import socket
import socketserver
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # 站点源码/
REPO = ROOT.parent
SHOT_DIR = REPO / "文档" / "视觉审查" / dt.date.today().isoformat()
WIDTHS = [1440, 1024, 768, 390, 320]
SHOT_WIDTHS = [1440, 768, 390, 320]
HEIGHTS = {1440: 900, 1024: 1000, 768: 1024, 390: 844, 320: 720}

# 这些元素天然允许内部裁切（多行截断），不计入“文字被裁切”
AUDIT_JS = r"""
() => {
  const vw = window.innerWidth;
  const out = {tokens: getComputedStyle(document.documentElement).getPropertyValue('--accent').trim() !== '', scrollWidth: document.documentElement.scrollWidth, overflow: [], clipped: [], small: [], broken: [], tiny: []};
  const desc = (el) => {
    let s = el.tagName.toLowerCase();
    if (el.id) s += '#' + el.id;
    if (el.classList && el.classList.length) s += '.' + [...el.classList].slice(0, 2).join('.');
    return s;
  };
  const visible = (el) => {
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    return cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 0 && r.height > 0;
  };
  const inScroller = (el) => {
    for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
      const ox = getComputedStyle(p).overflowX;
      if (ox === 'auto' || ox === 'scroll' || ox === 'overlay') return true;
    }
    return false;
  };
  for (const el of document.body.querySelectorAll('*')) {
    if (!visible(el)) continue;
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    if (cs.position === 'fixed' || inScroller(el)) continue;
    if (r.right > vw + 1 || r.left < -1) {
      if (out.overflow.length < 12) out.overflow.push({el: desc(el), left: Math.round(r.left), right: Math.round(r.right)});
    }
    if (cs.overflowX !== 'visible' && cs.overflowX !== 'auto' && cs.overflowX !== 'scroll' && el.scrollWidth > el.clientWidth + 2 && el.textContent.trim()) {
      const clamped = cs.webkitLineClamp && cs.webkitLineClamp !== 'none' && cs.webkitLineClamp !== '0';
      if (!clamped && out.clipped.length < 12) out.clipped.push({el: desc(el), scrollWidth: el.scrollWidth, clientWidth: el.clientWidth});
    }
  }
  if (vw <= 839) {
    for (const el of document.querySelectorAll('a, button, summary, input, select, textarea')) {
      if (!visible(el)) continue;
      if (el.matches('input[type=checkbox], input[type=radio]')) continue;
      if (el.tagName === 'A' && !/btn|cta|nav|chip/.test(el.className)) continue;
      const r = el.getBoundingClientRect();
      if (r.width < 44 || r.height < 44) {
        if (out.small.length < 15) out.small.push({el: desc(el), w: Math.round(r.width), h: Math.round(r.height)});
      }
    }
  }
  for (const img of document.images) {
    if (img.complete && img.naturalWidth === 0 && img.getAttribute('src')) out.broken.push(img.getAttribute('src'));
  }
  if (vw <= 600) {
    for (const el of document.body.querySelectorAll('p, li, td, span, div')) {
      if (!visible(el) || !el.childNodes.length) continue;
      const hasText = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
      if (!hasText) continue;
      const fs = parseFloat(getComputedStyle(el).fontSize);
      if (fs < 11) out.tiny.push({el: desc(el), fs});
    }
  }
  return out;
}
"""


def serve(directory: Path):
    handler = functools.partial(QuietHandler, directory=str(directory))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", port), handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, port


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def contrast(hex1: str, hex2: str) -> float:
    def lum(h):
        h = h.lstrip("#")
        rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        r, g, b = (f(c) for c in rgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    a, b = lum(hex1), lum(hex2)
    hi, lo = max(a, b), min(a, b)
    return round((hi + 0.05) / (lo + 0.05), 2)


CONTRAST_PAIRS = [
    ("--ink", "--bg", 7.0),
    ("--ink-2", "--bg", 4.5),
    ("--ink-3", "--bg", 4.5),
    ("--accent-text", "--bg", 4.5),
    ("--accent-text", "--surface", 4.5),
    ("--on-accent", "--accent", 4.5),
    ("--on-accent", "--accent-hover", 4.5),
    ("--orange", "--bg", 3.0),  # 大标题
]


def token_lint():
    errs, warns = [], []
    css = (ROOT / "assets/css/design-tokens.css").read_text(encoding="utf-8")
    palette = {}
    for selector in (":root", 'html[data-theme="dark"]'):
        block = re.search(re.escape(selector) + r"\s*\{([^}]+)\}", css)
        if not block:
            errs.append(f"缺少色板 {selector}")
            continue
        palette.update(re.findall(r"(--[\w-]+):\s*([^;]+);", block[1]))
        for name, bgname, need in CONTRAST_PAIRS:
            fg, bg = palette.get(name, ""), palette.get(bgname, "")
            if not all(re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in (fg, bg)):
                errs.append(f"{selector}：无法解析 {name} 或 {bgname} 的颜色")
                continue
            ratio = contrast(fg, bg)
            if ratio < need:
                errs.append(f"{selector} 对比度不足：{name} {fg} on {bgname} {bg} = {ratio}:1（需 {need}:1）")
    files = [ROOT / "index.html"] + sorted((ROOT / "guides").glob("*.html"))
    for f in files:
        html = f.read_text(encoding="utf-8")
        styles = re.findall(r"<style[^>]*>(.*?)</style>", html, re.S)
        inline = re.findall(r'style="([^"]*)"', html)
        for href in re.findall(r'<link rel="stylesheet" href="([^"?]+)', html):
            sheet = f.parent / href
            if sheet.name != "design-tokens.css":
                styles.append(sheet.read_text(encoding="utf-8"))
        body = "\n".join(styles)
        hexes = re.findall(r"#[0-9a-fA-F]{3,8}\b", body)
        if hexes:
            warns.append(f"{f.relative_to(ROOT)}：样式表内仍有 {len(hexes)} 处硬编码颜色（应改用 Token）")
        raw_fs = re.findall(r"font-size:\s*([0-9.]+)px", body)
        if raw_fs:
            warns.append(f"{f.relative_to(ROOT)}：样式表内仍有 {len(raw_fs)} 处硬编码字号（应改用 Token）")
        for s in inline:
            hexes_i = re.findall(r"#[0-9a-fA-F]{3,8}\b", s)
            if hexes_i:
                warns.append(f"{f.relative_to(ROOT)}：内联样式含硬编码颜色 {hexes_i}")
    if not (ROOT / "assets/css/design-tokens.css").exists():
        errs.append("缺少 assets/css/design-tokens.css")
    return errs, warns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", nargs="*", help="相对站点源码的路径")
    ap.add_argument("--widths", nargs="*", type=int, default=WIDTHS)
    ap.add_argument("--no-shots", action="store_true")
    args = ap.parse_args()

    pages = args.pages or ["index.html"] + [str(p.relative_to(ROOT)) for p in sorted((ROOT / "guides").glob("*.html"))]
    httpd, port = serve(ROOT)
    base = f"http://127.0.0.1:{port}/"
    if not args.no_shots:
        SHOT_DIR.mkdir(parents=True, exist_ok=True)

    from playwright.sync_api import sync_playwright

    errors, warnings, rows = [], [], []
    tok_errs, tok_warns = token_lint()
    errors += tok_errs
    warnings += tok_warns

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        for page_path in pages:
            for width in args.widths:
                page = browser.new_page(viewport={"width": width, "height": HEIGHTS.get(width, 900)}, device_scale_factor=1)
                page.goto(base + page_path, wait_until="load")
                page.wait_for_timeout(350)
                try:
                    page.evaluate("document.fonts.ready")
                except Exception:
                    pass
                data = page.evaluate(AUDIT_JS)
                tag = f"{page_path} @ {width}px"
                if not data["tokens"]:
                    errors.append(f"{tag}：未加载 design-tokens.css（CSS 变量为空）")
                if data["scrollWidth"] > width + 1:
                    errors.append(f"{tag}：页面横向溢出 {data['scrollWidth']}px > {width}px")
                for o in data["overflow"][:6]:
                    errors.append(f"{tag}：元素越界 {o['el']} right={o['right']}")
                for c in data["clipped"][:6]:
                    errors.append(f"{tag}：文字被裁切 {c['el']} ({c['scrollWidth']}>{c['clientWidth']})")
                for b in data["broken"][:6]:
                    errors.append(f"{tag}：图片加载失败 {b}")
                for s in data["small"][:8]:
                    warnings.append(f"{tag}：触控目标偏小 {s['el']} {s['w']}×{s['h']}")
                for t in data["tiny"][:8]:
                    warnings.append(f"{tag}：移动端字号过小 {t['el']} {t['fs']}px")
                rows.append({"page": page_path, "width": width, "scrollWidth": data["scrollWidth"],
                             "overflow": len(data["overflow"]), "clipped": len(data["clipped"]),
                             "small": len(data["small"]), "broken": len(data["broken"])})
                if not args.no_shots and width in SHOT_WIDTHS:
                    name = page_path.replace("/", "_").replace(".html", "")
                    page.screenshot(path=str(SHOT_DIR / f"{name}-{width}.png"), full_page=True)
                page.close()
            # 深色模式抽查：首页每档宽度各一张
            if page_path == "index.html" and not args.no_shots:
                for width in [w for w in args.widths if w in SHOT_WIDTHS]:
                    page = browser.new_page(viewport={"width": width, "height": HEIGHTS.get(width, 900)})
                    page.goto(base + page_path, wait_until="load")
                    page.evaluate("document.documentElement.setAttribute('data-theme','dark')")
                    page.wait_for_timeout(300)
                    page.screenshot(path=str(SHOT_DIR / f"index-dark-{width}.png"), full_page=True)
                    page.close()
        browser.close()
    httpd.shutdown()

    report = ["# 视觉审查报告", "", f"- 时间：{dt.datetime.now():%Y-%m-%d %H:%M}",
              f"- 页面数：{len(pages)}，宽度：{args.widths}", ""]
    report += ["## 错误", ""] + ([f"- {e}" for e in errors] or ["- 无"]) + [""]
    report += ["## 警告", ""] + ([f"- {w}" for w in warnings] or ["- 无"]) + [""]
    report += ["## 明细", "", "| 页面 | 宽度 | 页面宽 | 越界 | 裁切 | 小目标 | 图片失败 |", "|---|---|---|---|---|---|---|"]
    report += [f"| {r['page']} | {r['width']} | {r['scrollWidth']} | {r['overflow']} | {r['clipped']} | {r['small']} | {r['broken']} |" for r in rows]
    if not args.no_shots:
        report += ["", f"截图目录：`{SHOT_DIR.relative_to(REPO)}`"]
    out = SHOT_DIR / "report.md" if not args.no_shots else REPO / "文档" / "视觉审查" / f"report-{dt.date.today()}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(report) + "\n", encoding="utf-8")

    print(f"错误 {len(errors)} · 警告 {len(warnings)} · 报告 {out}")
    for e in errors[:20]:
        print("  ERR", e)
    for w in warnings[:15]:
        print("  WARN", w)
    if len(errors) > 20:
        print(f"  ... 其余 {len(errors) - 20} 条见报告")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
