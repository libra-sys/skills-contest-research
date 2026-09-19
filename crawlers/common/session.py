# -*- coding: utf-8 -*-
"""通用请求会话（统一超时 + UA 轮换 + 常用请求头）"""
import requests
from .rate_limit import random_ua

DEFAULT_HEADERS = {
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
}


def make_session(headers=None):
    s = requests.Session()
    h = dict(DEFAULT_HEADERS)
    if headers:
        h.update(headers)
    s.headers.update(h)
    return s


def get_with_ua(url, params=None, headers=None, timeout=15):
    """GET 请求，自动随机 UA。返回 requests.Response（不自动解 JSON，交给调用方判断空/错误）。"""
    s = requests.Session()
    h = {"User-Agent": random_ua()}
    if headers:
        h.update(headers)
    return s.get(url, params=params, headers=h, timeout=timeout)