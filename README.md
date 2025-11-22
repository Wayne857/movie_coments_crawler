# 豆瓣影评爬虫

一个功能完整的豆瓣电影影评爬虫，支持多种爬取模式，包括基础HTTP爬取、浏览器自动化和Chrome调试端口监听。

## 功能特性

- ✅ **三种爬取模式**：基础HTTP、Selenium浏览器、Chrome调试端口
- ✅ **智能模式切换**：自动检测Chrome调试端口可用性，失败时切换到浏览器模式
- ✅ **Cookie支持**：支持手动Cookie和浏览器Cookie自动提取
- ✅ **悬浮窗UI**：实时显示爬取进度和状态
- ✅ **并发爬取**：支持多线程并发提取详情页
- ✅ **增量爬取**：自动跳过已爬取的影评
- ✅ **数据持久化**：JSONL格式存储，便于追加和分析

## 项目结构

```
.
├── cli.py              # 命令行入口，支持UI模式
├── crawler.py          # 基础HTTP爬虫
├── browser_crawler.py  # 浏览器爬虫和Chrome调试模式
├── parsers.py          # HTML解析器
├── storage.py          # 数据存储
├── douban_client.py    # HTTP客户端
└── requirements.txt    # 依赖清单
```

## 安装依赖

```bash
pip install -r requirements.txt
```

依赖包：
- httpx==0.27.2
- parsel==1.9.1
- python-dateutil==2.9.0.post0
- tqdm==4.66.4
- browser-cookie3==0.19.1
- selenium==4.24.0
- websocket-client

## 使用方法

### 1. 基础HTTP模式（推荐用于大量爬取）

```bash
python cli.py --subject 4058939 --output data/reviews
```

可选参数：
- `--cookie "your_cookie_here"` - 手动提供Cookie
- `--cookie-browser edge` - 自动从浏览器提取Cookie（支持edge/chrome/firefox）
- `--max-pages 10` - 限制爬取页数
- `--concurrency 3` - 并发线程数
- `--sorts hotest,new_score,time` - 排序方式

### 2. 浏览器自动化模式

```bash
python cli.py --subject 4058939 --browser-mode --output data/reviews
```

可选参数：
- `--headless` - 无头模式运行
- `--cookie "your_cookie_here"` - 提供Cookie

### 3. Chrome调试模式 + UI悬浮窗（推荐用于手动配合）

**步骤1：启动Chrome调试模式**

Windows PowerShell:
```powershell
chrome.exe --remote-debugging-port=9222
```

Windows CMD:
```cmd
start chrome.exe --remote-debugging-port=9222
```

**步骤2：运行爬虫UI**

```bash
python cli.py --subject 4058939 --ui --cookie-browser edge --debug-port 9222 --output data/reviews
```

**步骤3：手动操作**
1. 在Chrome中打开影评页面：`https://movie.douban.com/subject/4058939/reviews`
2. 登录豆瓣账号（如需要）
3. 点击UI窗口的"开始"按钮
4. 爬虫自动提取当前页面的影评
5. 翻页后继续爬取，或勾选"全自动模式"让程序自动翻页

UI功能：
- **开始/停止**：控制爬虫运行
- **下一页**：手动在浏览器中打开下一页
- **全自动模式**：爬完一页自动打开下一页
- **进度条**：实时显示当前页的爬取进度

### 4. 智能模式（自动切换）

如果Chrome调试端口不可用，程序会自动切换到传统浏览器模式：

```bash
# 即使Chrome没有以调试模式启动，也会自动切换到浏览器模式
python cli.py --subject 4058939 --ui --cookie-browser edge --output data/reviews
```

## Cookie获取方法

### 方法1：从浏览器自动提取（推荐）

```bash
--cookie-browser edge   # 或 chrome, firefox
```

### 方法2：手动复制Cookie

1. 打开Chrome浏览器
2. 登录豆瓣
3. 按F12打开开发者工具
4. 切换到Network标签
5. 刷新页面
6. 点击任意请求，找到Request Headers中的Cookie
7. 复制完整Cookie字符串

```bash
python cli.py --subject 4058939 --cookie "bid=xxx; dbcl2=xxx; ck=xxx" --output data/reviews
```

## 输出格式

数据保存为JSONL格式（每行一个JSON对象）：

```json
{
  "movie_subject_id": "4058939",
  "review_id": "12345678",
  "url": "https://movie.douban.com/review/12345678/",
  "title": "影评标题",
  "author_name": "作者名",
  "author_url": "https://www.douban.com/people/xxx/",
  "rating": "5",
  "votes_useful": "123",
  "publish_date": "2023-01-15",
  "content": "影评正文内容...",
  "crawl_ts": 1700000000
}
```

## 常见问题

### Q1: Chrome调试端口返回502错误

**原因**：Chrome未以调试模式启动或端口号不正确

**解决方案**：
1. 确保Chrome完全关闭
2. 使用命令启动：`chrome.exe --remote-debugging-port=9222`
3. 或者让程序自动切换到浏览器模式

### Q2: 显示未登录状态

**原因**：Cookie无效或未正确传递

**解决方案**：
1. 使用 `--cookie` 手动提供最新Cookie
2. 使用 `--cookie-browser` 自动从浏览器提取
3. 在调试模式下，确保在Chrome中已登录豆瓣

### Q3: 爬虫无法开始

**原因**：未找到影评页面

**解决方案**：
1. 在Chrome中手动打开影评页面
2. 确保URL格式正确：`https://movie.douban.com/subject/{ID}/reviews`
3. 检查控制台日志了解详细错误信息

### Q4: 如何限制爬取数量

使用 `--max-pages` 参数：
```bash
python cli.py --subject 4058939 --max-pages 5 --output data/reviews
```

## 测试

运行综合测试检查所有功能：

```bash
python comprehensive_test.py
```

测试内容：
- Python版本检查
- 依赖包检查
- 核心模块导入
- 解析器功能
- 存储功能
- Chrome调试端口检测
- 浏览器Cookie检测

## 技术细节

### 并发机制

- 基础HTTP模式：使用ThreadPoolExecutor实现多线程并发
- Chrome调试模式：使用concurrent.futures并发处理详情页（最多5个并发）

### 重试机制

- WebSocket连接：3次重试，每次间隔2秒
- HTTP请求：可配置重试次数和退避策略
- HTML获取：每页3次重试

### 反爬措施

- 随机User-Agent
- 可配置延迟时间
- 自动Cookie管理
- Referer头设置

## 许可证

MIT License

## 贡献

欢迎提交Issue和Pull Request！

## 更新日志

### v1.0.0 (2024)
- 初始版本发布
- 支持三种爬取模式
- UI悬浮窗功能
- 智能模式切换
- 并发爬取优化
