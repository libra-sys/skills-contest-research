# -*- coding: utf-8 -*-
"""诊断 storage_state 注入后的实际页面状态。"""
import os, sys, json, base64, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
COOKIE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cookies.json")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=r"C:\Program Files (x86)\Lenovo\SLBrowser\SLBrowser.exe",
        headless=False,
        args=["--disable-blink-features=AutomationControlled"],
    )
    ctx = browser.new_context(
        viewport={"width": 1366, "height": 900},
        locale="zh-CN",
        user_agent=UA,
        storage_state=COOKIE_FILE,
    )
    page = ctx.new_page()
    print("[1] 检查 localStorage keys:")
    try:
        page.goto("https://www.xiaohongshu.com/explore", timeout=30000)
        page.wait_for_timeout(5000)
    except Exception as e:
        print(f"  goto err: {e}")
    try:
        ls = page.evaluate("() => Object.keys(localStorage)")
        print(f"  localStorage keys: {ls}")
        cookies = page.context.cookies()
        print(f"  cookies count: {len(cookies)}")
        for c in cookies[:5]:
            print(f"    {c.get('name')}={str(c.get('value'))[:20]}...")
    except Exception as e:
        print(f"  eval err: {e}")
    try:
        body = page.evaluate("() => document.body.innerText.substring(0, 500)")
        print(f"\n[2] body text (500 chars):\n{body}")
        has_login = page.evaluate(r"""() => {
            const b = document.body ? document.body.innerText : '';
            return /扫码登录|手机号登录|微信登录/.test(b) && b.length < 2000;
        }""")
        print(f"\n[3] need_login={has_login}")
    except Exception as e:
        print(f"  body err: {e}")
    try:
        url = page.url
        print(f"\n[4] current URL: {url}")
    except Exception as e:
        print(f"  url err: {e}")
    try:
        import os
        shot_path = os.path.join(BASE, "data", "xhs_shots", "_diag.png")
        os.makedirs(os.path.dirname(shot_path), exist_ok=True)
        cdp = ctx.new_cdp_session(page)
        cdp.send("Page.enable")
        result = cdp.send("Page.captureScreenshot", {"format": "png"})
        with open(shot_path, "wb") as f:
            f.write(base64.b64decode(result["data"]))
        print(f"\n[5] screenshot saved: {shot_path}")
    except Exception as e:
        print(f"  shot err: {e}")
    browser.close()
