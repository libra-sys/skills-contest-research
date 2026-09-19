# -*- coding: utf-8 -*-
"""B站搜索 + 评论爬虫 —— 手写 wbi 签名（无需登录）

用法：
    python -m crawlers.bilibili.bili_search --max 4 --comment 5
流程：首页拿 buvid cookie -> nav 拿 wbi keys -> 搜索视频 -> 逐视频采评论。
匿名可跑，但可能触发风控 412；留重试降级。
"""
import os
import sys
import time
import json
import hashlib
import urllib.parse
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from crawlers.common import keywords, storage  # noqa: E402
from crawlers.common.session import make_session  # noqa: E402

MIXIN_KEY_ENC_TAB = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
    33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40,
    61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11,
    36, 20, 34, 44, 52,
]

SEARCH_FIELDS = ["track", "keyword", "bvid", "title", "author", "play",
                 "danmaku", "pubdate", "description"]
COMMENT_FIELDS = ["bvid", "comment_id", "user", "content", "likes", "ctime"]


def get_mixin_key(orig):
    return "".join(orig[i] for i in MIXIN_KEY_ENC_TAB[:len(orig)])


def enc_wbi(params, img_key, sub_key):
    mixin_key = get_mixin_key(img_key + sub_key)
    p = dict(params)
    p["wts"] = int(time.time())
    p = dict(sorted(p.items()))
    query = urllib.parse.urlencode(p)
    query = "".join(ch for ch in query if ch not in "!'()*")
    w_rid = hashlib.md5((query + mixin_key).encode()).hexdigest()
    return f"{query}&w_rid={w_rid}"


class BiliCrawler:
    def __init__(self):
        self.sess = make_session()
        self.sess.headers.update({
            "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                           "AppleWebKit/537.36 (KHTML, like Gecko) "
                           "Chrome/124.0.0.0 Safari/537.36"),
            "Referer": "https://www.bilibili.com/",
        })
        self.img_key, self.sub_key = "0", "0"

    def warmup(self):
        """拿 buvid cookie 和 wbi keys"""
        try:
            self.sess.get("https://www.bilibili.com/", timeout=15)
        except Exception:
            pass
        r = self.sess.get("https://api.bilibili.com/x/web-interface/nav", timeout=15)
        if r.status_code == 200:
            data = r.json().get("data") or {}
            wbi = data.get("wbi_img") or {}
            if wbi.get("img_url") and wbi.get("sub_url"):
                self.img_key = wbi["img_url"].rsplit("/", 1)[1].split(".")[0]
                self.sub_key = wbi["sub_url"].rsplit("/", 1)[1].split(".")[0]
        return self.img_key != "0"

    def search(self, keyword, page_size=20):
        params = {"search_type": "video", "keyword": keyword,
                  "page": 1, "page_size": page_size}
        q = enc_wbi(params, self.img_key, self.sub_key)
        url = f"https://api.bilibili.com/x/web-interface/wbi/search/type?{q}"
        r = self.sess.get(url, timeout=20)
        if r.status_code != 200:
            return []
        j = r.json()
        if j.get("code") != 0:
            return []
        res = (j.get("data") or {}).get("result") or []
        return res

    def comments(self, oid, page_size=20, sort=2):
        # 老接口（不带 wbi）匿名可用，新 wbi 接口反而 -403
        url = f"https://api.bilibili.com/x/v2/reply?type=1&oid={oid}&sort={sort}&ps={page_size}"
        r = self.sess.get(url, timeout=20)
        if r.status_code != 200:
            return []
        j = r.json()
        if j.get("code") != 0:
            return []
        replies = ((j.get("data") or {}).get("replies")) or []
        return replies


def main(max_kw=None, comment_top=0):
    kws = keywords.all_cn_keywords()
    if max_kw:
        kws = kws[:max_kw]
    total_video = total_comment = 0
    for kw in kws:
        print(f"[bili] 搜索: {kw}", flush=True)
        try:
            # 每个关键词用全新 session（新 buvid）绕过搜索频率风控；空结果自动重试
            vids = []
            for attempt in range(3):
                c = BiliCrawler()
                c.warmup()
                time.sleep(1)
                vids = c.search(kw)
                if vids:
                    break
                time.sleep(3)
            rows_v = []
            for v in vids:
                rows_v.append({
                    "track": keywords.track_for_keyword(kw),
                    "keyword": kw,
                    "bvid": v.get("bvid", ""),
                    "title": (v.get("title") or "").replace("<em class=\"keyword\">", "").replace("</em>", "")[:120],
                    "author": v.get("author", ""),
                    "play": v.get("play", 0),
                    "danmaku": v.get("video_review", 0),
                    "pubdate": v.get("pubdate", 0),
                    "description": (v.get("description") or "")[:200],
                })
            storage.save_csv("bili", "videos", rows_v, SEARCH_FIELDS)
            total_video += len(rows_v)
            print(f"    -> 视频 {len(rows_v)} 条", flush=True)

            if comment_top:
                for v in vids[:comment_top]:
                    aid = v.get("aid")
                    bvid = v.get("bvid", "")
                    if not aid:
                        continue
                    # 评论接口同样受频率风控，逐视频用全新 session
                    cc = BiliCrawler()
                    cc.warmup()
                    time.sleep(1)
                    replies = cc.comments(aid)
                    rows_c = []
                    for rp in replies:
                        rows_c.append({
                            "bvid": bvid,
                            "comment_id": rp.get("rpid", ""),
                            "user": (rp.get("member") or {}).get("uname", ""),
                            "content": (rp.get("content") or {}).get("message", "")[:300],
                            "likes": rp.get("like", 0),
                            "ctime": rp.get("ctime", 0),
                        })
                    storage.save_csv("bili", "comments", rows_c, COMMENT_FIELDS)
                    total_comment += len(rows_c)
                    time.sleep(1.5)
            time.sleep(3)
        except Exception as e:
            print(f"    [!] 关键词 {kw} 异常，跳过：{e}", flush=True)
            continue
    print(f"[bili] 完成：视频 {total_video}，评论 {total_comment}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=None, help="限制关键词数量")
    ap.add_argument("--comment", type=int, default=0, help="每个关键词前 N 个视频采评论")
    args = ap.parse_args()
    main(args.max, args.comment)