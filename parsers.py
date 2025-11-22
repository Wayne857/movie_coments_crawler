import re
import json
from typing import Dict, List, Optional, Tuple

from parsel import Selector


def normalize_subject_id(text: str) -> str:
    m = re.search(r"subject/(\d+)", text)
    if m:
        return m.group(1)
    m = re.search(r"(\d{5,})", text)
    if m:
        return m.group(1)
    return text.strip()


def extract_review_id(url: str) -> Optional[str]:
    m = re.search(r"/review/(\d+)", url)
    if m:
        return m.group(1)
    return None


def parse_list(html: str) -> List[Dict[str, str]]:
    # 全面清理可能存在的错误编码声明
    html = _clean_encoding_declarations(html)
    
    # 绕过编码问题的最终解决方案：捕获异常并提供详细信息
    try:
        sel = Selector(text=html, type='html')
    except Exception as e:
        # 如果出现编码错误，尝试创建一个最小化的HTML来解析链接
        print(f"[警告] HTML解析出现编码错误: {e}")
        print("[警告] 尝试使用正则表达式直接提取链接")
        return _extract_links_with_regex(html)
    
    items: List[Dict[str, str]] = []
    links = sel.css(".review-list h2 a::attr(href)").getall()
    if not links:
        links = sel.css("a[href*='/review/']::attr(href)").getall()
    for href in links:
        rid = extract_review_id(href)
        if not rid:
            continue
        url = href if href.startswith("http") else f"https://movie.douban.com{href}"
        title = sel.css(f"a[href$='/review/{rid}/']::text").get() or ""
        items.append({"review_id": rid, "url": url, "title": title.strip()})
    return items


def _extract_links_with_regex(html: str) -> List[Dict[str, str]]:
    """当parsel无法工作时，使用正则表达式提取链接"""
    items: List[Dict[str, str]] = []
    
    # 使用更灵活的正则表达式模式
    # 模式1: 匹配评论列表中的链接
    pattern1 = r'<a[^>]*href="(/review/(\d+)/)"[^>]*>(.*?)</a>'
    matches1 = re.findall(pattern1, html, re.DOTALL)
    
    # 模式2: 更宽松的匹配模式
    pattern2 = r'href="(https?://movie\.douban\.com/review/(\d+)/)"[^>]*>(.*?)</a>'
    matches2 = re.findall(pattern2, html, re.DOTALL)
    
    # 模式3: 匹配没有完整URL的链接
    pattern3 = r'href="(/review/(\d+)/)"[^>]*class="[^"]*title[^"]*"[^>]*>(.*?)</a>'
    matches3 = re.findall(pattern3, html, re.DOTALL)
    
    print(f"[调试] 正则表达式匹配结果 - 模式1: {len(matches1)}, 模式2: {len(matches2)}, 模式3: {len(matches3)}")
    
    # 处理所有匹配结果
    all_matches = matches1 + matches2 + matches3
    for match in all_matches:
        if len(match) >= 3:
            href, rid, title = match[0], match[1], match[2]
            # 清理标题中的HTML标签
            title = re.sub(r'<[^>]+>', '', title).strip()
            url = href if href.startswith("http") else f"https://movie.douban.com{href}"
            items.append({"review_id": rid, "url": url, "title": title})
    
    # 如果还没有找到链接，尝试更简单的模式
    if not items:
        print("[调试] 尝试更简单的正则表达式模式")
        simple_pattern = r'/review/(\d+)/[^>]*>([^<]+)</a>'
        simple_matches = re.findall(simple_pattern, html)
        for rid, title in simple_matches:
            url = f"https://movie.douban.com/review/{rid}/"
            items.append({"review_id": rid, "url": url, "title": title.strip()})
    
    print(f"[调试] 最终提取到 {len(items)} 个链接")
    return items


def _clean_encoding_declarations(html: str) -> str:
    """清理HTML中的错误编码声明"""
    # 清理各种形式的错误编码声明
    html = html.replace("b'utf8'", "utf-8")
    html = html.replace("'utf8'", "utf-8")
    html = html.replace('b"utf8"', 'utf-8')
    html = html.replace('"utf8"', 'utf-8')
    
    # 使用正则表达式清理更复杂的编码声明
    html = re.sub(r'charset\s*=\s*b[\'\"]utf8[\'\"]', 'charset=utf-8', html, flags=re.IGNORECASE)
    html = re.sub(r'charset\s*=\s*[\'\"]b[\'\"]utf8[\'\"][\'\"]', 'charset=utf-8', html, flags=re.IGNORECASE)
    
    # 清理可能嵌入在其他属性中的错误编码声明
    html = re.sub(r'b[\'\"]utf8[\'\"]', 'utf-8', html, flags=re.IGNORECASE)
    
    # 清理可能出现在script标签中的错误编码声明
    html = re.sub(r'<script[^>]*>.*?b[\'\"]utf8[\'\"].*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
    
    # 更彻底的清理方法：移除所有script标签，因为错误的编码声明可能在其中
    html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
    
    return html


def _first_text(sel: Selector, selectors: List[str]) -> str:
    for s in selectors:
        v = sel.css(s).get()
        if v:
            return v.strip()
    return ""


def parse_detail(html: str) -> Dict[str, Optional[str]]:
    # 全面清理可能存在的错误编码声明
    html = _clean_encoding_declarations(html)
    
    # 绕过编码问题的最终解决方案：捕获异常并提供详细信息
    try:
        sel = Selector(text=html, type='html')
    except Exception as e:
        # 如果出现编码错误，直接使用正则表达式提取
        print(f"[警告] 详情页HTML解析出现编码错误: {e}")
        print("[警告] 尝试使用正则表达式直接提取详情")
        return _extract_detail_with_regex(html)
    
    title = _first_text(sel, [
        "h1::text",
        "#content h1::text",
        ".article .title::text",
    ])
    author_name = _first_text(sel, [
        ".main-hd a[href*='/people/']::text",
        ".author a::text",
        ".main-hd .name::text",
    ])
    author_url = _first_text(sel, [
        ".main-hd a[href*='/people/']::attr(href)",
        ".author a::attr(href)",
    ])
    rating_cls = _first_text(sel, [
        ".main-title-rating::attr(class)",
        ".main-hd .allstar::attr(class)",
        ".main-hd span[class*='allstar']::attr(class)",
    ])
    rating = None
    m = re.search(r"allstar(\d{2})", rating_cls or "")
    if m:
        try:
            rating = str(int(m.group(1)) // 10)
        except Exception:
            rating = None
    votes_useful = None
    votes_text = _first_text(sel, [
        ".btn-useful span::text",
        ".actions .vote-count::text",
        ".action .btn-up span::text",
    ])
    if votes_text:
        m2 = re.search(r"(\d+)", votes_text)
        if m2:
            votes_useful = m2.group(1)
    publish_date = _first_text(sel, [
        ".main-hd .time::text",
        "time::attr(datetime)",
        "time::text",
    ])
    content = _first_text(sel, [
        ".review-content::text",
        ".review-content::html",
    ])
    if not content:
        parts = sel.css(".review-content *::text").getall()
        content = "\n".join([p.strip() for p in parts if p and p.strip()])
    return {
        "title": title or None,
        "author_name": author_name or None,
        "author_url": author_url or None,
        "rating": rating,
        "votes_useful": votes_useful,
        "publish_date": publish_date or None,
        "content": content or None,
    }


def _extract_detail_with_regex(html: str) -> Dict[str, Optional[str]]:
    """当parsel无法工作时，使用正则表达式提取详情"""
    result: Dict[str, Optional[str]] = {
        "title": None,
        "author_name": None,
        "author_url": None,
        "rating": None,
        "votes_useful": None,
        "publish_date": None,
        "content": None,
    }
    
    # 首先尝试JSON-LD结构（优先级最高）
    json_ld_pattern = r'<script type="application/ld\+json">\s*({[^<]+})\s*</script>'
    json_ld_match = re.search(json_ld_pattern, html, re.DOTALL)
    if json_ld_match:
        try:
            json_str = json_ld_match.group(1)
            # 清理可能的HTML实体
            json_str = json_str.replace('&quot;', '"').replace('&#123;', '{').replace('&#125;', '}')
            json_data = json.loads(json_str)
            
            # 提取作者信息
            author = json_data.get('author', {})
            result["author_name"] = author.get('name')
            result["author_url"] = author.get('url')
            
            # 提取发布日期
            date_published = json_data.get('datePublished', '')
            if date_published:
                # 提取日期部分 (YYYY-MM-DD)
                date_match = re.search(r'(\d{4}-\d{2}-\d{2})', date_published)
                result["publish_date"] = date_match.group(1) if date_match else date_published
            
            # 提取评分
            rating_data = json_data.get('reviewRating', {})
            rating_value = rating_data.get('ratingValue')
            # 检查ratingValue是否存在（即使是None或空字符串）
            if rating_value is not None and str(rating_value).strip() != '':
                result["rating"] = str(rating_value)
                
        except json.JSONDecodeError as e:
            print(f"[警告] JSON-LD解析失败: {e}")
            pass  # JSON解析失败，继续使用其他模式
    
    # 提取标题
    title_patterns = [
        r'<h1[^>]*>([^<]+)</h1>',
        r'<h2[^>]*><a[^>]*>([^<]+)</a></h2>',
        r'<title[^>]*>([^<]+)</title>',
        r'<div[^>]*class="[^"]*title[^"]*"[^>]*>([^<]+)</div>',
        r'<span property="v:summary">([^<]+)</span>',  # 详情页标题模式
    ]
    
    for pattern in title_patterns:
        match = re.search(pattern, html, re.IGNORECASE)
        if match:
            result["title"] = match.group(1).strip()
            break
    
    # 如果JSON-LD没有提取到作者信息，则使用传统模式
    if not result["author_name"] or not result["author_url"]:
        # 提取作者名和链接 - 针对评论列表页面的结构优化
        # 在header.main-hd中找到author链接和名字
        author_patterns = [
            # 匹配豆瓣用户链接 class="name"
            r'<a[^>]*href="(https?://(?:www\.)?douban\.com/people/[^/]+/?)"[^>]*class="name"[^>]*>([^<]+)</a>',
            r'<a[^>]*class="name"[^>]*href="(https?://(?:www\.)?douban\.com/people/[^/]+/?)"[^>]*>([^<]+)</a>',
            # 更宽松的豆瓣人物链接匹配
            r'<a[^>]*href="(https?://(?:www\.)?douban\.com/people/[^/"]*)"[^>]*>([^<]+)</a>',
            r'<a[^>]*href="(/people/[^/]+/)"[^>]*class="name"[^>]*>([^<]+)</a>',
            r'<span[^>]*class="[^"]*name[^"]*"[^>]*>([^<]+)</span>',
            # 新增：从main-hd结构中提取作者信息
            r'<header class="main-hd">\s*<a href="([^"]+)">\s*<span>([^<]+)</span>',
            # 新增：从review-content中提取作者名
            r'<div class="review-content clearfix"[^>]*data-author="([^"]+)"',
        ]
        
        for pattern in author_patterns:
            match = re.search(pattern, html, re.IGNORECASE | re.DOTALL)
            if match:
                groups = match.groups()
                if len(groups) >= 2:
                    author_url = groups[0]
                    author_name = groups[1].strip()
                    if "douban.com/people" in author_url or "/people/" in author_url:
                        # 确保author_url是完整的URL
                        if not author_url.startswith("http"):
                            author_url = f"https://www.douban.com{author_url}"
                        result["author_url"] = author_url
                        result["author_name"] = author_name
                elif len(groups) >= 1:
                    if "douban.com/people" in groups[0] or "/people/" in groups[0]:
                        author_url = groups[0]
                        if not author_url.startswith("http"):
                            author_url = f"https://www.douban.com{author_url}"
                        result["author_url"] = author_url
                    else:
                        result["author_name"] = groups[0].strip()
                break
    
    # 如果JSON-LD没有提取到评分，则使用传统模式
    if not result["rating"]:
        # 提取评分 - 使用更精确的模式，处理评论列表页的allstar样式
        rating_patterns = [
            r'<span[^>]*class="[^"]*allstar(\d{2})[^"]*main-title-rating[^"]*"',
            r'<span[^>]*class="[^"]*main-title-rating[^"]*allstar(\d{2})[^"]*"',
            r'class="[^"]*allstar(\d{2})[^"]*"',
            r'<span[^>]*class="[^"]*rating[^"]*"[^>]*allstar(\d{2})',
            r'title="([^"]*?(?:力荐|推荐|还行|较差|很差)[^"]*?)"[^>]*class="[^"]*rating[^"]*"',
            r'<span[^>]*class="[^"]*main-title-rating[^"]*"[^>]*title="([^"]*)"',
            r'<span[^>]*class="[^"]*main-title-hide[^"]*"[^>]*>([1-5])</span>',  # 详情页评分模式
            # 新增：从main-title-hide中提取评分
            r'<span class="main-title-hide">([1-5])</span>',
        ]
        
        for pattern in rating_patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                if pattern in [rating_patterns[0], rating_patterns[1], rating_patterns[2], rating_patterns[5]]:
                    try:
                        result["rating"] = str(int(match.group(1)) // 10)
                    except:
                        pass
                else:
                    # 根据文字评分转换为数字
                    text = match.group(1) if len(match.groups()) >= 1 else match.group(0)
                    if "力荐" in text:
                        result["rating"] = "5"
                    elif "推荐" in text:
                        result["rating"] = "4"
                    elif "还行" in text:
                        result["rating"] = "3"
                    elif "较差" in text:
                        result["rating"] = "2"
                    elif "很差" in text:
                        result["rating"] = "1"
                break
    
    # 如果JSON-LD没有提取到有用数，则使用传统模式
    if not result["votes_useful"]:
        # 提取有用数 - 使用更精确的模式
        # 评论列表页面：<span id="r-useful_count-xxxxx">\n 数字 \n</span>
        # 评论详情页面：<button class="btn useful_count">有用 数字</button>
        votes_patterns = [
            r'<button[^>]*class="[^"]*btn[^"]*useful_count[^"]*"[^>]*>[^<]*有用\s*(\d+)',  # 详情页模式
            r'<span[^>]*id="r-useful_count-[^"]*"[^>]*>\s*(\d+)\s*</span>',  # 最严格的模式，处理空白符
            r'<span[^>]*id="r-useful_count[^>]*>\s*(\d+)\s*</span>',  # 针对评论列表页面的模式
            r'<span[^>]*class="[^"]*btn-useful[^"]*"[^>]*>.*?<span[^>]*>(\d+)</span>',
            r'<a[^>]*class="[^"]*btn-useful[^"]*"[^>]*>.*?<span[^>]*>(\d+)</span>',
            r'btn-useful[^>]*>.*?<span[^>]*>(\d+)</span>',
            r'<span[^>]*>(\d+)</span[^>]*>[^<]*?(?:有用|有帮助)',
            r'>(\d+)</span[^>]*class="[^"]*vote[^"]*"',
            r'<span[^>]*class="[^"]*vote[^"]*"[^>]*>(\d+)</span>',
            r'<span[^>]*class="[^"]*votes[^"]*"[^>]*>(\d+)</span>',
            r'<span[^>]*class="[^"]*useful[^"]*"[^>]*>(\d+)</span>',
            r'<span[^>]*class="[^"]*count[^"]*"[^>]*>(\d+)</span>',
            r'<span[^>]*class="[^"]*up[^"]*"[^>]*>(\d+)</span>',
            r'<span[^>]*class="[^"]*react-num[^"]*"[^>]*>(\d+)</span>',
            # 新增：从main-panel-useful中提取有用数
            r'<button class="btn useful_count "[^>]*data-rid="[^"]*">[^<]*有用\s*(\d+)',
            # 新增：从main-bd的data-ad-ext属性中提取有用数
            r'<div class="main-bd"[^>]*data-ad-ext="有用(\d+)',
        ]
        
        for pattern in votes_patterns:
            match = re.search(pattern, html, re.IGNORECASE | re.DOTALL)
            if match:
                result["votes_useful"] = match.group(1)
                break
    
    # 如果JSON-LD没有提取到发布日期，则使用传统模式
    if not result["publish_date"]:
        # 提取发布日期 - 使用更精确的模式
        # 评论列表页面：<span content="2023-07-21" class="main-meta">2023-07-21 23:47:40</span>
        # 获取日期部分而非时间戳
        date_patterns = [
            r'<span[^>]*class="[^"]*main-meta[^"]*"[^>]*content="([^"]+)"[^>]*>',  # 从content属性提取
            r'<span[^>]*class="[^"]*main-meta[^"]*"[^>]*>(\d{4}-\d{2}-\d{2})[\s\d:]*</span>',  # 从文本内容提取日期部分
            r'<time[^>]*datetime="(\d{4}-\d{2}-\d{2})',  # 针对datetime属性的模式
            r'<time[^>]*datetime="([^"]*)"',  # 更宽松的datetime模式
            r'<span[^>]*class="[^"]*time[^"]*"[^>]*>(\d{4}-\d{2}-\d{2})</span>',
            r'<span[^>]*class="[^"]*date[^"]*"[^>]*>(\d{4}-\d{2}-\d{2})</span>',
            r'>(\d{4}-\d{2}-\d{2})</span[^>]*class="[^"]*time[^"]*"',
            r'<span[^>]*class="[^"]*time[^"]*"[^>]*>([^<]+)</span>',
            r'<span[^>]*class="[^"]*date[^"]*"[^>]*>([^<]+)</span>',
            # 新增：从main-meta中提取完整日期时间
            r'<div class="main-meta">\s*<span content="([^"]+)">[^<]*</span>',
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                # 验证是否是日期格式
                date_text = match.group(1).strip()
                if re.match(r'\d{4}-\d{2}-\d{2}', date_text):
                    result["publish_date"] = date_text
                else:
                    # 如果不是标准日期格式，但我们认为它可能是日期信息，也保存下来
                    result["publish_date"] = date_text
                break
    
    # 提取内容
    # 查找评论内容区域
    content_match = re.search(r'<div[^>]*class="[^"]*review-content[^"]*"[^>]*>(.*?)</div>', html, re.DOTALL | re.IGNORECASE)
    if content_match:
        content_html = content_match.group(1)
        # 移除HTML标签
        content_text = re.sub(r'<[^>]+>', '', content_html)
        result["content"] = content_text.strip()
    
    # 如果上面的方法没有找到内容，尝试更简单的方法
    if not result["content"]:
        # 查找所有段落内容
        p_matches = re.findall(r'<p[^>]*>([^<]+)</p>', html, re.IGNORECASE)
        if p_matches:
            result["content"] = '\n'.join([p.strip() for p in p_matches if p.strip()])
    
    # [debug] Regex parsing result: {result}
    return result
