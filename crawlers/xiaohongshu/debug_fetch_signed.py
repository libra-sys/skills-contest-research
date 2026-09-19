# -*- coding: utf-8 -*-
"""测试：真浏览器内 fetch + Python(xhshow) 算签名，混合方案抓评论"""
import os
import sys
import json
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from playwright.sync_api import sync_playwright
from xhshow import Xhshow

COOKIE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cookies.json")
NOTE_ID = "694d04bc000000001e036438"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

COMMENT_URL = "https://edith.xiaohongshu.com/api/sns/web/v2/comment/page"
COMMENT_URI = "/api/sns/web/v2/comment/page"


def main():
    cookies = json.load(open(COOKIE_FILE, encoding="utf-8"))
    cs = cookies.get("cookies", cookies) if isinstance(cookies, dict) else cookies
    cd = {c["name"]: c["value"] for c in cs}

    client = Xhshow()
    params = {"note_id": NOTE_ID, "cursor": "", "top_comment_id": "",
              "image_scenes": "jpg,webp,avif", "xsec_token": ""}
    sign = client.sign_headers_get(uri=COMMENT_URI, cookies=cd, params=params, sign_format="xyw")
    full_url = client.build_url(COMMENT_URL, params)
    print("signed url:", full_url, flush=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False,
                                    args=["--disable-blink-features=AutomationControlled"])
        context = browser.new_context(viewport={"width": 1366, "height": 900}, locale="zh-CN", user_agent=UA)
        context.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined});")
        context.add_cookies(cs)
        page = context.new_page()
        page.goto("https://www.xiaohongshu.com/explore", timeout=40000)
        page.wait_for_timeout(3000)

        # 用 Python 算好的签名头，在浏览器里 fetch
        hdrs = {
            "accept": "application/json, text/plain, */*",
            "x-s": sign["x-s"],
            "x-s-common": sign["x-s-common"],
            "x-t": sign["x-t"],
            "x-b3-traceid": sign["x-b3-traceid"],
            "x-xray-traceid": sign["x-xray-traceid"],
            "x-mns": "unload",
            "xy-direction": sign["xy-direction"],
        }
        js = """
        async (arg) => {
            const {url, hdrs} = arg;
            try {
                const r = await fetch(url, {headers: hdrs, credentials: 'include'});
                const t = await r.text();
                return {status: r.status, body: t.slice(0, 800)};
            } catch(e) { return {err: String(e).slice(0, 300)}; }
        }
        """
        resp = page.evaluate(js, {"url": full_url, "hdrs": hdrs})
        print("=== 浏览器内 fetch 结果 ===", flush=True)
        print("status:", resp.get("status"), flush=True)
        body = resp.get("body", "")
        print("body:", body, flush=True)

        if resp.get("status") == 200 and '"comments"' in body:
            d = json.loads(body).get("data", {})
            comments = d.get("comments", [])
            print(f"\n>>> 成功！拿到 {len(comments)} 条评论", flush=True)
            for c in comments[:5]:
                u = (c.get("user_info") or {}).get("nickname", "?")
                print(f"  [{u}] {(c.get('content') or '')[:50]}", flush=True)

        browser.close()


if __name__ == "__main__":
    main()