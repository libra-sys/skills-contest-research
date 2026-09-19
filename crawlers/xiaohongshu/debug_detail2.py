# -*- coding: utf-8 -*-
"""测试：新cookie + 真浏览器打开详情页，是否还 300031；并尝试浏览器内 fetch 评论接口"""
import os
import sys
import json
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from playwright.sync_api import sync_playwright

COOKIE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cookies.json")
NOTE_ID = "694d04bc000000001e036438"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")


def main():
    cookies = json.load(open(COOKIE_FILE, encoding="utf-8"))
    cs = cookies.get("cookies", cookies) if isinstance(cookies, dict) else cookies

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False,
                                    args=["--disable-blink-features=AutomationControlled"])
        context = browser.new_context(viewport={"width": 1366, "height": 900}, locale="zh-CN", user_agent=UA)
        context.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined});")
        context.add_cookies(cs)
        page = context.new_page()

        # 1. 先访问首页建立会话
        page.goto("https://www.xiaohongshu.com/explore", timeout=40000)
        page.wait_for_timeout(3000)

        # 2. 打开详情页
        page.goto(f"https://www.xiaohongshu.com/explore/{NOTE_ID}", timeout=40000)
        page.wait_for_timeout(4000)
        print("详情页 title:", page.title(), flush=True)
        print("详情页 url:", page.url[:160], flush=True)
        if "404" in page.url or "页面不见了" in page.title():
            print(">>> 详情页仍 300031", flush=True)

            # 3. 详情页不通，改在首页内用 fetch 调评论接口
            print("=== 尝试浏览器内 fetch 评论接口 ===", flush=True)
            page.goto("https://www.xiaohongshu.com/explore", timeout=40000)
            page.wait_for_timeout(3000)
            resp = page.evaluate("""async () => {
                const url = 'https://edith.xiaohongshu.com/api/sns/web/v2/comment/page?note_id=NID&cursor=&top_comment_id=&image_scenes=jpg,webp,avif&xsec_token=';
                try {
                    const r = await fetch(url, {headers: {'accept':'application/json, text/plain, */*'}, credentials:'include'});
                    const t = await r.text();
                    return {status: r.status, body: t.slice(0,300)};
                } catch(e) { return {err: String(e).slice(0,200)}; }
            }""".replace("NID", NOTE_ID))
            print("fetch 结果:", json.dumps(resp, ensure_ascii=False), flush=True)
        else:
            print(">>> 详情页已恢复！可用 DOM 解析评论", flush=True)
            for _ in range(10):
                page.mouse.wheel(0, 5000)
                page.wait_for_timeout(1000)
            for sel in [".comment-item", ".parent-comment", ".comments-container", "[class*=comment]", ".note-text"]:
                print(f"  {sel} -> {page.locator(sel).count()}", flush=True)

        browser.close()


if __name__ == "__main__":
    main()