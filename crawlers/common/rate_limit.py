# -*- coding: utf-8 -*-
"""限速 + 重试 + UA 池"""
import random
import time
import functools

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
]


def random_ua():
    return random.choice(USER_AGENTS)


def sleep_jitter(low=2.0, high=5.0):
    """随机限速间隔（秒）"""
    time.sleep(random.uniform(low, high))


def retry(times=3, base_delay=3.0, backoff=2.0):
    """装饰器：失败自动重试（指数退避）"""
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            delay = base_delay
            last = None
            for i in range(times):
                try:
                    return fn(*args, **kwargs)
                except Exception as e:  # noqa: BLE001
                    last = e
                    wait = delay * (backoff ** i) + random.uniform(0, 1)
                    time.sleep(wait)
            raise last
        return wrapper
    return deco