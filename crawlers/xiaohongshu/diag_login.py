# -*- coding: utf-8 -*-
"""诊断：attach 到已打开的联想浏览器，截图 + 打印登录检测依据"""
import sys, os, base64, json
sys.path.insert(0, r'I:\技能赛')
from playwright.sync_api import sync_playwright

PROFILE = r'I:\技能赛\.xhs-profile'
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        user_data_dir=PROFILE, headless=False,
        executable_path=r"C:\Program Files (x86)\Lenovo\SLBrowser\SLBrowser.exe",
        viewport={"width": 1366, "height": 900}, locale="zh-CN", user_agent=UA,
        args=["--disable-blink-features=AutomationControlled"],
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://www.xiaohongshu.com/explore", timeout=40000)
    page.wait_for_timeout(6000)

    cdp = ctx.new_cdp_session(page)
    cdp.send("Page.enable")
    res = cdp.send("Page.captureScreenshot", {"format": "png"})
    out = r"I:\技能赛\data\xhs_shots\_login_diag.png"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "wb").write(base64.b64decode(res["data"]))
    print("SHOT:", out)

    # 登录检测依据
    info = page.evaluate("""() => {
        const b = document.body ? document.body.innerText : '';
        return {
            url: location.href,
            title: document.title,
            text_len: b.length,
            has_qrcode_text: /扫码登录|手机号登录|微信登录/.test(b),
            has_avatar: !!document.querySelector('[class*=avatar],[class*=Avatar]'),
            has_login_btn: !!document.querySelector('[class*=login],[class*=Login]'),
            cookie_names: document.cookie.split(';').slice(0,15).map(s=>s.trim().split('=')[0]),
            head80: b.slice(0,120).replace(/\\n/g,' '),
        };
    }""")
    print(json.dumps(info, ensure_ascii=False, indent=2))
    ctx.close()
