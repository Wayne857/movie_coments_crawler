@echo off
REM 豆瓣影评爬虫 - Chrome调试模式启动脚本
REM 
REM 使用方法：
REM   1. 双击此脚本启动Chrome调试模式
REM   2. 在新窗口中输入影评ID（如：4058939）
REM   3. 程序会自动启动UI悬浮窗
REM   4. 在Chrome中打开影评页面，然后点击"开始"按钮

echo ======================================================================
echo 豆瓣影评爬虫 - Chrome调试模式
echo ======================================================================
echo.

REM 检查Chrome是否已经在调试模式下运行
curl -s http://localhost:9222/json >nul 2>&1
if %errorlevel% == 0 (
    echo [检查] Chrome调试端口已经在运行
    goto :start_crawler
)

echo [启动] 正在启动Chrome调试模式...
start chrome.exe --remote-debugging-port=9222
echo [等待] 等待Chrome启动... (5秒)
timeout /t 5 /nobreak >nul

:start_crawler
echo.
echo [提示] Chrome已启动，请在浏览器中登录豆瓣
echo.
set /p SUBJECT_ID="请输入影评Subject ID (如 4058939): "

if "%SUBJECT_ID%"=="" (
    echo [错误] Subject ID不能为空
    pause
    exit /b 1
)

echo.
echo [启动] 正在启动爬虫UI...
echo [提示] 请在Chrome中打开页面: https://movie.douban.com/subject/%SUBJECT_ID%/reviews
echo [提示] 然后在UI窗口中点击"开始"按钮
echo.

python cli.py --subject %SUBJECT_ID% --ui --cookie-browser edge --debug-port 9222 --output data/douban_reviews_%SUBJECT_ID%

echo.
echo [完成] 爬虫已结束
pause
