"""
功能验证测试 - 验证所有爬虫模式是否可用
不实际爬取数据，仅验证模块导入和基本功能
"""

import sys
import os

def print_section(title):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}\n")

def test_result(name, success, message=""):
    status = "✓" if success else "✗"
    print(f"  {status} {name}")
    if message:
        print(f"    {message}")
    return success

print_section("豆瓣影评爬虫 - 功能验证")

all_passed = True

# 测试1: 核心模块导入
print_section("1. 核心模块导入测试")
try:
    from cli import main
    all_passed &= test_result("cli.py 导入", True)
except Exception as e:
    all_passed &= test_result("cli.py 导入", False, str(e))

try:
    from crawler import crawl_subject_reviews
    all_passed &= test_result("crawler.py 导入", True)
except Exception as e:
    all_passed &= test_result("crawler.py 导入", False, str(e))

try:
    from browser_crawler import crawl_subject_reviews_browser, listen_subject_reviews_debug
    all_passed &= test_result("browser_crawler.py 导入", True)
except Exception as e:
    all_passed &= test_result("browser_crawler.py 导入", False, str(e))

try:
    from parsers import normalize_subject_id, parse_list, parse_detail, extract_review_id
    all_passed &= test_result("parsers.py 导入", True)
except Exception as e:
    all_passed &= test_result("parsers.py 导入", False, str(e))

try:
    from storage import JsonlWriter, load_existing_ids
    all_passed &= test_result("storage.py 导入", True)
except Exception as e:
    all_passed &= test_result("storage.py 导入", False, str(e))

try:
    from douban_client import DoubanClient
    all_passed &= test_result("douban_client.py 导入", True)
except Exception as e:
    all_passed &= test_result("douban_client.py 导入", False, str(e))

# 测试2: 解析器功能
print_section("2. 解析器功能测试")
from parsers import normalize_subject_id, extract_review_id

test_cases = [
    ("https://movie.douban.com/subject/1234567/", "1234567"),
    ("4058939", "4058939"),
]
for input_val, expected in test_cases:
    result = normalize_subject_id(input_val)
    success = result == expected
    all_passed &= test_result(
        f"normalize_subject_id('{input_val}')",
        success,
        f"结果: {result}, 期望: {expected}" if not success else ""
    )

# 测试3: 存储功能
print_section("3. 存储功能测试")
import tempfile
import json
from storage import JsonlWriter, load_existing_ids

try:
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.jsonl', encoding='utf-8') as tf:
        temp_path = tf.name
    
    # 写入测试
    writer = JsonlWriter(temp_path)
    writer.write({"review_id": "test123", "title": "测试"})
    writer.close()
    
    # 读取测试
    ids = load_existing_ids(temp_path)
    
    os.unlink(temp_path)
    
    if "test123" in ids:
        all_passed &= test_result("存储读写功能", True)
    else:
        all_passed &= test_result("存储读写功能", False, "无法读取写入的数据")
except Exception as e:
    all_passed &= test_result("存储读写功能", False, str(e))

# 测试4: HTTP客户端
print_section("4. HTTP客户端测试")
try:
    client = DoubanClient()
    client.close()
    all_passed &= test_result("DoubanClient 创建", True)
except Exception as e:
    all_passed &= test_result("DoubanClient 创建", False, str(e))

# 测试5: 依赖包检查
print_section("5. 依赖包检查")
required = ["httpx", "parsel", "selenium", "browser_cookie3", "websocket"]
for pkg in required:
    try:
        if pkg == "websocket":
            __import__("websocket")
        else:
            __import__(pkg.replace("-", "_"))
        all_passed &= test_result(f"{pkg} 已安装", True)
    except ImportError:
        all_passed &= test_result(f"{pkg} 已安装", False, "未安装")

# 测试6: Chrome调试端口检测（可选）
print_section("6. Chrome调试端口检测（可选）")
try:
    import httpx
    r = httpx.get("http://localhost:9222/json", timeout=2.0)
    if r.status_code == 200:
        test_result("Chrome调试端口", True, "调试端口可用")
    else:
        test_result("Chrome调试端口", False, f"返回状态码: {r.status_code}")
except:
    test_result("Chrome调试端口", False, "未启动（这是可选的）")

# 总结
print_section("测试总结")
if all_passed:
    print("  ✓✓✓ 所有必需功能测试通过！")
    print()
    print("  爬虫已准备就绪，可以使用以下模式：")
    print()
    print("  1. 基础HTTP模式：")
    print("     python cli.py --subject 4058939 --output data/reviews")
    print()
    print("  2. 浏览器自动化模式：")
    print("     python cli.py --subject 4058939 --browser-mode --output data/reviews")
    print()
    print("  3. Chrome调试模式（推荐）：")
    print("     start chrome.exe --remote-debugging-port=9222")
    print("     python cli.py --subject 4058939 --ui --cookie-browser edge --debug-port 9222 --output data/reviews")
    print()
    print("  4. 或者直接运行：")
    print("     start_crawler.bat")
    print()
else:
    print("  ✗✗✗ 部分测试失败，请检查错误信息")
    sys.exit(1)
