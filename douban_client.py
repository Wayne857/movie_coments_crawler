import random
import time
from typing import Optional, Any

import httpx


_UA_LIST = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:124.0) Gecko/20100101 Firefox/124.0",
]


def _rand_ua() -> str:
    return random.choice(_UA_LIST)


class DoubanClient:
    def __init__(
        self,
        cookie: Optional[str] = None,
        cookiejar: Optional[Any] = None,
        proxy: Optional[str] = None,
        timeout: float = 20.0,
    ) -> None:
        headers = {
            "User-Agent": _rand_ua(),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Connection": "keep-alive",
        }
        if cookie:
            headers["Cookie"] = cookie
        self.client = httpx.Client(
            headers=headers,
            timeout=httpx.Timeout(timeout),
            proxies=proxy,
            follow_redirects=True,
            cookies=cookiejar,
        )

    def get(
        self,
        url: str,
        referer: Optional[str] = None,
        retries: int = 3,
        backoff: float = 2.0,
        min_delay: float = 1.0,
        max_delay: float = 2.0,
    ) -> httpx.Response:
        last = None
        for i in range(retries):
            time.sleep(random.uniform(min_delay, max_delay))
            headers = {}
            if referer:
                headers["Referer"] = referer
            try:
                resp = self.client.get(url, headers=headers)
                if resp.status_code == 200:
                    return resp
                last = resp
                if resp.status_code in (429, 403):
                    time.sleep(backoff * (i + 1))
            except httpx.HTTPError:
                time.sleep(backoff * (i + 1))
        if last is None:
            last = httpx.Response(status_code=599)
        return last

    def close(self) -> None:
        self.client.close()