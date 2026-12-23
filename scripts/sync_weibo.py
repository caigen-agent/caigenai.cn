#!/usr/bin/env python3
"""
自动同步微博 @有数Agent 的 AI 类内容到 assets/weibo_ai.json。
仅使用 Python 标准库，零外部依赖。

环境变量：
  WEIBO_COOKIE  必填（放在 GitHub Secrets -> WEIBO_COOKIE），用于通过微博登录校验
  WEIBO_UID     必填（推荐放在 GitHub Variables -> WEIBO_UID），微博纯数字用户 ID
                也可在本地测试时传入：WEIBO_UID=1234567890 WEIBO_COOKIE="..." python3 scripts/sync_weibo.py
"""

import html as html_lib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(REPO_ROOT, "assets", "weibo_ai.json")

AI_KEYWORDS = [
    "ai", "agent", "智能体", "大模型", "llm", "deepseek", "claude", "gpt",
    "gemini", "openai", "anthropic", "token", "skill", "prompt", "提示词",
    "rag", "harness", "mcp", "工作流", "数字员工", "知识库", "cursor",
    "codex", "copilot", "qwen", "千问", "可灵", "算力", "多模态", "微调",
    "上下文", "context", "workflow", "notebooklm", "grok", "minimax",
    "智谱", "kimi", "豆包", "混元", "一人公司", "超级个体", "vibe coding",
    "fDE", "ai 培训", "ai 转型", "ai 时代",
]

EXCLUDED_KEYWORDS = ["brc2.0", "陈玉君"]

CST = timezone(timedelta(hours=8))


def strip_html(raw: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", raw or "", flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html_lib.unescape(text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def is_ai_post(text: str) -> bool:
    low = text.lower()
    if any(b.lower() in low for b in EXCLUDED_KEYWORDS):
        return False
    return any(k.lower() in low for k in AI_KEYWORDS)


def classify_topic(text: str) -> str:
    low = text.lower()
    if any(k in low for k in ["组织", "老板", "企业", "转型", "营收", "商业", "客户", "培训", "员工", "管理"]):
        return "AI 组织/商业"
    if any(k in low for k in ["行业", "趋势", "大厂", "竞争", "市场", "估值", "融资", "时代", "泡沫"]):
        return "AI 行业/趋势"
    return "AI 工具/实操"


def detect_form(mblog: dict) -> str:
    page_info = mblog.get("page_info") or {}
    if page_info.get("type") == "video" or page_info.get("object_type") == "video":
        return "视频"
    if mblog.get("pic_ids") or mblog.get("pic_infos") or mblog.get("pic_num", 0) > 0:
        return "图文"
    return "纯文字"


def parse_created_at(created_at: str) -> tuple[str, str]:
    try:
        dt = datetime.strptime(created_at, "%a %b %d %H:%M:%S %z %Y").astimezone(CST)
        return dt.strftime("%Y-%m-%d"), dt.strftime("%H:%M")
    except Exception:
        now = datetime.now(CST)
        return now.strftime("%Y-%m-%d"), now.strftime("%H:%M")


def fetch_json(url: str, cookie: str, uid: str = "") -> dict:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Referer": f"https://weibo.com/u/{uid}" if uid else "https://weibo.com/",
        "X-Requested-With": "XMLHttpRequest",
        "Cookie": cookie,
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_full_text(mblog: dict, cookie: str, uid: str) -> str:
    raw = mblog.get("text_raw") or mblog.get("text") or ""
    if mblog.get("isLongText") and mblog.get("mblogid"):
        try:
            data = fetch_json(
                f"https://weibo.com/ajax/statuses/longtext?id={mblog['mblogid']}",
                cookie,
                uid,
            )
            long_txt = (data.get("data") or {}).get("longTextContent")
            if long_txt:
                raw = long_txt
        except Exception:
            pass
    return strip_html(raw)


def main() -> int:
    cookie = os.environ.get("WEIBO_COOKIE", "").strip()
    uid = os.environ.get("WEIBO_UID", "").strip()

    if not cookie:
        print("INFO: 未配置 WEIBO_COOKIE，跳过本次抓取（保留现有 weibo_ai.json）。")
        return 0
    if not uid:
        print("ERROR: 未配置 WEIBO_UID。请在 GitHub 仓库 Settings -> Secrets and variables -> Actions -> Variables 中添加 WEIBO_UID（纯数字 UID）。")
        return 1

    # 读取现有数据
    existing = []
    if os.path.isfile(DATA_PATH):
        with open(DATA_PATH, "r", encoding="utf-8") as f:
            existing = json.load(f)

    seen_urls = {item.get("url", "") for item in existing if item.get("url")}
    added = []
    updated_stats = 0

    for page in (1, 2):
        api_url = f"https://weibo.com/ajax/statuses/mymblog?uid={urllib.parse.quote(uid)}&page={page}&feature=0"
        try:
            payload = fetch_json(api_url, cookie, uid)
        except urllib.error.HTTPError as e:
            print(f"ERROR: 微博接口返回 HTTP {e.code}，请检查 WEIBO_COOKIE 是否已过期。")
            return 1
        except Exception as e:
            print(f"ERROR: 拉取微博第 {page} 页失败: {e}")
            return 1

        if payload.get("ok") != 1:
            msg = payload.get("msg") or payload.get("error_type") or "ok != 1"
            print(f"ERROR: 微博接口拒绝请求（{msg}），WEIBO_COOKIE 可能已过期或需要重新登录获取。")
            return 1

        posts = (payload.get("data") or {}).get("list") or []
        if not posts:
            break

        for mblog in posts:
            # 跳过纯转发他人的微博（保留原创）
            if mblog.get("retweeted_status"):
                continue
            mid = str(mblog.get("idstr") or mblog.get("id") or "").strip()
            if not mid:
                continue
            detail_url = f"https://weibo.com/detail/{mid}"
            text = fetch_full_text(mblog, cookie, uid)
            if not text or len(text) < 12 or not is_ai_post(text):
                continue

            date_str, time_str = parse_created_at(mblog.get("created_at", ""))
            reads = int(mblog.get("reads_count") or mblog.get("read_count") or 0)
            reposts = int(mblog.get("reposts_count") or 0)
            comments = int(mblog.get("comments_count") or 0)
            likes = int(mblog.get("attitudes_count") or 0)

            if detail_url in seen_urls:
                for item in existing:
                    if item.get("url") == detail_url:
                        if (
                            reposts > int(item.get("reposts") or 0)
                            or comments > int(item.get("comments") or 0)
                            or likes > int(item.get("likes") or 0)
                            or reads > int(item.get("reads") or 0)
                        ):
                            item["reads"] = max(reads, int(item.get("reads") or 0))
                            item["reposts"] = max(reposts, int(item.get("reposts") or 0))
                            item["comments"] = max(comments, int(item.get("comments") or 0))
                            item["likes"] = max(likes, int(item.get("likes") or 0))
                            updated_stats += 1
                        break
                continue

            new_item = {
                "date": date_str,
                "time": time_str,
                "topic": classify_topic(text),
                "form": detect_form(mblog),
                "reads": reads,
                "reposts": reposts,
                "comments": comments,
                "likes": likes,
                "text": text,
                "url": detail_url,
            }
            added.append(new_item)
            seen_urls.add(detail_url)

    if not added and updated_stats == 0:
        print(f"OK: 没有新增 AI 微博，保持现有 {len(existing)} 条不变。")
        return 0

    merged = existing + added
    merged.sort(key=lambda x: f"{x.get('date', '')} {x.get('time', '')}", reverse=True)

    os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(f"OK: 新增 {len(added)} 条 AI 微博，更新互动数据 {updated_stats} 条，当前总计 {len(merged)} 条。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
