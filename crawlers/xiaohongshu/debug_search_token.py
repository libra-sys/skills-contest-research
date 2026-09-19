# -*- coding: utf-8 -*-
"""测试：搜索页监听 XHR，捕获 search 接口 JSON，看笔记是否带 xsec_token 字段"""
import os
import sys
import json
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from playwright.sync_api import sync_playwright

COOKIE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cookies.json")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")


def main():
    cookies = json.load(open(COOKIE_FILE, encoding="utf-8"))
    cs = cookies.get("cookies", cookies) if isinstance(cookies, dict) else cookies

    captured = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False,
                                    args=["--disable-blink-features=AutomationControlled"])
        context = browser.new_context(viewport={"width": 1366, "height": 900}, locale="zh-CN", user_agent=UA)
        context.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined});")
        context.add_cookies(cs)
        page = context.new_page()

        def on_response(resp):
            url = resp.url
            if "search" in url and "api/sns" in url:
                try:
                    ct = resp.headers.get("content-type", "")
                    if "json" in ct:
                        body = resp.json()
                        captured.append({"url": url[:120], "body": body})
                except Exception:
                    pass

        page.on("response", on_response)
        page.goto("https://www.xiaohongshu.com/search_result?keyword=云计算运维", timeout=40000)
        page.wait_for_timeout(5000)
        for _ in range(3):
            page.mouse.wheel(0, 4000)
            page.wait_for_timeout(1500)

        print(f"捕获到 {len(captured)} 个 search 相关接口", flush=True)
        for cap in captured[:5]:
            url = cap["url"]
            body = cap["body"]
            data = body.get("data") or {}
            items = data.get("items") or data.get("notes") or []
            print(f"\n=== {url}", flush=True)
            print(f"  顶层 keys: {list(body.keys())}", flush=True)
            print(f"  data keys: {list(data.keys()) if isinstance(data, dict) else type(data)}", flush=True)
            if items:
                first = items[0]
                print(f"  第一条 note 的字段: {list(first.keys())}", flush=True)
                print(f"    id: {first.get('id') or first.get('note_id')}", flush=True)
                print(f"    xsec_token: {first.get('xsec_token')!r}", flush=True)
                # 打印含 token 的字段
                for k in first:
                    if "token" in k.lower() or "xsec" in k.lower():
                        print(f"    [{k}] = {first.get(k)!r}", flush=True)

        browser.close()


if __name__ == "__main__":
    main()