#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GEO / SEO 自动审计脚本（按 AGENTS.md 校验要求）
检查项：
  1. HTML 关键标签闭合平衡（html/head/body/header/footer/main/section/style/script/div/table/details）
  2. JSON-LD 块可被 json 解析（404 noindex 跳转页豁免）
  3. 全站禁用词（陈玉君 / 第一财经 / 精通AI Agent / BRC2.0 / photo_ 线下实拍）
  4. 禁止境外阻塞外链（fonts.googleapis.com / fonts.gstatic.com）
  5. 关键 SEO 字段：title / meta description / canonical（404 豁免）
  6. sitemap.xml 每个 URL 都有对应文件（首页除外）且收录全部 guide 页
  7. llms.txt 覆盖全部 guide 页面 URL
  8. 内联 <script> 通过 JavaScriptCore 语法校验（--skip-jsc 跳过）
  9. 首页与 guide 页均含 JSON-LD 结构化数据
用法：python3 scripts/geo_check.py [--skip-jsc]
"""
import html.parser
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSC = '/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc'
FORBIDDEN = ['陈玉君', '第一财经', '精通AI Agent', 'BRC2.0', 'photo_']
BLOCKED_RES = ['fonts.googleapis.com', 'fonts.gstatic.com']
HTML_FILES = ['index.html', '404.html'] + sorted(f'guides/{f}' for f in os.listdir(os.path.join(BASE, 'guides')) if f.endswith('.html'))
PAIRED = ['html', 'head', 'body', 'header', 'footer', 'main', 'section', 'style', 'script', 'div', 'table', 'details', 'form', 'ul', 'ol', 'h1', 'h2', 'h3', 'h4', 'thead', 'tbody', 'tr', 'td', 'th', 'a', 'span', 'p', 'li', 'label', 'select', 'textarea', 'button', 'nav', 'article', 'aside', 'summary']

errors = []
warnings = []


class TagBalancer(html.parser.HTMLParser):
    VOID = {'br', 'hr', 'img', 'input', 'meta', 'link', 'source', 'wbr', 'area', 'base', 'col', 'embed', 'track', 'param'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.problems = []

    def handle_starttag(self, tag, attrs):
        if tag in self.VOID or tag not in PAIRED:
            return
        self.stack.append((tag, self.getpos()))

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if tag not in PAIRED or tag in self.VOID:
            return
        if not self.stack:
            self.problems.append(f'多余闭合标签 </{tag}> 在第 {self.getpos()[0]} 行')
            return
        opened, pos = self.stack.pop()
        if opened != tag:
            # 允许 <p> 与 <li> 的隐式闭合等浏览器宽松行为，仅告警
            if tag in ('p', 'li', 'td', 'th', 'tr') and tag in [t for t, _ in self.stack]:
                while self.stack and self.stack[-1][0] != tag:
                    self.stack.pop()
                self.stack.pop()
            else:
                self.problems.append(f'第 {pos[0]} 行 <{opened}> 与第 {self.getpos()[0]} 行 </{tag}> 不匹配')

    def balance(self):
        for tag, pos in self.stack:
            self.problems.append(f'第 {pos[0]} 行 <{tag}> 未闭合')
        return self.problems


def check_html(path):
    rel = os.path.relpath(path, BASE)
    is_redirect = os.path.basename(path) == '404.html'
    with open(path, encoding='utf-8') as fh:
        content = fh.read()
    # 1. 标签闭合
    p = TagBalancer()
    p.feed(content)
    for prob in p.balance():
        errors.append(f'[{rel}] 标签问题：{prob}')
    # 2. JSON-LD（404 为 noindex 跳转页，豁免）
    if not is_redirect:
        ld_blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', content, re.S)
        if not ld_blocks:
            errors.append(f'[{rel}] 缺少 JSON-LD 结构化数据')
        for i, blk in enumerate(ld_blocks):
            try:
                json.loads(blk)
            except json.JSONDecodeError as e:
                errors.append(f'[{rel}] JSON-LD 第 {i + 1} 块解析失败：{e}')
    # 3. 禁用词
    for w in FORBIDDEN:
        if w in content:
            errors.append(f'[{rel}] 出现禁用词：{w}')
    # 4. 境外阻塞外链
    for r in BLOCKED_RES:
        if r in content:
            errors.append(f'[{rel}] 包含境外阻塞资源：{r}')
    # 5. SEO 字段（404 为 noindex 跳转页，豁免）
    if not is_redirect:
        if '<title>' not in content or '</title>' not in content:
            errors.append(f'[{rel}] 缺少 <title>')
        if re.search(r'<meta name="description"', content) is None:
            errors.append(f'[{rel}] 缺少 meta description')
        if 'rel="canonical"' not in content:
            errors.append(f'[{rel}] 缺少 canonical 链接')
    return content


def check_sitemap(content_by_file):
    sitemap_path = os.path.join(BASE, 'sitemap.xml')
    tree = ET.parse(sitemap_path)
    ns = {'sm': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
    locs = [loc.text for loc in tree.findall('.//sm:url/sm:loc', ns)]
    if len(locs) != len(set(locs)):
        errors.append('[sitemap.xml] 存在重复 URL')
    for loc in locs:
        p = loc.replace('https://caigenai.cn/', '')
        candidate = os.path.join(BASE, p) if p else os.path.join(BASE, 'index.html')
        if not os.path.isfile(candidate):
            errors.append(f'[sitemap.xml] {loc} 没有对应文件')
    guide_files = sorted(os.listdir(os.path.join(BASE, 'guides')))
    sitemap_urls = {l.replace('https://caigenai.cn/', '') for l in locs}
    for g in guide_files:
        if g.endswith('.html') and f'guides/{g}' not in sitemap_urls:
            errors.append(f'[sitemap.xml] guide 页 {g} 未收录进 sitemap')
    # llms.txt 覆盖
    llms = open(os.path.join(BASE, 'llms.txt'), encoding='utf-8').read()
    for loc in locs:
        if loc != 'https://caigenai.cn/' and loc not in llms:
            errors.append(f'[llms.txt] 未收录 {loc}')


def check_jsc(content_by_file):
    if not os.path.exists(JSC):
        warnings.append('jsc 不存在，跳过 JS 校验')
        return
    import tempfile
    for rel, content in content_by_file.items():
        for i, m in enumerate(re.finditer(r'<script(?:\s[^>]*)?>(.*?)</script>', content, re.S)):
            tag_head = m.group(0)[:120]
            if 'ld+json' in tag_head:
                continue
            s = m.group(1).strip()
            if not s:
                continue
            with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as fh:
                fh.write(s)
                tmp = fh.name
            try:
                r = subprocess.run([JSC, '-e', f'new Function(readFile("{tmp}"));'], capture_output=True, text=True, timeout=60)
                if r.returncode != 0:
                    errors.append(f'[{rel}] 内联 JS 第 {i + 1} 段语法错误：{r.stderr.strip()[:300]}')
            finally:
                os.unlink(tmp)


def main():
    content_by_file = {}
    for f in HTML_FILES:
        path = os.path.join(BASE, f)
        if os.path.isfile(path):
            content_by_file[f] = check_html(path)
        else:
            errors.append(f'[{f}] 文件缺失（审计清单参考）')
    check_sitemap(content_by_file)
    if '--skip-jsc' not in sys.argv:
        check_jsc(content_by_file)
    print(f'审计完成：{len(HTML_FILES)} 个 HTML + sitemap/llms')
    for w in warnings:
        print(f'  [WARN] {w}')
    for e in errors:
        print(f'  [ERROR] {e}')
    if errors:
        print(f'FAIL：{len(errors)} 个错误')
        return 1
    print('PASS：全部检查通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
