# -*- coding: utf-8 -*-
"""小红书笔记 + 评论爬虫（Playwright + 登录 cookie + DOM 解析）

笔记：搜索页 DOM 解析 section.note-item 卡片（title/author/like/href）
评论：进入笔记详情页，DOM 解析评论区 .comment-item

用法：
    python -m crawlers.xiaohongshu.xhs_spider --keyword 技能大赛 --comment-top 2
    python -m crawlers.xiaohongshu.xhs_spider --max 8 --comment-top 2

环境变量：
    XHS_HEADLESS=0  有头（默认，稳妥）；=1 无头
"""
import os
import sys
import time
import json
import random
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from crawlers.common import storage  # noqa: E402

COOKIE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cookies.json")

NOTE_FIELDS = ["track", "keyword", "note_id", "title", "user", "likes", "note_url"]
COMMENT_FIELDS = ["note_id", "comment_id", "user", "content", "likes"]

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

# 反自动化检测：去掉 navigator.webdriver 等特征（降低搜索页高频采集风控概率）
STEALTH = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
Object.defineProperty(navigator, 'languages', {get: () => ['zh-CN', 'zh', 'en']});
window.chrome = window.chrome || { runtime: {} };
"""


def load_cookies():
    if not os.path.exists(COOKIE_FILE):
        print(f"[xhs] 未找到 {COOKIE_FILE}，请先运行 login_helper.py 登录")
        return None
    with open(COOKIE_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict) and "cookies" in data:
        return data["cookies"]
    return data if isinstance(data, list) else None


def parse_count(s):
    s = (s or "").strip().replace(",", "")
    if not s:
        return 0
    try:
        if "万" in s:
            return int(float(s.replace("万", "")) * 10000)
        return int(float(s))
    except Exception:
        return 0


def crawl_notes(page, keyword):
    url = f"https://www.xiaohongshu.com/search_result?keyword={keyword}"
    page.goto(url, timeout=40000)
    page.wait_for_timeout(4000)
    for _ in range(6):
        page.mouse.wheel(0, 5000)
        page.wait_for_timeout(random.uniform(2000, 3000))
    notes = []
    items = page.locator("section.note-item")
    n = items.count()
    for i in range(n):
        it = items.nth(i)
        try:
            title = it.locator(".title").inner_text() if it.locator(".title").count() else ""
            author = it.locator(".author .name").inner_text() if it.locator(".author .name").count() else ""
            like = it.locator(".like-wrapper .count").inner_text() if it.locator(".like-wrapper .count").count() else "0"
            href = it.locator("a").first.get_attribute("href") if it.locator("a").count() else ""
            note_id = href.split("/explore/")[-1].split("?")[0] if "/explore/" in href else ""
            if not note_id:
                continue
            notes.append({
                "note_id": note_id,
                "title": title.strip()[:160],
                "user": author.strip()[:60],
                "likes": parse_count(like),
                "note_url": "https://www.xiaohongshu.com" + href if href.startswith("/") else href,
            })
        except Exception:
            continue
    return notes


def crawl_comments(page, note_id):
    page.goto(f"https://www.xiaohongshu.com/explore/{note_id}", timeout=40000)
    page.wait_for_timeout(3500)
    for _ in range(4):
        page.mouse.wheel(0, 3000)
        page.wait_for_timeout(random.uniform(1500, 2500))
    comments = []
    for sel in [".comment-item", "[class*=comment-item]", ".comments-container .parent-comment"]:
        items = page.locator(sel)
        c = items.count()
        if c <= 0:
            continue
        for i in range(c):
            it = items.nth(i)
            try:
                author = it.locator(".author .name").inner_text() if it.locator(".author .name").count() else ""
                if not author:
                    author = it.locator("[class*=name]").first.inner_text() if it.locator("[class*=name]").count() else ""
                content = it.locator(".content").inner_text() if it.locator(".content").count() else ""
                if not content:
                    content = it.locator(".note-text").inner_text() if it.locator(".note-text").count() else ""
                like = it.locator(".like .count").inner_text() if it.locator(".like .count").count() else "0"
                if not content.strip():
                    continue
                comments.append({
                    "note_id": note_id,
                    "comment_id": "",
                    "user": author.strip()[:60],
                    "content": content.strip()[:300],
                    "likes": parse_count(like),
                })
            except Exception:
                continue
        break
    return comments


def main(keyword=None, max_kw=None, comment_top=0):
    cookies = load_cookies()
    if not cookies:
        print("[xhs] 缺少 cookie，退出。")
        return

    from crawlers.common import keywords as kwmod
    kws = [keyword] if keyword else kwmod.all_cn_keywords()
    if max_kw and not keyword:
        kws = kws[:max_kw]

    from playwright.sync_api import sync_playwright
    headless = os.environ.get("XHS_HEADLESS", "0") == "1"
    total_notes = total_comments = 0
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless,
                                    args=["--disable-blink-features=AutomationControlled"])
        context = browser.new_context(viewport={"width": 1280, "height": 800},
                                      locale="zh-CN", user_agent=UA)
        context.add_init_script(STEALTH)
        context.add_cookies(cookies)
        page = context.new_page()

        for kw in kws:
            print(f"[xhs] 搜索: {kw}", flush=True)
            try:
                notes = crawl_notes(page, kw)
            except Exception as e:
                print(f"    [!] 搜索失败: {e}", flush=True)
                continue
            for n in notes:
                n["track"] = kwmod.track_for_keyword(kw)
                n["keyword"] = kw
            storage.save_csv("xhs", "notes", notes, NOTE_FIELDS)
            total_notes += len(notes)
            print(f"    -> 笔记 {len(notes)} 条", flush=True)

            if comment_top:
                for n in notes[:comment_top]:
                    try:
                        cmts = crawl_comments(page, n["note_id"])
                    except Exception as e:
                        print(f"    [!] 评论失败 {n['note_id']}: {e}", flush=True)
                        continue
                    storage.save_csv("xhs", "comments", cmts, COMMENT_FIELDS)
                    total_comments += len(cmts)
                    print(f"       评论 {n['note_id']} -> {len(cmts)} 条", flush=True)
                    time.sleep(random.uniform(2, 4))
            time.sleep(random.uniform(2, 4))
        browser.close()
    print(f"[xhs] 完成：笔记 {total_notes}，评论 {total_comments}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--keyword", default=None, help="仅搜单个关键词")
    ap.add_argument("--max", type=int, default=None, help="限制关键词数量")
    ap.add_argument("--comment-top", type=int, default=0, help="每个关键词前 N 篇笔记采评论")
    args = ap.parse_args()
    main(args.keyword, args.max, args.comment_top)