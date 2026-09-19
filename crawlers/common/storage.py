# -*- coding: utf-8 -*-
"""统一数据落盘：CSV（追加去重）+ JSONL（原始）"""
import csv
import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"


def _ensure(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def save_csv(platform, table, rows, keys):
    """rows: list[dict]; keys: 字段顺序清单。存在则去重追加。"""
    path = _ensure(DATA_DIR / platform / f"{table}.csv")
    existing = set()
    if path.exists():
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                existing.add(json.dumps(r, ensure_ascii=False, sort_keys=True))
    written = 0
    with open(path, "a", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        if not path.stat().st_size:
            w.writeheader()
        for r in rows:
            sig = json.dumps(r, ensure_ascii=False, sort_keys=True)
            if sig in existing:
                continue
            w.writerow(r)
            existing.add(sig)
            written += 1
    return written


def save_jsonl(platform, table, rows):
    """每行一条 JSON，直接追加（保留原始结构，供后续分析）"""
    path = _ensure(DATA_DIR / platform / f"{table}.jsonl")
    with open(path, "a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return len(rows)