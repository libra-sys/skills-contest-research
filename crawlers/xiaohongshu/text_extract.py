# -*- coding: utf-8 -*-
"""小红书帖子+评论文本提取（不截图，纯 CDP 文本提取，避免渲染卡死）。"""
import os, sys, json, time, random, argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
COOKIE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cookies.json")
OUT_ROOT = os.path.join(BASE, "data", "xhs_text")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

BROWSER_CHAIN = [
    {"name": "lenovo", "executable_path": r"C:\Program Files (x86)\Lenovo\SLBrowser\SLBrowser.exe"},
    {"name": "chrome", "channel": "chrome"},
    {"name": "bundled"},
]

STEALTH_JS = """() => {
    Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
    Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3]});
    window.chrome = {runtime: {}};
}"""

def extract_links(cdp):
    """从搜索结果页提取帖子链接。"""
    expr = """(() => {
        const links = [];
        document.querySelectorAll('a[href*="/explore/"]').forEach(a => {
            const href = a.getAttribute('href');
            const title = a.textContent.trim().substring(0, 80);
            if (href && href.includes('/explore/')) {
                const id = href.match(/explore\\/([a-z0-9]+)/);
                if (id) links.push({id: id[1], href: href, title: title});
            }
        });
        return links;
    })()"""
    res = cdp.send("Runtime.evaluate", {"expression": expr, "returnByValue": True})
    return res.get("result", {}).get("value", [])

def extract_post(cdp):
    """提取帖子正文 + 标题。"""
    expr = """(() => {
        const title = document.querySelector('h1.title, .note-content .title, [class*=title]');
        const content = document.querySelector('.note-content .desc, [class*=desc], .note-text');
        const likes = document.querySelector('[class*=like] [class*=count], [class*=engage]');
        const author = document.querySelector('[class*=author] [class*=name], [class*=user] [class*=name]');
        const time = document.querySelector('[class*=date], [class*=time]');
        return {
            title: title ? title.textContent.trim() : '',
            content: content ? content.textContent.trim() : '',
            likes: likes ? likes.textContent.trim() : '',
            author: author ? author.textContent.trim() : '',
            time: time ? time.textContent.trim() : '',
        };
    })()"""
    res = cdp.send("Runtime.evaluate", {"expression": expr, "returnByValue": True})
    return res.get("result", {}).get("value", {})

def extract_comments(cdp, max_scroll=5):
    """滚动到评论区并提取评论。"""
    all_comments = []
    for i in range(max_scroll):
        # 滚动加载更多评论
        cdp.send("Runtime.evaluate", {
            "expression": f"window.scrollBy(0, 800); document.querySelectorAll('[class*=comment-item], [class*=commentItem]').length",
            "returnByValue": True
        })
        time.sleep(1.5 + random.random())

        # 提取当前可见的评论
        expr = """(() => {
            const comments = [];
            document.querySelectorAll('[class*=comment-item], [class*=commentItem], .comment-container').forEach(el => {
                const author = el.querySelector('[class*=name], [class*=author], [class*=user-name]');
                const text = el.querySelector('[class*=text], [class*=content], [class*=comment-text]');
                const likes = el.querySelector('[class*=like-count], [class*=like]');
                if (text && text.textContent.trim()) {
                    comments.push({
                        author: author ? author.textContent.trim() : '匿名',
                        text: text.textContent.trim().substring(0, 200),
                        likes: likes ? likes.textContent.trim() : '0'
                    });
                }
            });
            return comments;
        })()"""
        res = cdp.send("Runtime.evaluate", {"expression": expr, "returnByValue": True})
        batch = res.get("result", {}).get("value", [])
        if batch:
            all_comments.extend(batch)
            print(f"    [评论] 第{i+1}轮: +{len(batch)} 条", flush=True)
        else:
            break

    # 去重
    seen = set()
    unique = []
    for c in all_comments:
        key = c["author"] + c["text"][:30]
        if key not in seen:
            seen.add(key)
            unique.append(c)
    return unique


def launch(p, headless=False):
    """启动浏览器（联想浏览器对 headless 支持不好，默认用有头模式）。"""
    for cfg in BROWSER_CHAIN:
        name = cfg["name"]
        lk = dict(headless=headless, args=["--disable-blink-features=AutomationControlled"])
        if cfg.get("executable_path"):
            lk["executable_path"] = cfg["executable_path"]
        elif cfg.get("channel"):
            lk["channel"] = cfg["channel"]
        try:
            browser = p.chromium.launch(**lk)
            print(f"  [browser] {name} 启动成功 (headless={headless})", flush=True)
        except Exception as e:
            print(f"  [browser] {name} 启动失败: {str(e)[:80]}", flush=True)
            continue
        ck = dict(viewport={"width": 1366, "height": 900}, locale="zh-CN", user_agent=UA)
        if os.path.exists(COOKIE_FILE):
            ck["storage_state"] = COOKIE_FILE
            print(f"  [login] 已加载 cookies", flush=True)
        ctx = browser.new_context(**ck)
        page = ctx.new_page()
        page.add_init_script(STEALTH_JS)
        cdp = ctx.new_cdp_session(page)
        cdp.send("Page.enable")
        cdp.send("Runtime.enable")
        return ctx, page, cdp, browser
    raise RuntimeError("所有浏览器启动失败")


def search_links(page, cdp, keyword):
    """搜索关键词，提取帖子链接。"""
    from urllib.parse import quote
    url = f"https://www.xiaohongshu.com/search_result?keyword={quote(keyword)}&source=web_explore_feed"
    print(f"  [search] {keyword}", flush=True)
    # 用 commit 模式：只要开始加载就继续，不等完整 DOM
    page.goto(url, timeout=60000, wait_until="commit")
    time.sleep(5)
    links = extract_links(cdp)
    print(f"  [links] 找到 {len(links)} 个帖子", flush=True)
    for l in links[:3]:
        print(f"    - {l['id']}: {l['title'][:50]}", flush=True)
    return links


def read_post(page, cdp, post_id):
    """打开帖子，提取正文 + 评论。"""
    url = f"https://www.xiaohongshu.com/explore/{post_id}"
    print(f"  [post] {url}", flush=True)

    for attempt in range(2):  # 最多重试 1 次
        page.goto(url, timeout=60000, wait_until="commit")
        time.sleep(6 + attempt * 3)

        # 检查是否被拦截
        blocked = cdp.send("Runtime.evaluate", {
            "expression": "document.body ? document.body.innerText.substring(0, 100) : ''",
            "returnByValue": True
        })
        body_text = blocked.get("result", {}).get("value", "")
        if "无法浏览" in body_text and attempt == 0:
            print(f"    [retry] 页面显示无法浏览，刷新重试...", flush=True)
            continue
        break

    post = extract_post(cdp)
    print(f"    [标题] {post.get('title', '?')[:60]}", flush=True)
    print(f"    [作者] {post.get('author', '?')}", flush=True)
    print(f"    [点赞] {post.get('likes', '?')}", flush=True)

    # 如果还是无法浏览，保存截图诊断
    if not post.get("title") or post.get("title") == "当前笔记暂时无法浏览":
        dbg_dir = os.path.join(OUT_ROOT, "_debug")
        os.makedirs(dbg_dir, exist_ok=True)
        try:
            import base64
            res = cdp.send("Page.captureScreenshot", {"format": "png"})
            with open(os.path.join(dbg_dir, f"{post_id}.png"), "wb") as f:
                f.write(base64.b64decode(res["data"]))
            print(f"    [debug] 截图已保存: _debug/{post_id}.png", flush=True)
        except Exception:
            pass

    comments = extract_comments(cdp)
    print(f"    [评论] 共 {len(comments)} 条", flush=True)

    return {
        "id": post_id,
        "url": url,
        **post,
        "comments": comments,
        "extracted_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def save_result(keyword, results):
    """保存提取结果。"""
    tag = keyword.replace("/", "_").replace("\\", "_").replace(":", "_")
    out_dir = os.path.join(OUT_ROOT, tag)
    os.makedirs(out_dir, exist_ok=True)
    out_file = os.path.join(out_dir, "posts.json")
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"  [save] {out_file}", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["search", "note", "batch"])
    parser.add_argument("target", help="关键词（search/batch）或帖子ID（note）")
    parser.add_argument("--max-posts", type=int, default=5, help="搜索后最多提取多少个帖子")
    parser.add_argument("--headless", action="store_true", default=False, help="无头模式")
    args = parser.parse_args()

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        ctx, page, cdp, browser = launch(p, headless=args.headless)

        if args.mode == "note":
            result = read_post(page, cdp, args.target)
            save_result("note", [result])
        elif args.mode == "batch":
            keywords = [k.strip() for k in args.target.split(",") if k.strip()]
            for kw in keywords:
                links = search_links(page, cdp, kw)
                results = []
                for l in links[:args.max_posts]:
                    try:
                        result = read_post(page, cdp, l["id"])
                        results.append(result)
                        time.sleep(2 + random.random())
                    except Exception as e:
                        print(f"    [err] {l['id']}: {str(e)[:60]}", flush=True)
                save_result(kw, results)
        else:
            links = search_links(page, cdp, args.target)
            results = []
            for l in links[:args.max_posts]:
                try:
                    result = read_post(page, cdp, l["id"])
                    results.append(result)
                    time.sleep(2 + random.random())
                except Exception as e:
                    print(f"    [err] {l['id']}: {str(e)[:60]}", flush=True)
            save_result(args.target, results)

        browser.close()


if __name__ == "__main__":
    main()
