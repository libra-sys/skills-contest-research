# -*- coding: utf-8 -*-
"""论文语料爬虫 —— OpenAlex API（免费、无 key、JSON、限流温和）

用法：
    python -m crawlers.papers.papers --limit 20
字段：title / publication_year / cited_by_count / doi / authors / venue
"""
import os
import sys
import time
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from crawlers.common import keywords, storage  # noqa: E402
from crawlers.common.session import get_with_ua  # noqa: E402

API = "https://api.openalex.org/works"

FIELDS_CSV = ["track", "keyword", "title", "venue", "year", "citationCount",
              "url", "authors"]


def search_papers(kw, limit=20):
    params = {
        "filter": f"title.search:{kw}",  # 标题精准匹配，避免全文搜索误命中无关论文
        "sort": "cited_by_count:desc",
        "per-page": limit,
        "mailto": "research@example.com",
    }
    r = get_with_ua(API, params=params, timeout=25)
    if r.status_code != 200:
        print(f"    [?] HTTP {r.status_code}: {r.text[:120]}", flush=True)
        return []
    data = r.json()
    return data.get("results", []) or []


def row_from(w, kw):
    authors = ", ".join(
        (a.get("author") or {}).get("display_name", "")
        for a in (w.get("authorships") or [])[:6]
    )
    venue = (((w.get("primary_location") or {}).get("source")) or {}).get("display_name", "")
    doi = w.get("doi") or ""
    return {
        "track": keywords.track_for_keyword(kw),
        "keyword": kw,
        "title": (w.get("title") or w.get("display_name") or "")[:200],
        "venue": venue[:80],
        "year": w.get("publication_year"),
        "citationCount": w.get("cited_by_count", 0) or 0,
        "url": doi or w.get("id", ""),
        "authors": authors[:160],
    }


def main(limit=20, max_kw=None):
    kws = keywords.all_en_keywords()
    if max_kw:
        kws = kws[:max_kw]
    total = 0
    for kw in kws:
        print(f"[papers] 检索: {kw}", flush=True)
        items = search_papers(kw, limit)
        rows = [row_from(it, kw) for it in items]
        n = storage.save_csv("papers", "papers", rows, FIELDS_CSV)
        storage.save_jsonl("papers", "papers_raw", rows)
        total += n
        print(f"    -> 新增 {n} 条（返回 {len(items)}）", flush=True)
        time.sleep(1)
    print(f"[papers] 完成，累计 {total} 条")
    return total


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--max", type=int, default=None, help="限制关键词数量")
    args = ap.parse_args()
    main(args.limit, args.max)