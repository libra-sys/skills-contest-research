# -*- coding: utf-8 -*-
"""小红书 CDP 采集：接管本机已登录的 Edge（cookie 与浏览器指纹同源）

原理：不导出、不注入 cookie，直接 connect_over_cdp 到用户真实浏览器，
      避免"cookie 跨环境 → 设备指纹错配 → 设备登录超限"的风控。
      详情页通过"搜索页真实点击卡片"进入（带 xsec_token），绕过裸 URL 的 300031 风控。

前置：Edge 必须以 --remote-debugging-port=9222 启动（专用非默认 profile），且已登录小红书。
用法：
    python xhs_cdp_spider.py --dry-run              # 只验证连通与登录态
    python xhs_cdp_spider.py --keyword 技能大赛 --comment-top 3
    python xhs_cdp_spider.py --max 5 --comment-top 3 # 前 5 组关键词，每条采 3 楼评论
"""
import os
import sys
import csv
import json
import time
import random
import argparse
from datetime import datetime
from pathlib import Path

CDP_URL = "http://127.0.0.1:9222"
OUT_DIR = Path(__file__).resolve().parent / "xhs_cdp_data"
NOTES_CSV = OUT_DIR / "notes.csv"
COMMENTS_CSV = OUT_DIR / "comments.csv"
RAW_JSONL = OUT_DIR / "notes_raw.jsonl"

# 采集方向：中华传统技艺赛道 + 同类赛事/活动，不限定具体技艺
KEYWORDS = [
    "职业院校技能大赛 中华传统技艺",
    "世界职业院校技能大赛 2026",
    "技能大赛 非遗 参赛作品",
    "技能大赛 获奖作品 分享",
    "非遗技艺 大赛 现场展示",
    "大学生 非遗 创新创业大赛",
    "传统技艺 技能竞赛",
    "非遗 文创 赛事 大学生",
    "职业教育 传统文化 技能比赛",
    "技能大赛 国赛 备赛经验",
    "非遗传承 活动 高校",
    "传统手工艺 比赛 获奖",
]

NOTE_FIELDS = ["track", "keyword", "note_id", "title", "user", "likes", "note_url", "captured_at"]
COMMENT_FIELDS = ["note_id", "comment_id", "user", "content", "likes", "captured_at"]

STEALTH = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
Object.defineProperty(navigator, 'plugins', {get: () => [1,2,3,4,5]});
window.chrome = window.chrome || {runtime: {}};
"""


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


def check_login(page):
    """真实登录判据：有头像/用户区、无登录按钮。不用 cookie（未登录也有占位 cookie）。"""
    page.goto("https://www.xiaohongshu.com/explore", timeout=45000)
    page.wait_for_timeout(4000)
    avatars = page.locator(".reds-avatar, .user-info, [class*=avatar]").count()
    login_btns = page.locator("text=登录").count()
    ok = avatars > 0 and login_btns == 0
    print(f"[xhs] 登录态: {'已登录' if ok else '未登录'} (头像{avatars}/登录按钮{login_btns})", flush=True)
    return ok


def parse_card(it):
    """从搜索卡片解析：标题 / 作者 / 点赞。卡片 inner_text 结构不固定，用启发式。"""
    try:
        href = it.locator("a").first.get_attribute("href") if it.locator("a").count() else ""
        if not href or "/explore/" not in href:
            return None
        note_id = href.split("/explore/")[-1].split("?")[0]
        lines = [x.strip() for x in it.inner_text().split("\n") if x.strip()]
        title, user, likes = "", "", 0
        # 末行是点赞数（纯数字或带万）
        if lines and lines[-1].replace(",", "").replace("万", "").isdigit():
            likes = parse_count(lines.pop())
        # 含日期的行（如 06-28 / 04-16 / 昨天 20:51 / 08-12）剔除
        lines = [x for x in lines if not (
            (len(x) == 5 and x[2] == "-") or "昨天" in x or "今天" in x or
            ("-" in x and len(x) <= 6 and x.replace("-", "").isdigit()) or
            (x[:2].isdigit() and ":" in x)
        )]
        if len(lines) >= 2:
            # 卡片内文本顺序不固定（有时作者在前、有时标题在前），按长度判断：
            # 标题通常更长/更完整，作者名通常短且像用户名
            a, b = lines[0], lines[1]
            if len(a) >= len(b):
                title, user = a[:200], b[:80]
            else:
                title, user = b[:200], a[:80]
        elif len(lines) == 1:
            title = lines[0][:200]
        return {"note_id": note_id, "title": title, "user": user, "likes": likes,
                "note_url": "https://www.xiaohongshu.com" + href if href.startswith("/") else href}
    except Exception:
        return None


def crawl_notes(page, keyword):
    page.goto("https://www.xiaohongshu.com/search_result?keyword=" + keyword, timeout=45000)
    page.wait_for_timeout(3500)
    for _ in range(5):
        page.mouse.wheel(0, 5000)
        page.wait_for_timeout(random.uniform(1800, 2800))
    items = page.locator("section.note-item")
    notes = []
    for i in range(items.count()):
        n = parse_card(items.nth(i))
        if n:
            notes.append(n)
    return notes


def crawl_comments_by_click(items_page, index, top_n):
    """从搜索页真实点击第 index 张卡片进详情（带 xsec_token），采评论，再返回。"""
    comments = []
    try:
        items = items_page.locator("section.note-item")
        if index >= items.count():
            return comments
        items.nth(index).click(timeout=10000)
        items_page.wait_for_timeout(4500)
        for _ in range(3):
            items_page.mouse.wheel(0, 2500)
            items_page.wait_for_timeout(random.uniform(1200, 2000))
        note_id = items_page.url.split("/explore/")[-1].split("?")[0]
        try:
            items_page.locator(".comment-item").first.wait_for(timeout=6000)
        except Exception:
            return comments
        citems = items_page.locator(".comment-item")
        for j in range(min(top_n, citems.count())):
            c = citems.nth(j)
            try:
                user = c.locator(".author .name, [class*=name]").first.inner_text() if c.locator(".author .name, [class*=name]").count() else ""
                content = c.locator(".content, [class*=content]").first.inner_text() if c.locator(".content, [class*=content]").count() else ""
                like = c.locator(".like .count, [class*=like] [class*=count]").first.inner_text() if c.locator(".like .count, [class*=like] [class*=count]").count() else "0"
                if content.strip():
                    comments.append({"note_id": note_id, "comment_id": "", "user": user.strip()[:80],
                                     "content": content.strip()[:500], "likes": parse_count(like)})
            except Exception:
                continue
    except Exception as e:
        print(f"    [!] 评论失败 idx={index}: {str(e)[:120]}", flush=True)
    return comments


def ensure_files():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if not NOTES_CSV.exists():
        with open(NOTES_CSV, "w", encoding="utf-8-sig", newline="") as f:
            csv.DictWriter(f, fieldnames=NOTE_FIELDS).writeheader()
    if not COMMENTS_CSV.exists():
        with open(COMMENTS_CSV, "w", encoding="utf-8-sig", newline="") as f:
            csv.DictWriter(f, fieldnames=COMMENT_FIELDS).writeheader()


def row_key(row, key):
    """评论用 note_id+user+content 组合键（comment_id 常为空），笔记用 note_id。"""
    if key == "note_id" and "content" in row:
        return "|".join([row.get("note_id", ""), row.get("user", ""), row.get("content", "")])
    return row.get(key, "")


def load_existing(path, key):
    existing = set()
    if path.exists():
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                existing.add(row_key(r, key))
    return existing


def append_rows(path, fields, rows, existing, key):
    written = 0
    with open(path, "a", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        for r in rows:
            k = row_key(r, key)
            if not k or k in existing:
                continue
            w.writerow(r)
            existing.add(k)
            written += 1
    return written


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="只验证连通与登录")
    ap.add_argument("--max", type=int, default=None, help="最多采几组关键词")
    ap.add_argument("--keyword", default=None, help="只采单个关键词")
    ap.add_argument("--comment-top", type=int, default=0, help="每个关键词前 N 篇采评论")
    args = ap.parse_args()

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        try:
            browser = p.chromium.connect_over_cdp(CDP_URL)
        except Exception as e:
            print("[xhs] CDP 连接失败：", str(e)[:200], flush=True)
            return 1
        ctx = browser.contexts[0] if browser.contexts else browser.new_context()
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.add_init_script(STEALTH)

        if not check_login(page):
            print("[xhs] 未登录，请先在这个 Edge 里扫码登录小红书", flush=True)
            browser.close()
            return 1
        if args.dry_run:
            browser.close()
            return 0

        ensure_files()
        existing_notes = load_existing(NOTES_CSV, "note_id")
        existing_cmts = load_existing(COMMENTS_CSV, "note_id")
        kws = [args.keyword] if args.keyword else KEYWORDS[:args.max] if args.max else KEYWORDS
        total_notes = total_cmts = 0
        for kw in kws:
            print(f"[xhs] 搜索：{kw}", flush=True)
            try:
                notes = crawl_notes(page, kw)
            except Exception as e:
                print(f"    [!] 搜索失败：{str(e)[:120]}", flush=True)
                time.sleep(random.uniform(3, 6))
                continue
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            for n in notes:
                n["track"] = "中华传统技艺"
                n["keyword"] = kw
                n["captured_at"] = now
            w = append_rows(NOTES_CSV, NOTE_FIELDS, notes, existing_notes, "note_id")
            total_notes += w
            print(f"    -> 笔记 {len(notes)} 条，新增 {w}", flush=True)

            if args.comment_top:
                for idx in range(min(args.comment_top, len(notes))):
                    cmts = crawl_comments_by_click(page, idx, 3)
                    for c in cmts:
                        c["captured_at"] = now
                    wc = append_rows(COMMENTS_CSV, COMMENT_FIELDS, cmts, existing_cmts, "note_id")
                    total_cmts += wc
                    print(f"       评论 idx{idx} -> {len(cmts)} 条，新增 {wc}", flush=True)
                    time.sleep(random.uniform(2, 4))
                    try:
                        page.go_back(timeout=15000)
                        page.wait_for_timeout(2500)
                    except Exception:
                        break
            time.sleep(random.uniform(4, 8))  # 防风控
        browser.close()
        print(f"[xhs] 完成：笔记新增 {total_notes}，评论新增 {total_cmts}", flush=True)
        print(f"[xhs] 输出：{NOTES_CSV} / {COMMENTS_CSV}", flush=True)
        return 0


if __name__ == "__main__":
    sys.exit(main())
