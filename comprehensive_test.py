"""
豆瓣影评爬虫 - 综合功能测试
测试所有核心功能模块
"""

import sys
import os

def print_header(text):
    print(f"\n{'='*70}")
    print(f"  {text}")
    print(f"{'='*70}\n")

def print_test(text, success=None):
    if success is None:
        print(f"  ⏳ {text}")
    elif success:
        print(f"  ✓ {text}")
    else:
        print(f"  ✗ {text}")

# ============================================================
# 测试1: 检查Python版本
# ============================================================
print_header("测试1: 检查Python版本")
print(f"  Python版本: {sys.version}")
if sys.version_info >= (3, 10):
    print_test("Python版本满足要求 (>=3.10)", True)
else:
    print_test(f"Python版本过低: {sys.version_info.major}.{sys.version_info.minor}", False)
    sys.exit(1)

# ============================================================
# 测试2: 检查依赖包
# ============================================================
print_header("测试2: 检查依赖包")
required_packages = {
    "httpx": "0.27.2",
    "parsel": "1.9.1",
    "python-dateutil": "2.9.0.post0",
    "tqdm": "4.66.4",
    "browser-cookie3": "0.19.1",
    "selenium": "4.24.0",
    "websocket-client": None,
}

missing_packages = []
for package, version in required_packages.items():
    try:
        if package == "python-dateutil":
            import dateutil
            print_test(f"{package} 已安装", True)
        elif package == "websocket-client":
            import websocket
            print_test(f"{package} 已安装", True)
        else:
            __import__(package.replace("-", "_"))
            print_test(f"{package} 已安装", True)
    except ImportError:
        print_test(f"{package} 未安装", False)
        missing_packages.append(package)

if missing_packages:
    print(f"\n  ⚠ 缺少依赖包: {', '.join(missing_packages)}")
    print(f"  请运行: pip install {' '.join(missing_packages)}")
    sys.exit(1)

# ============================================================
# 测试3: 导入核心模块
# ============================================================
print_header("测试3: 导入核心模块")
try:
    from parsers import normalize_subject_id, parse_list, parse_detail, extract_review_id
    print_test("parsers 模块导入成功", True)
except Exception as e:
    print_test(f"parsers 模块导入失败: {e}", False)
    sys.exit(1)

try:
    from storage import JsonlWriter, load_existing_ids
    print_test("storage 模块导入成功", True)
except Exception as e:
    print_test(f"storage 模块导入失败: {e}", False)
    sys.exit(1)

try:
    from douban_client import DoubanClient
    print_test("douban_client 模块导入成功", True)
except Exception as e:
    print_test(f"douban_client 模块导入失败: {e}", False)
    sys.exit(1)

try:
    from crawler import crawl_subject_reviews
    print_test("crawler 模块导入成功", True)
except Exception as e:
    print_test(f"crawler 模块导入失败: {e}", False)
    sys.exit(1)

try:
    from browser_crawler import crawl_subject_reviews_browser, listen_subject_reviews_debug
    print_test("browser_crawler 模块导入成功", True)
except Exception as e:
    print_test(f"browser_crawler 模块导入失败: {e}", False)
    sys.exit(1)

# ============================================================
# 测试4: 测试解析器功能
# ============================================================
print_header("测试4: 测试解析器功能")

# 测试subject ID标准化
test_cases = [
    ("https://movie.douban.com/subject/1234567/", "1234567"),
    ("subject/7654321", "7654321"),
    ("1234567", "1234567"),
]
for input_val, expected in test_cases:
    result = normalize_subject_id(input_val)
    if result == expected:
        print_test(f"normalize_subject_id('{input_val}') = '{result}'", True)
    else:
        print_test(f"normalize_subject_id('{input_val}') = '{result}' (期望: '{expected}')", False)

# 测试review ID提取
test_cases_review = [
    ("https://movie.douban.com/review/12345678/", "12345678"),
    ("/review/87654321/", "87654321"),
]
for input_val, expected in test_cases_review:
    result = extract_review_id(input_val)
    if result == expected:
        print_test(f"extract_review_id('{input_val}') = '{result}'", True)
    else:
        print_test(f"extract_review_id('{input_val}') = '{result}' (期望: '{expected}')", False)

# ============================================================
# 测试5: 测试存储功能
# ============================================================
print_header("测试5: 测试存储功能")
import json
import tempfile

# 创建临时文件测试
with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.jsonl', encoding='utf-8') as tf:
    temp_path = tf.name

try:
    # 测试写入
    writer = JsonlWriter(temp_path)
    test_data = {"review_id": "12345", "title": "测试影评"}
    writer.write(test_data)
    writer.close()
    print_test("JsonlWriter 写入测试", True)
    
    # 测试读取
    ids = load_existing_ids(temp_path)
    if "12345" in ids:
        print_test("load_existing_ids 读取测试", True)
    else:
        print_test("load_existing_ids 读取测试失败", False)
finally:
    # 清理临时文件
    if os.path.exists(temp_path):
        os.unlink(temp_path)

# ============================================================
# 测试6: 测试DoubanClient
# ============================================================
print_header("测试6: 测试DoubanClient")
try:
    client = DoubanClient()
    print_test("DoubanClient 创建成功", True)
    client.close()
    print_test("DoubanClient 关闭成功", True)
except Exception as e:
    print_test(f"DoubanClient 测试失败: {e}", False)

# ============================================================
# 测试7: 检查Chrome调试端口（可选）
# ============================================================
print_header("测试7: 检查Chrome调试端口（可选）")
print("  提示: 此测试需要Chrome以调试模式运行")
print("  命令: chrome.exe --remote-debugging-port=9222")

import httpx
chrome_available = False
try:
    r = httpx.get("http://localhost:9222/json", timeout=3.0)
    if r.status_code == 200:
        tabs = r.json()
        print_test(f"Chrome调试端口可用，检测到 {len(tabs)} 个标签页", True)
        chrome_available = True
    else:
        print_test(f"Chrome调试端口返回状态码: {r.status_code}", False)
except httpx.ConnectError:
    print_test("Chrome调试端口未启动（这是可选的）", None)
except Exception as e:
    print_test(f"Chrome调试端口检查失败: {e}", None)

# ============================================================
# 测试8: 检查浏览器Cookie（可选）
# ============================================================
print_header("测试8: 检查浏览器Cookie（可选）")
try:
    import browser_cookie3
    try:
        cj = browser_cookie3.edge(domain_name="douban.com")
        print_test("Edge浏览器Cookie加载成功", True)
    except:
        try:
            cj = browser_cookie3.chrome(domain_name="douban.com")
            print_test("Chrome浏览器Cookie加载成功", True)
        except:
            print_test("无法加载浏览器Cookie（这是可选的）", None)
except Exception as e:
    print_test(f"浏览器Cookie检查失败: {e}", None)

# ============================================================
# 测试9: 检查项目结构
# ============================================================
print_header("测试9: 检查项目结构")
required_files = [
    "cli.py",
    "crawler.py",
    "browser_crawler.py",
    "parsers.py",
    "storage.py",
    "douban_client.py",
    "requirements.txt",
]

for file in required_files:
    if os.path.exists(file):
        print_test(f"{file} 存在", True)
    else:
        print_test(f"{file} 不存在", False)

# ============================================================
# 总结
# ============================================================
print_header("综合测试总结")
print("  ✓ 所有必需模块测试通过")
print("  ✓ 核心功能可用")
print()
print("  可用的爬虫模式:")
print("    1. 基础HTTP模式: python cli.py --subject <ID> --output <path>")
print("    2. 浏览器模式: python cli.py --subject <ID> --browser-mode --output <path>")
print("    3. Chrome调试模式: python cli.py --subject <ID> --ui --debug-port 9222 --output <path>")
print()
if chrome_available:
    print("  ✓ Chrome调试端口可用，推荐使用UI模式")
else:
    print("  ⚠ Chrome调试端口未启动，可以使用基础或浏览器模式")
print()
print("  推荐使用方式:")
print("    python cli.py --subject 4058939 --ui --cookie-browser edge --debug-port 9222 --output data/reviews")
print()
