# -*- coding: utf-8 -*-
"""小红书登录助手 —— 扫码登录后自动保存 cookie 到 cookies.json

用法（在 I:\技能赛 目录下）：
    python crawlers/xiaohongshu/login_helper.py

检测方式：监听 user/me 接口，只有返回真实昵称才判定登录成功
（避免误判——小红书未登录也会种占位 web_session cookie）
"""
import os
import time

from playwright.sync_api import sync_playwright

HEREND = os.path.dirname(os.path.abspath(__file__))
COOKIE_FILE = os.path.join(HEREND, "cookies.json")

HOME = "https://www.xiaohongshu.com"


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = browser.new_context(
            viewport={"width": 1280, "height": 800},
            locale="zh-CN",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()

        state = {"nickname": None}

        def on_resp(resp):
            if "user/me" in resp.url and state["nickname"] is None:
                try:
                    data = resp.json()
                    d = data.get("data") or {}
                    nick = d.get("nickname")
                    if data.get("success") and nick:
                        state["nickname"] = nick
                except Exception:
                    pass

        page.on("response", on_resp)
        page.goto(HOME + "/explore", timeout=40000)

        print("=" * 50, flush=True)
        print("请在弹出的浏览器里【扫码或用手机号】登录小红书", flush=True)
        print("登录成功后会自动检测并保存（看到绿色提示再关）", flush=True)
        print("=" * 50, flush=True)

        for i in range(200):  # 最多约 10 分钟
            time.sleep(3)
            if state["nickname"]:
                break
            if i > 0 and i % 6 == 0:
                print(f"    等待登录中...（{i * 3} 秒）", flush=True)
                try:
                    page.reload(timeout=20000)
                except Exception:
                    pass

        if state["nickname"]:
            context.storage_state(path=COOKIE_FILE)
            print(f"\n✅ 登录成功（昵称：{state['nickname']}），cookie 已保存到：{COOKIE_FILE}", flush=True)
        else:
            print("\n⚠️ 超时未检测到登录，请重新运行本脚本并完成扫码。", flush=True)

        browser.close()


if __name__ == "__main__":
    main()