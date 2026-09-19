# -*- coding: utf-8 -*-
"""测试2：遍历多个高赞笔记，浏览器内 fetch + 签名，看哪些能拿到评论、是否需要 xsec_token"""
import os
import sys
import json
import csv
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from playwright.sync_api import sync_playwright
from xhshow import Xhshow

COOKIE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cookies.json")
BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NOTES_CSV = os.path.join(BASE, "data", "xhs", "notes.csv")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

COMMENT_URI = "/api/sns/web/v2/comment/page"
COMMENT_URL = "https://edith.xiaohongshu.com/api/sns/web/v2/comment/page"


def main():
    cookies = json.load(open(COOKIE_FILE, encoding="utf-8"))
    cs = cookies.get("cookies", cookies) if isinstance(cookies, dict) else cookies
    cd = {c["name"]: c["value"] for c in cs}
    client = Xhshow()

    # 取点赞 top 的 10 条笔记
    with open(NOTES_CSV, encoding="utf-8-sig") as f:
        notes = list(csv.DictReader(f))
    notes = [n for n in notes if n.get("note_id")]
    notes.sort(key=lambda n: -int(n.get("likes") or 0))
    sample = notes[:10]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False,
                                    args=["--disable-blink-features=AutomationControlled"])
        context = browser.new_context(viewport={"width": 1366, "height": 900}, locale="zh-CN", user_agent=UA)
        context.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined});")
        context.add_cookies(cs)
        page = context.new_page()
        page.goto("https://www.xiaohongshu.com/explore", timeout=40000)
        page.wait_for_timeout(3000)

        js = """
        async (arg) => {
            const {url, hdrs} = arg;
            const r = await fetch(url, {headers: hdrs, credentials: 'include'});
            const t = await r.text();
            return {status: r.status, body: t};
        }
        """

        for n in sample:
            note_id = n["note_id"]
            params = {"note_id": note_id, "cursor": "", "top_comment_id": "",
                      "image_scenes": "jpg,webp,avif", "xsec_token": ""}
            sign = client.sign_headers_get(uri=COMMENT_URI, cookies=cd, params=params, sign_format="xyw")
            full_url = client.build_url(COMMENT_URL, params)
            hdrs = {
                "accept": "application/json, text/plain, */*",
                "x-s": sign["x-s"], "x-s-common": sign["x-s-common"], "x-t": sign["x-t"],
                "x-b3-traceid": sign["x-b3-traceid"], "x-xray-traceid": sign["x-xray-traceid"],
                "x-mns": "unload", "xy-direction": sign["xy-direction"],
            }
            try:
                resp = page.evaluate(js, {"url": full_url, "hdrs": hdrs})
                if resp.get("status") == 200 and resp.get("body"):
                    d = json.loads(resp["body"])
                    data = d.get("data") or {}
                    comments = data.get("comments") or []
                    print(f"[likes={n.get('likes')}] {note_id} -> 评论 {len(comments)} 条 | {n.get('title','')[:16]}", flush=True)
                    if comments:
                        for c in comments[:2]:
                            u = (c.get("user_info") or {}).get("nickname", "?")
                            print(f"     - [{u}] {(c.get('content') or '')[:40]}", flush=True)
                else:
                    body = (resp.get("body") or "")[:120]
                    print(f"[likes={n.get('likes')}] {note_id} -> status {resp.get('status')} body={body}", flush=True)
            except Exception as e:
                print(f"[likes={n.get('likes')}] {note_id} -> ERR {repr(e)[:100]}", flush=True)
            time.sleep(1.2)

        browser.close()


if __name__ == "__main__":
    main()