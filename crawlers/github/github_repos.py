# -*- coding: utf-8 -*-
"""GitHub 同类项目搜索爬虫 —— 官方 search/repositories API

用法：
    python -m crawlers.github.github_repos      # 有 token 走 env GITHUB_TOKEN
    python -m crawlers.github.github_repos --per-page 30 --max 20
无 token：search 限额 10 次/分钟；有 token：30 次/分钟。
"""
import os
import sys
import time
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from crawlers.common import keywords, storage  # noqa: E402
from crawlers.common.session import get_with_ua  # noqa: E402

API = "https://api.github.com/search/repositories"
TOKEN = os.environ.get("GITHUB_TOKEN", "")

FIELDS = ["track", "keyword", "full_name", "html_url", "description",
          "stars", "forks", "language", "topics", "license", "updated_at"]


def search_repos(kw, per_page=30):
    params = {
        "q": kw,
        "sort": "stars",
        "order": "desc",
        "per_page": per_page,
    }
    headers = {"Accept": "application/vnd.github+json"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    r = get_with_ua(API, params=params, headers=headers, timeout=20)
    if r.status_code == 403 and not TOKEN:
        print("  [!] 403 可能触发未认证限额，考虑设 GITHUB_TOKEN")
        return []
    r.raise_for_status()
    data = r.json()
    return data.get("items", []) or []


def row_from(item, kw):
    desc = (item.get("description") or "")[:160]
    topics = ",".join(item.get("topics") or [])[:200]
    lic = (item.get("license") or {}).get("spdx_id") or ""
    return {
        "track": keywords.track_for_keyword(kw),
        "keyword": kw,
        "full_name": item.get("full_name", ""),
        "html_url": item.get("html_url", ""),
        "description": desc,
        "stars": item.get("stargazers_count", 0),
        "forks": item.get("forks_count", 0),
        "language": item.get("language", ""),
        "topics": topics,
        "license": lic,
        "updated_at": (item.get("updated_at") or "")[:10],
    }


def main(per_page=30, limit=None):
    kws = keywords.all_en_keywords()
    if limit:
        kws = kws[:limit]
    total = 0
    for kw in kws:
        print(f"[github] 搜索关键词: {kw}")
        items = search_repos(kw, per_page=per_page)
        rows = [row_from(it, kw) for it in items]
        n = storage.save_csv("github", "repos", rows, FIELDS)
        total += n
        print(f"    -> 新增 {n} 条（返回 {len(items)} 条）")
        time.sleep(7)  # 无 token 10/min 阈值以下，留冗余
    print(f"[github] 完成，累计新增 {total} 条")
    return total


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-page", type=int, default=30)
    ap.add_argument("--max", type=int, default=None, help="限制关键词数量")
    args = ap.parse_args()
    main(args.per_page, args.max)