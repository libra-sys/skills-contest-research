# -*- coding: utf-8 -*-
"""三赛道检索关键词体系（中文平台词 + 英文学术/开源词）"""

# 大赛通用词（中文平台高频）
CONTEST_TERMS = [
    "世界职业院校技能大赛",
    "福建省职业院校技能大赛",
    "职业院校技能大赛",
    "职业技能大赛",
    "技能大赛",
    "云计算技术应用赛项",
]

# 三赛道关键词（中文平台）
TRACK_KEYWORDS_CN = {
    "G27_新一代信息技术": [
        "新一代信息技术", "云计算运维", "云计算应用开发", "云计算",
        "网络安全", "大数据", "工业互联网", "DevOps", "k8s",
    ],
    "G42_人工智能": [
        "人工智能", "计算机视觉", "大模型应用", "智能算法",
        "AI应用开发", "机器学习", "目标检测", "YOLO",
    ],
    "G26_电子电器与集成电路": [
        "集成电路", "嵌入式", "物联网", "电子产品设计",
        "芯片测试", "单片机", "STM32", "ESP32",
    ],
}

# 英文关键词（GitHub / 论文）
TRACK_KEYWORDS_EN = {
    "G27_新一代信息技术": [
        "cloud computing", "cloud native", "kubernetes", "devops",
        "network security", "big data", "industrial internet",
    ],
    "G42_人工智能": [
        "artificial intelligence", "computer vision", "object detection",
        "YOLO", "large language model application", "machine learning",
    ],
    "G26_电子电器与集成电路": [
        "integrated circuit", "embedded system", "IoT", "STM32",
        "ESP32", "microcontroller",
    ],
}

# 论文补充词（Semantic Scholar 更偏技术主题）
PAPER_EXTRA_CN = ["云计算部署", "目标检测", "嵌入式系统", "物联网平台", "智能视觉"]


def all_cn_keywords():
    """中文平台全量关键词（去重）"""
    out = list(CONTEST_TERMS)
    for ks in TRACK_KEYWORDS_CN.values():
        out.extend(ks)
    seen = set()
    return [k for k in out if not (k in seen or seen.add(k))]


def all_en_keywords():
    """英文平台/学术全量关键词（去重）"""
    out = []
    for ks in TRACK_KEYWORDS_EN.values():
        out.extend(ks)
    out.extend(PAPER_EXTRA_CN)
    seen = set()
    return [k for k in out if not (k in seen or seen.add(k))]


def track_for_keyword(kw):
    """根据关键词反查所属赛道（用于数据打标签）"""
    for track, ks in TRACK_KEYWORDS_CN.items():
        if kw in ks:
            return track
    for track, ks in TRACK_KEYWORDS_EN.items():
        if kw in ks:
            return track
    if kw in CONTEST_TERMS:
        return "通用大赛"
    return "通用"


if __name__ == "__main__":
    print("中文关键词", len(all_cn_keywords()), "个：")
    for k in all_cn_keywords():
        print("  ", k)