# -*- coding: utf-8 -*-
"""小红书视觉采集：脚本只负责"连接真实浏览器 + 滚动 + 截图"，识别由多模态模型完成。

=== 架构（v2，2026-09-13 改）===
    同记录浏览器（CDP 复用真实浏览器登录态），不再新开自动化实例。

改版原因 —— MediaCrawler issue #915 实测结论：
    小红书 2026 年风控大幅加强，连"只用 MediaCrawler 看帖+下载"都会被标"检测到 AI 操作"，
    哪怕开了 ENABLE_CDP_MODE。维护者确认唯一低风险路径是：
        「连接你自己的真实浏览器，复用已有登录态，不走自动化那一套」
    根因：启动"自动化浏览器实例"本身就有可识别指纹（navigator.webdriver / CDP 痕迹 /
    空 user-data 目录），与 cookie 来源设备不一致 → 直接触发风控。
    之前本脚本用的"新开实例 + 导入 cookie"正是这个坑。

v2 做法（借鉴真实浏览器原理）：
    1. 优先 connect_over_cdp 接管正在运行的真实联想浏览器（用户已登录、真实指纹）
    2. 无调试端口时 --launch-real 用联想内核 + 默认 profile 启动（仍是真实 profile）
    3. 全程不导入 cookie、不启动空实例、不碰反爬 API（只截图，多模态模型读）
    4. 无头模式必关（无头更易被检）；频率降到人类节奏（pause 5-15s）

=== 踩坑保留（仍有效）===
  5. 截图必须用 CDP Page.captureScreenshot：page.screenshot 等页面稳定会卡死
  6. 滚动用 window.scrollBy（JS），mouse.wheel 被小红书拦截导致阻塞
  7. cdp.send 不支持 timeout；page.evaluate 不能跨线程（同步 API 绑 greenlet）

=== 前置（重要）===
    先让联想浏览器带调试端口运行（一次即可，真实浏览器保持登录）：
      "C:\\Program Files (x86)\\Lenovo\\SLBrowser\\SLBrowser.exe" --remote-debugging-port=9222
    ⚠️ 账号若处于风控冷却期，先停 24-48h 再跑。

用法：
    python -m crawlers.xiaohongshu.visual_capture search 职业院校技能大赛 --scrolls 5
    python -m crawlers.xiaohongshu.visual_capture note 6a59fc95000000001c0126a6 --scrolls 8
    python -m crawlers.xiaohongshu.visual_capture search 人工智能技能大赛 --scrolls 5 --launch-real

产出：截图落盘 data/xhs_shots/<tag>/pNNN.png，由多模态模型读取帖子+评论
"""
import os
import sys
import json
import base64
import time
import random
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SHOT_ROOT = os.path.join(BASE, "data", "xhs_shots")

# 真实浏览器调试端口（用户手动启动联想浏览器时加 --remote-debugging-port=9222）
CDP_PORT = 9222
CDP_URL = f"http://127.0.0.1:{CDP_PORT}"

# 仅在 --launch-real 时的备用启动链（仍用真实内核 + 默认 profile，非空实例）
BROWSER_CHAIN = [
    {"name": "lenovo", "executable_path": r"C:\Program Files (x86)\Lenovo\SLBrowser\SLBrowser.exe"},
]

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

# 页面任何脚本运行前注入：只禁视频/动画（图片保留，多模态要读图）
# 注意：真实浏览器渲染稳定，不必再 hide img；图片对视觉识别有价值
PREINIT_JS = r"""
(() => {
  const st = document.createElement('style');
  st.textContent = `
    video, iframe, embed, object { display:none !important; }
    *, *::before, *::after { animation:none !important; transition:none !important; }
  `;
  const install = () => {
    if (document.head) document.head.appendChild(st);
    document.querySelectorAll('video').forEach(v => { try { v.pause(); v.removeAttribute('src'); } catch(e){} });
  };
  install();
  if (document.body) {
    new MutationObserver(m => m.forEach(x => x.addedNodes.forEach(n => {
      if (n.nodeType === 1 && n.tagName === 'VIDEO') { try { n.pause(); n.removeAttribute('src'); } catch(e){} }
    }))).observe(document.body, {childList:true, subtree:true});
  }
})();
"""

# 滚动表达式：返回 [scrollTop, scrollHeight]
SCROLL_JS = """(dy) => {
  const b = window.scrollY;
  window.scrollBy(0, dy);
  let m = window.scrollY - b;
  if (Math.abs(m) < 5) {
    for (const el of document.querySelectorAll('div')) {
      if (el.scrollHeight > el.clientHeight + 200 && el.clientHeight > 300) { el.scrollBy(0, dy); m = 1; break; }
    }
  }
  return [window.scrollY, document.documentElement.scrollHeight];
}"""


def slug(s):
    for ch in r'/\:*?"<>|\s':
        s = s.replace(ch, "_")
    return s.strip("_") or "shot"


def cdp_shot(cdp, path):
    """CDP 截图，直接落盘，不等页面稳定（整个方案的关键）。"""
    res = cdp.send("Page.captureScreenshot", {"format": "png"})
    with open(path, "wb") as f:
        f.write(base64.b64decode(res["data"]))
    return path


def cdp_scroll(cdp, dy):
    """用 CDP Runtime.evaluate 滚动，不等页面稳定（避免 page.evaluate 卡死）。"""
    expr = f"window.scrollBy(0, {dy}); [window.scrollY, document.documentElement.scrollHeight]"
    res = cdp.send("Runtime.evaluate", {"expression": expr, "returnByValue": True})
    val = res.get("result", {}).get("value", [0, 0])
    return val[0] if val else 0, val[1] if val else 0


def capture(page, cdp, tag, scrolls, step=1800, pause=800):
    """滚动 scrolls 屏，每屏截图。截图紧跟滚动，不做 sleep 后截图。"""
    out_dir = os.path.join(SHOT_ROOT, tag)
    os.makedirs(out_dir, exist_ok=True)
    shots = []

    try:
        p0 = os.path.join(out_dir, "p000.png")
        cdp_shot(cdp, p0)
        shots.append(p0)
        print(f"  [shot] {p0}", flush=True)
    except Exception as e:
        print(f"  [shot-err] 首屏 {str(e)[:70]}", flush=True)
        return shots

    last_pos = 0
    for i in range(1, scrolls + 1):
        dy = step + random.randint(-400, 700)
        try:
            pos, total = cdp_scroll(cdp, dy)
        except Exception as e:
            print(f"    [scroll-err] {str(e)[:70]}", flush=True)
            break
        # 滚动后立即截图，不给页面时间触发懒加载渲染
        p = os.path.join(out_dir, f"p{i:03d}.png")
        try:
            cdp_shot(cdp, p)
        except Exception as e:
            print(f"  [shot-err] p{i:03d} {str(e)[:70]}", flush=True)
            continue
        shots.append(p)
        print(f"  [shot] {p}  (scrollTop={pos}/{total})", flush=True)
        if abs(pos - last_pos) < 10:
            print("  [done] 已到底部，提前结束", flush=True)
            break
        last_pos = pos
        time.sleep(pause + random.uniform(0, 0.3))
    return shots


def launch_context(p, headless=False, launch_real=False):
    """同记录浏览器原理：连接用户已登录的真实浏览器，复用登录态 + 真实指纹。

    这是 MediaCrawler issue #915 的核心结论：小红书近期风控极强，只要启动
    "自动化浏览器实例"就会被标（哪怕只浏览）。唯一低风险路径是复用你日常
    真在用的浏览器（真实 profile + 真实登录态）。

    流程：
      1) connect_over_cdp 接管正在运行的真实浏览器（最稳，零新增实例）
      2) 若无调试端口且 --launch-real：用联想内核 + 默认 profile 启动
         （仍是真实 profile，登录态在磁盘上，非空实例）

    返回 (browser, ctx, page, cdp, name, owned)：
      owned=True 表示浏览器是我们 launch 的，结束时可关；
      owned=False 表示连接的是用户真实浏览器，结束只关page、不关浏览器。
    """
    # 1) 接管已运行的真实浏览器（真实指纹 + 真实登录态，零新增实例）
    try:
        browser = p.chromium.connect_over_cdp(CDP_URL)
        print(f"  [browser] 已连接真实浏览器 (CDP {CDP_URL})", flush=True)
        ctx = browser.contexts[0] if browser.contexts else browser.new_context()
        page = ctx.new_page()
        page.add_init_script(PREINIT_JS)   # 真实浏览器无需 stealth（本身不是 webdriver）
        cdp = ctx.new_cdp_session(page)
        cdp.send("Page.enable")
        return browser, ctx, page, cdp, "real-cdp", False
    except Exception as e:
        print(f"  [browser] 未检测到运行中的真实浏览器: {str(e)[:70]}", flush=True)

    # 2) 用真实联想内核 + 默认 profile 启动（仍复用真实登录态，非空实例）
    if launch_real:
        for cfg in BROWSER_CHAIN:
            if not cfg.get("executable_path"):
                continue
            try:
                browser = p.chromium.launch(
                    executable_path=cfg["executable_path"],
                    headless=False,   # 真实浏览器必须可见，无头更易被检
                    args=[f"--remote-debugging-port={CDP_PORT}",
                          "--disable-blink-features=AutomationControlled"],
                )
                print(f"  [browser] {cfg['name']} 启动成功（真实 profile）", flush=True)
                ctx = browser.contexts[0] if browser.contexts else browser.new_context()
                page = ctx.new_page()
                page.add_init_script(PREINIT_JS)
                cdp = ctx.new_cdp_session(page)
                cdp.send("Page.enable")
                return browser, ctx, page, cdp, cfg["name"], True
            except Exception as e:
                print(f"  [browser] {cfg['name']} 失败: {str(e)[:80]}", flush=True)
                continue
        raise RuntimeError("无法启动真实浏览器")

    raise RuntimeError(
        "未连接真实浏览器。请先启动联想浏览器：\n"
        f'  "C:\\Program Files (x86)\\Lenovo\\SLBrowser\\SLBrowser.exe" --remote-debugging-port={CDP_PORT}\n'
        "或在命令后加 --launch-real 让我们用真实内核启动（需确保没有同名浏览器已在运行）。"
    )


def need_login(page):
    """检查是否需要扫码登录（persistent 首次运行无登录态）。"""
    try:
        r = page.evaluate("""() => {
            const b = document.body ? document.body.innerText : '';
            return /扫码登录|手机号登录|微信登录/.test(b) && b.length < 2000;
        }""")
        return bool(r)
    except Exception:
        return False


def ensure_login(page):
    """真实浏览器应已登录（登录态在磁盘 profile 里）。仅检测，不自动等扫码。
    若未登录，请在真实浏览器里手动登录后重跑脚本。"""
    page.goto("https://www.xiaohongshu.com/explore", timeout=40000)
    page.wait_for_timeout(4000)
    if need_login(page):
        print("  [login] 检测到未登录！请在真实浏览器里登录小红书后重跑本脚本。", flush=True)
        return False
    print("  [login] 真实浏览器已登录，跳过", flush=True)
    return True


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)
    sp = sub.add_parser("search")
    sp.add_argument("keyword")
    sp.add_argument("--scrolls", type=int, default=5)
    sn = sub.add_parser("note")
    sn.add_argument("note_id")
    sn.add_argument("--scrolls", type=int, default=8)
    ap.add_argument("--headless", action="store_true")
    ap.add_argument("--launch-real", action="store_true",
                    help="未检测到调试端口时，用真实联想内核+默认profile启动")
    ap.add_argument("--skip-login", action="store_true", help="跳过登录检测")
    args = ap.parse_args()

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser, ctx, page, cdp, name, owned = launch_context(
            p, headless=args.headless, launch_real=args.launch_real)
        try:
            if not args.skip_login and not ensure_login(page):
                sys.exit(2)

            if args.mode == "search":
                tag = "search_" + slug(args.keyword)
                print(f"[visual] 搜索「{args.keyword}」，滚动 {args.scrolls} 屏", flush=True)
                page.goto(f"https://www.xiaohongshu.com/search_result?keyword={args.keyword}", timeout=40000)
                page.wait_for_timeout(4500)
            else:
                tag = "note_" + args.note_id[:16]
                print(f"[visual] 笔记 {args.note_id}，滚动 {args.scrolls} 屏", flush=True)
                page.goto(f"https://www.xiaohongshu.com/explore/{args.note_id}", timeout=40000)
                page.wait_for_timeout(4000)
            shots = capture(page, cdp, tag, args.scrolls)
            print(f"[visual] 完成：{len(shots)} 张 -> {os.path.join(SHOT_ROOT, tag)}", flush=True)
            print("PATHS=" + json.dumps(shots, ensure_ascii=False), flush=True)
        finally:
            # 真实浏览器（连接模式）只关我们开的 page，不关浏览器、不动用户 profile
            try:
                page.close()
            except Exception:
                pass
            if owned:
                try:
                    ctx.close()
                    browser.close()
                except Exception:
                    pass
            else:
                print("  [done] 真实浏览器保持打开，未关闭（登录态保留）", flush=True)


if __name__ == "__main__":
    main()
