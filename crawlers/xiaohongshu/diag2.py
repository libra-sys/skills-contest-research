# -*- coding: utf-8 -*-
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
COOKIE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cookies.json")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
from playwright.sync_api import sync_playwright

print("[1] launching browser...", flush=True)
with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=r"C:\Program Files (x86)\Lenovo\SLBrowser\SLBrowser.exe",
        headless=False,
        args=["--disable-blink-features=AutomationControlled"],
    )
    print("[2] browser launched, creating context...", flush=True)
    ctx = browser.new_context(
        viewport={"width": 1366, "height": 900},
        locale="zh-CN",
        user_agent=UA,
        storage_state=COOKIE_FILE,
    )
    print(f"[3] context created, cookies={len(ctx.cookies())}", flush=True)
    page = ctx.new_page()
    print("[4] navigating to explore...", flush=True)
    page.goto("https://www.xiaohongshu.com/explore", timeout=20000, wait_until="domcontentloaded")
    print(f"[5] navigated, url={page.url}", flush=True)
    page.wait_for_timeout(3000)
    print("[6] checking body...", flush=True)
    body = page.evaluate("() => document.body.innerText.substring(0, 300)")
    print(f"[7] body: {body[:200]}", flush=True)
    need = page.evaluate(r"""() => {
        const b = document.body ? document.body.innerText : '';
        return /扫码登录|手机号登录|微信登录/.test(b) && b.length < 2000;
    }""")
    print(f"[8] need_login={need}", flush=True)
    browser.close()
    print("[9] done", flush=True)
