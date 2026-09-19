# -*- coding: utf-8 -*-
"""小红书评论采集（API 直连，绕过详情页 300031 风控）

方案：xhshow 库生成 XYW_ 签名（2026-03 起数据类 API 必须用 xyw 格式，xys 会被 406 拒）
+ build_url 保持逗号不编码，直连 edith.xiaohongshu.com 评论接口。

用法：
    python -m crawlers.xiaohongshu.xhs_comment --limit 200          # 只采前 200 条笔记的评论
    python -m crawlers.xiaohongshu.xhs_comment --min-likes 100      # 只采点赞>=100 的笔记
    python -m crawlers.xiaohongshu.xhs_comment --track G27_新一代信息技术  # 只采某赛道
"""
import os
import sys
import json
import csv
import time
import random
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from xhshow import Xhshow
import requests

from crawlers.common import storage

COOKIE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cookies.json")
BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NOTES_CSV = os.path.join(BASE, "data", "xhs", "notes.csv")

COMMENT_URL = "https://edith.xiaohongshu.com/api/sns/web/v2/comment/page"
COMMENT_URI = "/api/sns/web/v2/comment/page"

COMMENT_FIELDS = ["note_id", "comment_id", "user", "content", "likes"]

COMMON_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"),
    "Referer": "https://www.xiaohongshu.com/",
    "Origin": "https://www.xiaohongshu.com",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "cache-control": "no-cache",
}


def load_cookie_dict():
    with open(COOKIE_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    cs = data.get("cookies", data) if isinstance(data, dict) else data
    return {c["name"]: c["value"] for c in cs}


def fetch_comments_page(client, cookies, note_id, cursor="", max_pages=1):
    """抓某笔记的一页/多页评论，返回 list[dict]"""
    out = []
    cur = cursor
    for _ in range(max_pages):
        params = {
            "note_id": note_id,
            "cursor": cur,
            "top_comment_id": "",
            "image_scenes": "jpg,webp,avif",
            "xsec_token": "",
        }
        headers = client.sign_headers_get(uri=COMMENT_URI, cookies=cookies, params=params,
                                          sign_format="xyw")
        headers = {**COMMON_HEADERS, **headers}
        full_url = client.build_url(COMMENT_URL, params)
        resp = requests.get(full_url, headers=headers, cookies=cookies, timeout=15)
        data = resp.json()
        code = data.get("code")
        if data.get("success") and code == 0:
            d = data.get("data") or {}
            for c in d.get("comments") or []:
                uinfo = c.get("user_info") or {}
                out.append({
                    "note_id": note_id,
                    "comment_id": str(c.get("id", "")),
                    "user": uinfo.get("nickname", ""),
                    "content": (c.get("content") or "").replace("\n", " ").strip(),
                    "likes": int(c.get("like_count") or 0),
                })
            if not d.get("has_more"):
                break
            cur = d.get("cursor", "")
            if not cur:
                break
        elif code == -100:  # 登录过期
            return out, "expired"
        elif code == 300011:  # 账号异常
            return out, "banned"
        else:
            return out, f"code={code} msg={data.get('msg')}"
        time.sleep(random.uniform(1.0, 2.0))
    return out, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="最多采多少条笔记的评论")
    ap.add_argument("--min-likes", type=int, default=0, help="只采点赞>=该值的笔记")
    ap.add_argument("--track", default=None, help="只采某赛道")
    ap.add_argument("--pages", type=int, default=1, help="每笔记最多采几页评论(每页约20条)")
    ap.add_argument("--sort-by-likes", action="store_true", help="按点赞降序采（优先高赞笔记）")
    args = ap.parse_args()

    cookies = load_cookie_dict()
    client = Xhshow()

    with open(NOTES_CSV, "r", encoding="utf-8-sig") as f:
        notes = list(csv.DictReader(f))

    # 过滤
    notes = [n for n in notes if n.get("note_id")]
    if args.track:
        notes = [n for n in notes if n.get("track") == args.track]
    if args.min_likes > 0:
        notes = [n for n in notes if int(n.get("likes") or 0) >= args.min_likes]
    if args.sort_by_likes:
        notes.sort(key=lambda n: -int(n.get("likes") or 0))
    if args.limit:
        notes = notes[:args.limit]

    print(f"[xhs-comment] 目标 {len(notes)} 条笔记，每笔记最多 {args.pages} 页评论", flush=True)

    total = 0
    expired_notes = 0
    for i, n in enumerate(notes):
        note_id = n["note_id"]
        try:
            comments, err = fetch_comments_page(client, cookies, note_id, max_pages=args.pages)
        except Exception as e:
            print(f"  [!] {note_id} 异常 {repr(e)[:80]}", flush=True)
            time.sleep(2)
            continue

        if err == "expired":
            expired_notes += 1
            if expired_notes >= 3:
                print(f"\n[xhs-comment] 连续 {expired_notes} 条登录过期，cookie 已失效，请重新扫码登录后重跑。", flush=True)
                break
            print(f"  [login-expired] {note_id}", flush=True)
            continue
        elif err == "banned":
            print(f"\n[xhs-comment] 账号异常(300011)，需切换账号/换IP后重试，已停止。", flush=True)
            break
        elif err:
            print(f"  [err:{err}] {note_id}", flush=True)

        if comments:
            storage.save_csv("xhs", "comments", comments, COMMENT_FIELDS)
            total += len(comments)
            print(f"  [{i+1}/{len(notes)}] {note_id} -> {len(comments)} 条 (累计 {total})", flush=True)
        else:
            print(f"  [{i+1}/{len(notes)}] {note_id} -> 0 条", flush=True)

        time.sleep(random.uniform(1.2, 2.5))

    print(f"[xhs-comment] 完成：共采 {total} 条评论", flush=True)


if __name__ == "__main__":
    main()