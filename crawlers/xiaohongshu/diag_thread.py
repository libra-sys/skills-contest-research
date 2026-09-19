# -*- coding: utf-8 -*-
"""诊断：小红书页面主线程是否被阻塞，以及 CDP 各命令的响应情况"""
import os, sys, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from playwright.sync_api import sync_playwright
from crawlers.xiaohongshu import visual_capture as vc

cookies = vc.load_cookies()
with sync_playwright() as p:
    b = p.chromium.launch(headless=False, args=["--disable-blink-features=AutomationControlled"])
    ctx = b.new_context(viewport={"width":1366,"height":900}, locale="zh-CN", user_agent=vc.UA)
    ctx.add_init_script(vc.PREINIT_JS)
    ctx.add_init_script(vc.STEALTH_JS)
    ctx.add_cookies(cookies)
    page = ctx.new_page()
    cdp = ctx.new_cdp_session(page)
    cdp.send("Page.enable")
    cdp.send("Network.enable")
    cdp.send("Network.setBlockedURLs", {"urls": ["*xhscdn.com/*","*xhscdn.net/*","*/video/*","*/*.mp4*"]})

    page.goto("https://www.xiaohongshu.com/search_result?keyword=职业院校技能大赛", timeout=40000)
    page.wait_for_timeout(5000)

    def try_cdp(label, timeout_msg=8):
        t0 = time.time()
        try:
            r = cdp.send(label.split("|")[0], json.loads(label.split("|")[1]) if "|" in label else {}, timeout=timeout_msg*1000)
            print(f"[OK]   {label[:40]:42s} {time.time()-t0:.2f}s  {str(r)[:70]}")
            return r
        except Exception as e:
            print(f"[FAIL] {label[:40]:42s} {time.time()-t0:.2f}s  {str(e)[:90]}")
            return None

    print("\n=== 1. CDP 截图（不依赖主线程）===")
    try_cdp("Page.captureScreenshot|{\"format\":\"png\"}", 10)

    print("\n=== 2. CDP Runtime.evaluate 简单表达式 ===")
    try_cdp("Runtime.evaluate|{\"expression\":\"1+1\",\"returnByValue\":true}", 10)

    print("\n=== 3. CDP Runtime.evaluate 读取页面状态 ===")
    try_cdp("Runtime.evaluate|{\"expression\":\"document.querySelectorAll('section.note-item').length\",\"returnByValue\":true}", 10)

    print("\n=== 4. CDP Runtime.evaluate 滚动 ===")
    try_cdp("Runtime.evaluate|{\"expression\":\"window.scrollBy(0,1500); window.scrollY\",\"returnByValue\":true}", 10)

    print("\n=== 5. 滚动后再次 evaluate ===")
    time.sleep(2)
    try_cdp("Runtime.evaluate|{\"expression\":\"document.querySelectorAll('section.note-item').length\",\"returnByValue\":true}", 10)

    print("\n=== 6. 页面 JS 定时器/循环检测 ===")
    try_cdp("Runtime.evaluate|{\"expression\":\"({videos:document.querySelectorAll('video').length,imgs:document.querySelectorAll('img').length,nodes:document.querySelectorAll('*').length})\",\"returnByValue\":true}", 10)

    b.close()
    p.stop()
