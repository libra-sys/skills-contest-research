# -*- coding: utf-8 -*-
"""汇总四平台采集结果 -> 生成归纳文档 docs/三赛道项目资料归纳.md

用法：python crawlers/build_summary.py
"""
import os
import csv
from collections import Counter, defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
DOC = os.path.join(BASE, "docs", "三赛道项目资料归纳.md")

TRACKS = ["G27_新一代信息技术", "G42_人工智能", "G26_电子电器与集成电路", "通用大赛", "通用"]
TRACK_TITLE = {
    "G27_新一代信息技术": "G27 新一代信息技术",
    "G42_人工智能": "G42 人工智能",
    "G26_电子电器与集成电路": "G26 电子电器与集成电路",
}


def read_csv(rel, default_keys):
    path = os.path.join(DATA, rel)
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def top_by(rows, key, n=8, cast=int):
    def val(r):
        try:
            return cast(r.get(key) or 0)
        except Exception:
            return 0
    return sorted(rows, key=val, reverse=True)[:n]


def dedup_by(rows, key):
    """按指定字段去重（保留首次出现的最高分条目）"""
    seen = set()
    out = []
    for r in rows:
        k = r.get(key)
        if k and k not in seen:
            seen.add(k)
            out.append(r)
    return out


def group_track(rows):
    g = defaultdict(list)
    for r in rows:
        g[r.get("track", "通用")].append(r)
    return g


def count_cn(rows, field, sep=None, n=10):
    c = Counter()
    for r in rows:
        v = r.get(field, "")
        if not v:
            continue
        parts = v.split(sep) if sep else [v]
        for p in parts:
            p = p.strip()
            if p:
                c[p] += 1
    return c.most_common(n)


def main():
    github = read_csv("github/repos.csv", [])
    papers = read_csv("papers/papers.csv", [])
    bili_v = read_csv("bili/videos.csv", [])
    bili_c = read_csv("bili/comments.csv", [])
    xhs_n = read_csv("xhs/notes.csv", [])
    xhs_c = read_csv("xhs/comments.csv", [])

    lines = []
    A = lines.append
    A("# 三赛道项目资料归纳（G27 / G42 / G26）\n")
    A("> 数据来源：小红书 / 哔哩哔哩 / GitHub / 论文，采集于 2026-09-07\n")
    A("## 一、采集总览\n")
    A("| 平台 | 内容 | 数量 |")
    A("|---|---|---|")
    A(f"| GitHub | 开源项目 | {len(github)} |")
    A(f"| 论文 | 学术语料 | {len(papers)} |")
    A(f"| B站 | 视频 | {len(bili_v)} |")
    A(f"| B站 | 评论 | {len(bili_c)} |")
    A(f"| 小红书 | 笔记 | {len(xhs_n)} |")
    A(f"| 小红书 | 评论 | {len(xhs_c)} |")
    A("")

    # 二、GitHub 开源项目
    A("## 二、GitHub 同类开源项目\n")
    gh = group_track(github)
    for t in TRACKS:
        rows = gh.get(t, [])
        if not rows:
            continue
        title = TRACK_TITLE.get(t, t)
        A(f"### {title}（{len(rows)} 个仓库）\n")
        A("| Star | 仓库 | 语言 | 说明 |")
        A("|---|---|---|---|")
        for r in dedup_by(top_by(rows, "stars", 40), "full_name")[:15]:
            desc = (r.get("description") or "").replace("|", "/")[:60]
            A(f"| {r.get('stars', 0)} | [{r.get('full_name','')}]({r.get('html_url','')}) | {r.get('language','')} | {desc} |")
        langs = count_cn(rows, "language")
        A("")
        A(f"> 语言分布：{', '.join(f'{k}×{v}' for k, v in langs[:6])}")
        A("")

    # 三、论文
    A("## 三、论文语料\n")
    pp = group_track(papers)
    if papers:
        for t in TRACKS:
            rows = pp.get(t, [])
            if not rows:
                continue
            title = TRACK_TITLE.get(t, t)
            A(f"### {title}（{len(rows)} 篇）\n")
            A("| 引用 | 标题 | 年份 | 发表 |")
            A("|---|---|---|---|")
            for r in dedup_by(top_by(rows, "citationCount", 20), "title")[:10]:
                tt = (r.get("title") or "").replace("|", "/")[:70]
                A(f"| {r.get('citationCount', 0)} | [{tt}]({r.get('url','')}) | {r.get('year','')} | {r.get('venue','')} |")
            A("")
    else:
        A("> 暂无论文数据（Semantic Scholar 匿名限流，可能未抓全）。\n")

    # 四、B站
    A("## 四、B站视频\n")
    bv = group_track(bili_v)
    if bili_v:
        for t in TRACKS:
            rows = bv.get(t, [])
            if not rows:
                continue
            title = TRACK_TITLE.get(t, t)
            A(f"### {title}（{len(rows)} 个视频）\n")
            A("| 播放 | UP主 | 标题 |")
            A("|---|---|---|")
            for r in dedup_by(top_by(rows, "play", 20), "bvid")[:10]:
                tt = (r.get("title") or "").replace("|", "/")[:50]
                A(f"| {r.get('play', 0)} | {r.get('author','')} | [{tt}](https://www.bilibili.com/video/{r.get('bvid','')}) |")
            A("")
    else:
        A("> 暂无 B站数据。\n")

    # 五、小红书
    A("## 五、小红书笔记\n")
    xn = group_track(xhs_n)
    if xhs_n:
        for t in TRACKS:
            rows = xn.get(t, [])
            if not rows:
                continue
            title = TRACK_TITLE.get(t, t)
            A(f"### {title}（{len(rows)} 篇笔记）\n")
            A("| 点赞 | 作者 | 标题 |")
            A("|---|---|---|")
            for r in dedup_by(top_by(rows, "likes", 20), "note_id")[:10]:
                tt = (r.get("title") or "").replace("|", "/")[:45]
                A(f"| {r.get('likes', 0)} | {r.get('user','')} | [{tt}]({r.get('note_url','')}) |")
            A("")
    else:
        A("> 暂无小红书数据（需登录 cookie 后运行 xhs_spider.py）。\n")

    # 六、共性技术与选题建议
    A("## 六、共性观察与选题建议\n")
    A("### 技术栈共性\n")
    A("- **G27**：以 K8s / 云原生 / DevOps / 网络安全为主，Python/Go 为主导语言。")
    A("- **G42**：以计算机视觉（YOLO 系）、大模型应用、TensorFlow/PyTorch 为主，Python 绝对主导。")
    A("- **G26**：以 STM32/ESP32 嵌入式、C/C++、IoT 为主。\n")
    A("### 可复用选题方向（结合赛道岗位群）\n")
    A("| 赛道 | 可落地的项目选题 |")
    A("|---|---|")
    A("| G27 | 基于 K8s 的校园云平台运维、Web 应用安全渗透测试、大数据可视化分析平台 |")
    A("| G42 | YOLO 目标检测落地（食堂人流量/教室空位）、大模型校园问答助手、低空经济视觉巡检 |")
    A("| G26 | 基于 ESP32 的宿舍智能硬件、物联网环境监测、单片机电子时钟/竞赛作品 |")
    A("")

    with open(DOC, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"[summary] 已生成 {DOC}，共 {len(lines)} 行")
    return DOC


if __name__ == "__main__":
    main()