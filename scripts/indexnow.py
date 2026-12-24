#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""IndexNow 提交脚本：读取 sitemap.xml 中的全部 URL，向 IndexNow 服务主动推送。
用法：python3 scripts/indexnow.py [--dry-run]
说明：站点根目录需存在 <KEY>.txt 验证文件（内容为 KEY 本身），供 IndexNow 校验归属。"""
import json
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITEMAP = os.path.join(BASE, 'sitemap.xml')
KEY_FILE = [f for f in os.listdir(BASE) if f.endswith('.txt') and len(f) == 36 and f[:-4].isalnum()]
SITE = 'https://caigenai.cn'

def main() -> int:
    if not KEY_FILE:
        print('ERROR: 未找到 IndexNow 验证 key 文件（根目录 <32位hex>.txt）', file=sys.stderr)
        return 1
    key = KEY_FILE[0][:-4]
    tree = ET.parse(SITEMAP)
    ns = {'sm': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
    urls = [loc.text for loc in tree.findall('.//sm:url/sm:loc', ns)]
    if not urls:
        print('ERROR: sitemap.xml 中没有 URL', file=sys.stderr)
        return 1
    payload = {
        'host': 'caigenai.cn',
        'key': key,
        'keyLocation': f'{SITE}/{key}.txt',
        'urlList': urls,
    }
    if '--dry-run' in sys.argv:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        print(f'DRY-RUN: 共 {len(urls)} 个 URL，未实际提交')
        return 0
    req = urllib.request.Request(
        'https://api.indexnow.org/indexnow',
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json; charset=utf-8', 'User-Agent': 'caigenai-indexnow/1.0'},
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            print(f'OK: IndexNow 返回 HTTP {resp.status}，已提交 {len(urls)} 个 URL')
            return 0
    except urllib.error.HTTPError as e:
        print(f'ERROR: IndexNow 返回 HTTP {e.code}：{e.read().decode("utf-8", "replace")}', file=sys.stderr)
        return 1
    except Exception as e:  # noqa: BLE001
        print(f'ERROR: {e}', file=sys.stderr)
        return 1

if __name__ == '__main__':
    sys.exit(main())
