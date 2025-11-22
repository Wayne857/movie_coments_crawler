import random
import time
from typing import Dict, Iterable, List, Optional

from dateutil import parser as dtparser

from douban_client import DoubanClient
from parsers import normalize_subject_id, parse_detail, parse_list, extract_review_id
from storage import JsonlWriter, load_existing_ids
from concurrent.futures import ThreadPoolExecutor, as_completed


def _sleep(a: float, b: float) -> None:
    time.sleep(random.uniform(a, b))


def crawl_subject_reviews(
    subject: str,
    output_prefix: Optional[str] = None,
    cookie: Optional[str] = None,
    cookiejar: Optional[object] = None,
    proxy: Optional[str] = None,
    max_pages: Optional[int] = None,
    list_delay: tuple[float, float] = (1.0, 2.0),
    detail_delay: tuple[float, float] = (2.0, 4.0),
    sorts: Optional[List[str]] = None,
    concurrency: int = 1,
) -> Dict[str, int]:
    sid = normalize_subject_id(subject)
    prefix = output_prefix or f"data/douban_reviews_{sid}"
    jsonl_path = f"{prefix}.jsonl"
    writer = JsonlWriter(jsonl_path)
    seen = load_existing_ids(jsonl_path)
    client = DoubanClient(cookie=cookie, cookiejar=cookiejar, proxy=proxy)
    pages = 0
    total_new = 0
    offset = 0
    sorts = sorts or ["hotest", "new_score", "time"]
    try:
        for s in sorts:
            offset = 0
            local_pages = 0
            while True:
                if max_pages is not None and pages >= max_pages:
                    break
                url_list = f"https://movie.douban.com/subject/{sid}/reviews?start={offset}&sort={s}"
                resp = client.get(url_list, referer=f"https://movie.douban.com/subject/{sid}/")
                if resp.status_code != 200:
                    break
                items = parse_list(resp.text)
                if not items:
                    break
                pending = []
                for it in items:
                    rid = it.get("review_id") or extract_review_id(it.get("url", "") or "")
                    if not rid:
                        continue
                    if rid in seen:
                        continue
                    pending.append((rid, it))
                if pending and concurrency > 1:
                    with ThreadPoolExecutor(max_workers=concurrency) as ex:
                        futures_map = {}
                        for rid, it in pending:
                            fut = ex.submit(_fetch_detail, client, it["url"], url_list, detail_delay)
                            futures_map[fut] = (rid, it)
                        for fut in as_completed(list(futures_map.keys())):
                            r_text = fut.result()
                            if not r_text:
                                continue
                            rid, it = futures_map[fut]
                            d = parse_detail(r_text)
                            obj = {
                                "movie_subject_id": sid,
                                "review_id": rid,
                                "url": it.get("url"),
                                "title": d.get("title") or it.get("title"),
                                "author_name": d.get("author_name"),
                                "author_url": d.get("author_url"),
                                "rating": d.get("rating"),
                                "votes_useful": d.get("votes_useful"),
                                "publish_date": d.get("publish_date"),
                                "content": d.get("content"),
                                "crawl_ts": int(time.time()),
                            }
                            writer.write(obj)
                            seen.add(rid)
                            total_new += 1
                else:
                    for rid, it in pending:
                        _sleep(*detail_delay)
                        r2 = client.get(it["url"], referer=url_list)
                        if r2.status_code != 200:
                            continue
                        d = parse_detail(r2.text)
                        obj = {
                            "movie_subject_id": sid,
                            "review_id": rid,
                            "url": it.get("url"),
                            "title": d.get("title") or it.get("title"),
                            "author_name": d.get("author_name"),
                            "author_url": d.get("author_url"),
                            "rating": d.get("rating"),
                            "votes_useful": d.get("votes_useful"),
                            "publish_date": d.get("publish_date"),
                            "content": d.get("content"),
                            "crawl_ts": int(time.time()),
                        }
                        writer.write(obj)
                        seen.add(rid)
                        total_new += 1
                pages += 1
                local_pages += 1
                offset += 20
                _sleep(*list_delay)
    finally:
        client.close()
        writer.close()
    return {"pages": pages, "new_reviews": total_new}


def _fetch_detail(client: DoubanClient, url: str, referer: str, delay: tuple[float, float]) -> Optional[str]:
    _sleep(*delay)
    r = client.get(url, referer=referer)
    if r.status_code != 200:
        return None
    return r.text