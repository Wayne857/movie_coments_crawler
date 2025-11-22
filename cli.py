import argparse
import os
from typing import Optional
import sys
import browser_cookie3

from crawler import crawl_subject_reviews


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--subject", required=True)
    p.add_argument("--output", default=None)
    p.add_argument("--cookie", default=None)
    p.add_argument("--cookie-browser", default=None)
    p.add_argument("--browser-mode", action="store_true")
    p.add_argument("--headless", action="store_true")
    p.add_argument("--proxy", default=None)
    p.add_argument("--max-pages", type=int, default=None)
    p.add_argument("--list-delay", default="1,2")
    p.add_argument("--detail-delay", default="2,4")
    p.add_argument("--sorts", default="hotest,new_score,time")
    p.add_argument("--concurrency", type=int, default=1)
    p.add_argument("--listen", action="store_true")
    p.add_argument("--debug-port", type=int, default=9222)
    p.add_argument("--poll-interval", type=float, default=2.0)
    p.add_argument("--listen-seconds", type=int, default=None)
    p.add_argument("--ui", action="store_true")
    args = p.parse_args()
    a1 = tuple(float(x) for x in str(args.list_delay).split(","))
    a2 = tuple(float(x) for x in str(args.detail_delay).split(","))
    cj = None
    if args.cookie_browser:
        name = str(args.cookie_browser).lower()
        try:
            if name == "chrome":
                cj = browser_cookie3.chrome(domain_name="douban.com")
            elif name == "edge":
                cj = browser_cookie3.edge(domain_name="douban.com")
            elif name == "firefox":
                cj = browser_cookie3.firefox(domain_name="douban.com")
            else:
                try:
                    cj = browser_cookie3.edge(domain_name="douban.com")
                except Exception:
                    try:
                        cj = browser_cookie3.chrome(domain_name="douban.com")
                    except Exception:
                        cj = browser_cookie3.firefox(domain_name="douban.com")
        except Exception:
            cj = None
    if args.ui:
        import threading
        import tkinter as tk
        from tkinter import ttk
        import tkinter.messagebox as mb
        from browser_crawler import listen_subject_reviews_debug
        root = tk.Tk()
        root.title("豆瓣影评监听")
        root.attributes("-topmost", True)
        root.geometry("350x250+50+50")  # 增大窗口确保所有控件可见
        
        # 设置DPI感知以避免缩放问题
        try:
            from ctypes import windll
            windll.shcore.SetProcessDpiAwareness(1)
        except:
            pass
        subj_var = tk.StringVar(value=str(args.subject))
        port_var = tk.StringVar(value=str(args.debug_port))
        status_var = tk.StringVar(value="就绪")
        auto_next_var = tk.BooleanVar(value=False)  # 自动下一页选项
        stop_evt = threading.Event()
        worker = {"t": None}
        prog_total = tk.IntVar(value=0)
        prog_done = tk.IntVar(value=0)
        q_events = []
        current_page_url = tk.StringVar(value="")  # 当前页面URL
        next_page_url = tk.StringVar(value="")  # 下一页URL
        def start_run():
            if worker["t"] and worker["t"].is_alive():
                return
            status_var.set("运行中")
            stop_evt.clear()
            def _do():
                print("[UI] 工作线程启动")
                try:
                    subject_id = subj_var.get()
                    debug_port_val = int(port_var.get() or args.debug_port)
                    print(f"[UI] 配置 - Subject: {subject_id}, DebugPort: {debug_port_val}, Output: {args.output}")
                    
                    name = str(args.cookie_browser or "edge").lower()
                    cj2 = None
                    print(f"[UI] 尝试加载 {name} 浏览器的Cookie...")
                    try:
                        if name == "edge":
                            cj2 = browser_cookie3.edge(domain_name="douban.com")
                            print(f"[UI] 成功加载Edge Cookie")
                        elif name == "chrome":
                            cj2 = browser_cookie3.chrome(domain_name="douban.com")
                            print(f"[UI] 成功加载Chrome Cookie")
                        elif name == "firefox":
                            cj2 = browser_cookie3.firefox(domain_name="douban.com")
                            print(f"[UI] 成功加载Firefox Cookie")
                    except Exception as e:
                        print(f"[UI] Cookie加载失败: {e}，继续执行...")
                        cj2 = None
                    
                    # 检查是否可以连接到 Chrome 调试端口
                    print(f"[UI] 检查 Chrome 调试端口是否可用...")
                    chrome_available = False
                    try:
                        import httpx
                        r = httpx.get(f"http://localhost:{debug_port_val}/json", timeout=3.0)
                        if r.status_code == 200:
                            chrome_available = True
                            print(f"[UI] Chrome 调试端口可用")
                        else:
                            print(f"[UI] Chrome 调试端口返回状态码: {r.status_code}")
                    except Exception as e:
                        print(f"[UI] Chrome 调试端口不可用: {e}")
                        print(f"[UI] 将使用传统浏览器模式进行爬取")
                    
                    def _cb(ev):
                        try:
                            q_events.append(ev)
                        except Exception:
                            pass
                    
                    if chrome_available:
                        print(f"[UI] 开始调用 listen_subject_reviews_debug (调试模式)")
                        from browser_crawler import listen_subject_reviews_debug
                        # 在调试模式下，优先使用用户提供的cookie，如果没有则使用浏览器cookie
                        cookie_to_use = args.cookie if args.cookie else None
                        cookiejar_to_use = cj2 if not args.cookie else None
                        listen_subject_reviews_debug(
                            subject=subject_id,
                            output_prefix=args.output,
                            cookie=cookie_to_use,
                            cookiejar=cookiejar_to_use,
                            debug_port=debug_port_val,
                            poll_interval=float(args.poll_interval),
                            list_delay=(a1[0], a1[1]),
                            detail_delay=(a2[0], a2[1]),
                            listen_seconds=None,
                            stop_event=stop_evt,
                            progress_cb=_cb,
                        )
                    else:
                        print(f"[UI] 开始调用 crawl_subject_reviews_browser (传统模式)")
                        from browser_crawler import crawl_subject_reviews_browser
                        crawl_subject_reviews_browser(
                            subject=subject_id,
                            output_prefix=args.output,
                            cookie=args.cookie,
                            max_pages=None,
                            sorts=["hotest", "new_score", "time"],
                            headless=False,
                            list_delay=(a1[0], a1[1]),
                            detail_delay=(a2[0], a2[1]),
                        )
                    print(f"[UI] 爬虫函数返回")
                except Exception as e:
                    print(f"[UI] 执行过程中出现异常: {e}")
                    import traceback
                    traceback.print_exc()
                finally:
                    print(f"[UI] 工作线程结束")
                    status_var.set("已停止")
            worker["t"] = threading.Thread(target=_do, daemon=True)
            worker["t"].start()
        def stop_run():
            stop_evt.set()
        
        def next_page():
            """手动跳转到下一页"""
            next_url_full = next_page_url.get()
            if not next_url_full or "下一页: " not in next_url_full:
                mb.showwarning("警告", "没有下一页")
                return
            # 提取实际的URL（去掉"下一页: "前缀）
            actual_url = next_url_full.replace("下一页: ", "")
            if not actual_url:
                mb.showwarning("警告", "下一页URL为空")
                return
            # 在新标签页中打开下一页
            try:
                import webbrowser
                webbrowser.open(actual_url)
                mb.showinfo("提示", "已在新标签页中打开下一页")
            except Exception as e:
                mb.showerror("错误", f"打开下一页失败: {e}")
        
        def exit_app():
            print("[调试] 点击退出按钮")
            stop_evt.set()
            try:
                if worker["t"]:
                    worker["t"].join(timeout=1.0)
            except Exception:
                pass
            root.destroy()
        frm = tk.Frame(root)
        frm.pack(fill="both", expand=True)
        tk.Label(frm, text="Subject ID").pack(anchor="w")
        tk.Entry(frm, textvariable=subj_var).pack(fill="x")
        tk.Label(frm, text="调试端口").pack(anchor="w")
        tk.Entry(frm, textvariable=port_var).pack(fill="x")
        tk.Label(frm, textvariable=status_var, fg="green").pack(anchor="w")
        pb = ttk.Progressbar(frm, mode="determinate", maximum=100)
        pb.pack(fill="x")
        prog_label = tk.Label(frm, text="就绪")
        prog_label.pack(anchor="w")
        # 添加当前页面和下一页URL显示
        tk.Label(frm, textvariable=current_page_url, fg="blue", font=("", 8)).pack(anchor="w")
        tk.Label(frm, textvariable=next_page_url, fg="purple", font=("", 8)).pack(anchor="w")
        # 添加全自动选项
        tk.Checkbutton(frm, text="全自动模式", variable=auto_next_var).pack(anchor="w")
        btns = tk.Frame(frm)
        btns.pack(fill="x", pady=5)
        
        # 创建按钮并确保它们有足够空间
        print("[调试] 创建按钮...")
        btn_start = tk.Button(btns, text="开始", command=start_run, width=6)
        btn_stop = tk.Button(btns, text="停止", command=stop_run, width=6)
        btn_next = tk.Button(btns, text="下一页", command=next_page, width=8)
        btn_exit = tk.Button(btns, text="退出", command=exit_app, width=6)
        print("[调试] 按钮创建完成")
        
        # 使用pack确保所有按钮都可见
        print("[调试] 布局按钮...")
        btn_start.pack(side="left", expand=True, fill="both", padx=1)
        btn_stop.pack(side="left", expand=True, fill="both", padx=1)
        btn_next.pack(side="left", expand=True, fill="both", padx=1)
        btn_exit.pack(side="left", expand=True, fill="both", padx=1)
        print("[调试] 按钮布局完成")
        def _start_move(event):
            root._x = event.x
            root._y = event.y
        def _on_move(event):
            try:
                dx = event.x_root - root._x
                dy = event.y_root - root._y
                root.geometry("+%d+%d" % (dx, dy))
            except Exception:
                pass
        
        # 添加窗口配置事件用于调试
        def on_window_configure(event):
            print(f"[调试] 窗口大小: {root.winfo_width()}x{root.winfo_height()}")
            print(f"[调试] 窗口位置: {root.winfo_x()}, {root.winfo_y()}")
        
        root.bind("<Configure>", on_window_configure)
        root.bind("<Button-1>", _start_move)
        root.bind("<B1-Motion>", _on_move)
        def _pump():
            try:
                while q_events:
                    ev = q_events.pop(0)
                    t = ev.get("type")
                    if t == "page_start":
                        total = int(ev.get("total") or 0)
                        if total <= 0:
                            total = 1
                        pb.configure(maximum=total)
                        pb.configure(value=0)
                        prog_label.configure(text=f"本页影评 0/{total}")
                        # 更新当前页面URL
                        current_url = ev.get("url", "")
                        current_page_url.set(f"当前: {current_url}")
                    elif t == "item_progress":
                        val = int(pb["value"]) + 1
                        pb.configure(value=val)
                        total = int(pb["maximum"])
                        prog_label.configure(text=f"本页影评 {val}/{total}")
                    elif t == "page_done":
                        total = int(pb["maximum"]) or 0
                        prog_label.configure(text=f"本页完成 {total}/{total}")
                        # 更新下一页URL
                        current_url = ev.get("url", "")
                        if current_url:
                            # 解析当前URL并生成下一页URL
                            import re
                            start_match = re.search(r'start=(\d+)', current_url)
                            if start_match:
                                current_start = int(start_match.group(1))
                                next_start = current_start + 20
                                next_url = re.sub(r'start=\d+', f'start={next_start}', current_url)
                                next_page_url.set(f"下一页: {next_url}")
                                # 如果启用了全自动模式，自动打开下一页
                                if auto_next_var.get():
                                    try:
                                        import webbrowser
                                        webbrowser.open(next_url)  # 使用不带前缀的URL
                                        status_var.set("自动跳转下一页")
                                        root.after(1000, lambda: status_var.set("运行中"))
                                    except Exception as e:
                                        print(f"自动跳转失败: {e}")
                            else:
                                next_page_url.set("")
            except Exception as e:
                print(f"事件处理错误: {e}")
            root.after(200, _pump)
        _pump()
        root.mainloop()
        stats = {"pages": 0, "new_reviews": 0}
    elif args.listen:
        from browser_crawler import listen_subject_reviews_debug
        stats = listen_subject_reviews_debug(
            subject=args.subject,
            output_prefix=args.output,
            cookie=args.cookie,
            cookiejar=cj,
            debug_port=int(args.debug_port),
            poll_interval=float(args.poll_interval),
            list_delay=(a1[0], a1[1]),
            detail_delay=(a2[0], a2[1]),
            listen_seconds=args.listen_seconds,
            stop_event=None,
        )
    elif args.browser_mode:
        from browser_crawler import crawl_subject_reviews_browser
        stats = crawl_subject_reviews_browser(
            subject=args.subject,
            output_prefix=args.output,
            cookie=args.cookie,
            max_pages=args.max_pages,
            sorts=[s.strip() for s in str(args.sorts).split(",") if s.strip()],
            headless=bool(args.headless),
            list_delay=(a1[0], a1[1]),
            detail_delay=(a2[0], a2[1]),
        )
    else:
        stats = crawl_subject_reviews(
            subject=args.subject,
            output_prefix=args.output,
            cookie=args.cookie,
            cookiejar=cj,
            proxy=args.proxy,
            max_pages=args.max_pages,
            list_delay=(a1[0], a1[1]),
            detail_delay=(a2[0], a2[1]),
            sorts=[s.strip() for s in str(args.sorts).split(",") if s.strip()],
            concurrency=int(args.concurrency),
        )
    print("pages=", stats["pages"], "new_reviews=", stats["new_reviews"])


if __name__ == "__main__":
    main()