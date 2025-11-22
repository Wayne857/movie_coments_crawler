from typing import Dict, List, Optional, Set, Any, Callable
import time
import random

from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException, WebDriverException

from parsers import normalize_subject_id, parse_detail, extract_review_id, parse_list
from storage import JsonlWriter, load_existing_ids
from douban_client import DoubanClient
import httpx
import websocket
import json


def _mk_driver(headless: bool = False) -> webdriver.Chrome:
    opts = ChromeOptions()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"]) 
    opts.add_experimental_option('useAutomationExtension', False)
    driver = webdriver.Chrome(options=opts)
    driver.set_page_load_timeout(30)
    return driver


def _set_cookies(driver: webdriver.Chrome, cookie_str: Optional[str]) -> None:
    if not cookie_str:
        return
    driver.get("https://movie.douban.com/")
    parts = [p.strip() for p in cookie_str.split(";") if p.strip()]
    for p in parts:
        if "=" not in p:
            continue
        k, v = p.split("=", 1)
        k = k.strip()
        v = v.strip()
        if not k:
            continue
        try:
            driver.add_cookie({"name": k, "value": v})
        except Exception:
            continue


def crawl_subject_reviews_browser(
    subject: str,
    output_prefix: Optional[str] = None,
    cookie: Optional[str] = None,
    max_pages: Optional[int] = None,
    sorts: Optional[List[str]] = None,
    headless: bool = False,
    list_delay: tuple[float, float] = (0.8, 1.6),
    detail_delay: tuple[float, float] = (1.5, 3.0),
) -> Dict[str, int]:
    sid = normalize_subject_id(subject)
    prefix = output_prefix or f"data/douban_reviews_{sid}"
    jsonl_path = f"{prefix}.jsonl"
    writer = JsonlWriter(jsonl_path)
    seen: Set[str] = load_existing_ids(jsonl_path)
    driver = _mk_driver(headless=headless)
    _set_cookies(driver, cookie)
    total_new = 0
    pages = 0
    sorts = sorts or ["hotest", "new_score", "time"]
    try:
        for s in sorts:
            offset = 0
            while True:
                if max_pages is not None and pages >= max_pages:
                    break
                url_list = f"https://movie.douban.com/subject/{sid}/reviews?start={offset}&sort={s}"
                try:
                    driver.get(url_list)
                except WebDriverException:
                    break
                time.sleep(random.uniform(*list_delay))
                anchors = driver.find_elements(By.CSS_SELECTOR, ".review-list h2 a[href*='/review/']")
                if not anchors:
                    anchors = driver.find_elements(By.CSS_SELECTOR, "a[href*='/review/']")
                if not anchors:
                    break
                pending = []
                for a in anchors:
                    href = a.get_attribute("href") or ""
                    rid = extract_review_id(href)
                    if not rid or rid in seen:
                        continue
                    pending.append((rid, href, a.text or ""))
                for rid, href, title in pending:
                    try:
                        driver.execute_script("window.open(arguments[0]);", href)
                        driver.switch_to.window(driver.window_handles[-1])
                        time.sleep(random.uniform(*detail_delay))
                        html = driver.page_source
                        d = parse_detail(html)
                        obj = {
                            "movie_subject_id": sid,
                            "review_id": rid,
                            "url": href,
                            "title": d.get("title") or title,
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
                    finally:
                        # close tab and return to list
                        try:
                            driver.close()
                        except Exception:
                            pass
                        driver.switch_to.window(driver.window_handles[0])
                pages += 1
                offset += 20
    finally:
        try:
            driver.quit()
        except Exception:
            pass
        writer.close()
    return {"pages": pages, "new_reviews": total_new}


def listen_subject_reviews_debug(
    subject: str,
    output_prefix: Optional[str] = None,
    cookie: Optional[str] = None,
    cookiejar: Optional[Any] = None,
    debug_port: int = 9222,
    poll_interval: float = 2.0,
    list_delay: tuple[float, float] = (0.8, 1.6),
    detail_delay: tuple[float, float] = (1.5, 3.0),
    listen_seconds: Optional[int] = None,
    stop_event: Optional[Any] = None,
    progress_cb: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, int]:
    sid = normalize_subject_id(subject)
    prefix = output_prefix or f"data/douban_reviews_{sid}"
    jsonl_path = f"{prefix}.jsonl"
    writer = JsonlWriter(jsonl_path)
    seen: Set[str] = load_existing_ids(jsonl_path)
    client = DoubanClient(cookie=cookie, cookiejar=cookiejar)
    total_new = 0
    pages = 0
    start_ts = time.time()
    try:
        while True:
            if stop_event is not None:
                try:
                    if stop_event.is_set():
                        break
                except Exception:
                    pass
            if listen_seconds is not None and (time.time() - start_ts) >= listen_seconds:
                break
            try:
                print(f"[监听] 尝试连接调试端口: http://localhost:{debug_port}/json")
                r = httpx.get(f"http://localhost:{debug_port}/json", timeout=5.0)
                print(f"[监听] HTTP状态码: {r.status_code}")
                if r.status_code != 200:
                    print(f"[监听] 非200状态码，响应内容: {r.text[:200]}")
                    time.sleep(poll_interval)
                    continue
                if not r.text:
                    print(f"[监听] 响应为空，Chrome调试端口可能未正确启动")
                    time.sleep(poll_interval)
                    continue
                try:
                    tabs = r.json()
                except Exception as json_err:
                    print(f"[监听] JSON解析失败: {json_err}")
                    print(f"[监听] 响应内容: {r.text[:200]}")
                    time.sleep(poll_interval)
                    continue
            except httpx.TimeoutException:
                print(f"[监听] 连接超时，重试...")
                time.sleep(poll_interval)
                continue
            except httpx.ConnectError as e:
                print(f"[监听] 连接失败: {e}，请确保Chrome以 --remote-debugging-port={debug_port} 启动")
                time.sleep(poll_interval)
                continue
            except Exception as e:
                print(f"[监听] 获取tabs失败: {e}")
                time.sleep(poll_interval)
                continue
            print(f"[监听] 成功获取tabs，数量: {len(tabs)}")
            targets = []
            for t in tabs:
                u = (t.get("url") or "").strip()
                print(f"[监听] 检查tab URL: {u[:80]}...")
                if u.startswith(f"https://movie.douban.com/subject/{sid}/reviews"):
                    print(f"[监听] 检测到影评tab: {u}")
                    targets.append(t)
            if not targets:
                print(f"[监听] 未找到影评tab，尝试在Chrome中打开影评页面")
                # 尝试在Chrome中打开影评页面
                review_url = f"https://movie.douban.com/subject/{sid}/reviews"
                try:
                    import webbrowser
                    print(f"[监听] 在浏览器中打开: {review_url}")
                    webbrowser.open(review_url)
                    print(f"[监听] 已发送打开命令，等待页面加载...")
                    time.sleep(5)  # 等待页面加载
                except Exception as e:
                    print(f"[监听] 打开URL失败: {e}")
                time.sleep(poll_interval)
                continue
            for t in targets:
                url_list = (t.get("url") or "").strip()
                ws_url = t.get("webSocketDebuggerUrl") or ""
                if not ws_url:
                    print(f"[监听] 未找到webSocketDebuggerUrl: {url_list}")
                    continue
                
                # 有重试效果，第一次不成功不立即和序break
                html_list = None
                for retry in range(3):
                    print(f"[监听] 第 {retry + 1} 次尝试获取列表页HTML...")
                    html_list = _read_tab_html(ws_url)
                    if html_list:
                        break
                    if retry < 2:
                        print(f"[监听] 此次失败，将在{2}秒后重试")
                        time.sleep(2)
                
                if not html_list:
                    print(f"[监听] 3次尝试后仍未获取到HTML: {url_list}")
                    continue
                print(f"[监听] HTML长度: {len(html_list) if html_list else 0}")
                items = parse_list(html_list)
                print(f"[监听] 解析到影评条目数: {len(items) if items else 0}")
                if not items:
                    continue
                pending: List[Dict[str, str]] = []
                for it in items:
                    rid = it.get("review_id") or extract_review_id(it.get("url") or "")
                    if not rid:
                        continue
                    if rid in seen:
                        continue
                    pending.append(it)
                print(f"[监听] 本页待抓取条目: {len(pending)}")
                if progress_cb is not None:
                    try:
                        progress_cb({"type": "page_start", "url": url_list, "total": len(pending)})
                    except Exception:
                        pass
                
                # 使用并发处理详情页爬取
                if pending:
                    print(f"[监听] 开始并发抓取 {len(pending)} 个详情页")
                    # 使用线程池并发处理详情页
                    import concurrent.futures
                    from typing import Dict, Any
                    
                    def fetch_detail(it: Dict[str, str]) -> Dict[str, Any]:
                        """获取单个详情页数据"""
                        print(f"[并发] 正在抓取: {it.get('url')}")
                        html_detail = _open_new_and_read_html(debug_port, it["url"], delay=detail_delay)
                        if not html_detail:
                            print(f"[并发] 未获取到详情HTML: {it.get('url')}")
                            return {"item": it, "data": None, "error": "no_html"}
                        d = parse_detail(html_detail)
                        # 检查是否有错误信息
                        if "error" in d:
                            print(f"[并发] 解析详情页出现错误: {d['error']}")
                        return {"item": it, "data": d, "error": d.get("error")}
                    
                    # 使用线程池并发执行
                    results = []
                    # 限制并发数，避免对豆瓣服务器造成过大压力
                    max_workers = min(5, len(pending))  # 最多5个并发
                    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
                        # 提交所有任务
                        future_to_item = {executor.submit(fetch_detail, it): it for it in pending}
                        # 收集结果
                        for future in concurrent.futures.as_completed(future_to_item):
                            try:
                                result = future.result(timeout=30)  # 30秒超时
                                results.append(result)
                            except Exception as e:
                                print(f"[并发] 处理详情页时出错: {e}")
                                # 记录错误但继续处理其他任务
                    
                    # 处理结果
                    print(f"[监听] 并发抓取完成，成功获取 {len([r for r in results if r.get('data') and not r.get('error')])} 个详情页")
                    for result in results:
                        it = result["item"]
                        d = result["data"]
                        error = result.get("error")
                        
                        if error or not d:
                            print(f"[监听] 跳过无效数据: {it.get('url')} (错误: {error})")
                            continue
                        
                        obj = {
                            "movie_subject_id": sid,
                            "review_id": it.get("review_id") or extract_review_id(it.get("url") or ""),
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
                        rid2 = obj["review_id"] or ""
                        if rid2:
                            seen.add(rid2)
                        total_new += 1
                        print(f"[监听] 已抓取: {rid2}")
                        if progress_cb is not None:
                            try:
                                progress_cb({"type": "item_progress", "url": url_list})
                            except Exception:
                                pass
                pages += 1
                if progress_cb is not None:
                    try:
                        progress_cb({"type": "page_done", "url": url_list})
                    except Exception:
                        pass
                time.sleep(random.uniform(*list_delay))
            time.sleep(poll_interval)
    finally:
        client.close()
        writer.close()
    return {"pages": pages, "new_reviews": total_new}


def _read_tab_html(ws_url: str) -> Optional[str]:
    # 增加重试机制
    for attempt in range(3):
        try:
            # 使用suppress_origin=True来解决Chrome的origin限制问题
            # 增加超时时间到15秒
            ws = websocket.create_connection(ws_url, timeout=15, suppress_origin=True)
        except Exception as e:
            print(f"[WebSocket] 连接尝试 {attempt + 1} 失败: {e}")
            if attempt < 2:  # 不是最后一次尝试，等待后重试
                time.sleep(1)
            continue
            
        try:
            # 增加延迟确保连接稳定
            time.sleep(0.5)
            
            ws.send(json.dumps({"id": 1, "method": "Runtime.enable"}))
            ws.send(json.dumps({"id": 2, "method": "Page.enable"}))
            
            # 增加延迟确保命令执行
            time.sleep(0.5)
            
            ws.send(json.dumps({
                "id": 3,
                "method": "Runtime.evaluate",
                "params": {"expression": "document.documentElement.outerHTML", "returnByValue": True}
            }))
            
            html = None
            t0 = time.time()
            # 增加超时时间到10秒
            while time.time() - t0 < 10:
                try:
                    msg = ws.recv()
                except Exception as e:
                    print(f"[WebSocket] 接收消息失败: {e}")
                    break
                try:
                    obj = json.loads(msg)
                except Exception as e:
                    print(f"[WebSocket] 解析消息失败: {e}")
                    continue
                if isinstance(obj, dict) and obj.get("id") == 3:
                    r = obj.get("result") or {}
                    v = r.get("result") or {}
                    html = v.get("value")
                    break
                # 添加小延迟避免CPU占用过高
                time.sleep(0.1)
                
            if html:
                print(f"[WebSocket] 成功获取HTML，长度: {len(html)}")
                # 确保返回的是正确编码的字符串
                if isinstance(html, bytes):
                    # 如果是字节串，尝试用UTF-8解码
                    try:
                        html = html.decode('utf-8')
                    except UnicodeDecodeError:
                        # 如果UTF-8解码失败，尝试其他编码
                        try:
                            html = html.decode('gbk')
                        except UnicodeDecodeError:
                            html = html.decode('utf-8', errors='ignore')
                elif isinstance(html, str):
                    # 检查并修复可能的编码问题
                    # 如果字符串中包含乱码特征，可能是编码错误
                    if any(c in html for c in ['鑺瘮', '瀵', '涓', '绫诲瀷']):
                        # 尝试重新编码
                        try:
                            # 先编码为字节再用正确编码解码
                            html_bytes = html.encode('utf-8', errors='ignore')
                            html = html_bytes.decode('utf-8')
                        except Exception:
                            pass
                    
                    # 清理可能存在的错误编码声明
                    html = html.replace("b'utf8'", "utf-8")
                    html = html.replace("'utf8'", "utf-8")
                    html = html.replace('b"utf8"', 'utf-8')
                    html = html.replace('"utf8"', 'utf-8')
                    
                    # 使用正则表达式清理更复杂的编码声明
                    import re
                    html = re.sub(r'b[\'\"]utf8[\'\"]', 'utf-8', html, flags=re.IGNORECASE)
                    
                return html
            else:
                print(f"[WebSocket] 尝试 {attempt + 1} 未获取到HTML内容")
        except Exception as e:
            print(f"[WebSocket] 执行过程中出错: {e}")
        finally:
            try:
                ws.close()
            except Exception:
                pass
                
        # 如果不是最后一次尝试，等待后重试
        if attempt < 2:
            time.sleep(2)
            
    print("[WebSocket] 所有尝试均失败")
    return None


def _open_new_and_read_html(port: int, url: str, delay: tuple[float, float]) -> Optional[str]:
    try:
        from urllib.parse import quote
        # 对URL进行正确的编码
        encoded_url = quote(url, safe=":/?#[]@!$&'()*+,;=")
        endpoint = f"http://localhost:{port}/json/new?url={encoded_url}"
        print(f"[详情页] 创建新标签页: {url[:80]}...")
        r = httpx.get(endpoint, timeout=10.0)
        info = r.json()
        print(f"[详情页] 新标签页创建成功")
    except Exception as e:
        print(f"[详情页] 创建新标签页失败: {e}")
        return None
    ws_url = info.get("webSocketDebuggerUrl") or ""
    tab_id = info.get("id") or ""
    if not ws_url:
        print(f"[详情页] 未找到WebSocket URL: {url}")
        return None
    time.sleep(random.uniform(*delay))
    html = _read_tab_html(ws_url)
    # 添加调试信息
    if html:
        print(f"[详情页] 成功获取详情页HTML，长度: {len(html)}")
    else:
        print(f"[详情页] 未能获取详情页HTML: {url}")
    try:
        httpx.get(f"http://localhost:{port}/json/close/{tab_id}")
    except Exception as e:
        print(f"[详情页] 关闭标签页失败: {e}")
        pass
    return html
