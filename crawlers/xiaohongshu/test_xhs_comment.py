# -*- coding: utf-8 -*-
"""测试：xhshow 签名 + cookie 调评论接口 /api/sns/web/v2/comment/page"""
import os
import sys
import json
import csv
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from xhshow import Xhshow
import requests

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
COOKIE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cookies.json")
NOTES_CSV = os.path.join(BASE, "data", "xhs", "notes.csv")

COMMENT_URL = "https://edith.xiaohongshu.com/api/sns/web/v2/comment/page"
COMMENT_URI = "/api/sns/web/v2/comment/page"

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
    if isinstance(data, dict) and "cookies" in data:
        cs = data["cookies"]
    else:
        cs = data
    return {c["name"]: c["value"] for c in cs}


def main():
    cookies = load_cookie_dict()
    client = Xhshow()

    # 取前 8 条不同 track 的笔记
    with open(NOTES_CSV, "r", encoding="utf-8-sig") as f:
        notes = list(csv.DictReader(f))
    seen_track = set()
    sample = []
    for n in notes:
        t = n.get("track")
        if t not in seen_track:
            seen_track.add(t)
            sample.append(n)
        if len(sample) >= 8:
            break

    for n in sample:
        note_id = n["note_id"]
        title = (n.get("title") or "")[:20]
        print(f"\n=== note {note_id} [{n.get('track')}] {title} ===", flush=True)
        params = {
            "note_id": note_id,
            "cursor": "",
            "top_comment_id": "",
            "image_scenes": "jpg,webp,avif",
            "xsec_token": "",
        }
        try:
            headers = client.sign_headers_get(uri=COMMENT_URI, cookies=cookies, params=params, sign_format="xyw")
            headers = {**COMMON_HEADERS, **headers}
            full_url = client.build_url(COMMENT_URL, params)
            resp = requests.get(full_url, headers=headers, cookies=cookies, timeout=15)
            print("  HTTP", resp.status_code, flush=True)
            data = resp.json()
            print("  success:", data.get("success"), "code:", data.get("code"), "msg:", data.get("msg"), flush=True)
            d = data.get("data") or {}
            comments = d.get("comments") or []
            print("  评论数:", len(comments), "has_more:", d.get("has_more"), flush=True)
            for c in comments[:3]:
                content = (c.get("content") or "")[:40].replace("\n", " ")
                print(f"    - [{c.get('user_info',{}).get('nickname','?')}] {content}", flush=True)
        except Exception as e:
            print("  ERR:", repr(e)[:200], flush=True)
        time.sleep(1.5)


if __name__ == "__main__":
    main()