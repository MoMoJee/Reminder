@echo off
echo 智能提醒器示例运行脚本
echo ========================

echo 当前目录: %CD%
echo.

echo 选择运行模式:
echo 1. 快速测试 (验证基本功能)
echo 2. 功能演示 (完整功能展示)
echo 3. 守护进程模式 (后台运行)
echo 4. CLI交互模式
echo.

set /p choice="请输入选择 (1-4): "

if "%choice%"=="1" (
    echo 运行快速测试...
    uv run python quick_test.py
) else if "%choice%"=="2" (
    echo 运行功能演示...
    uv run python examples.py
) else if "%choice%"=="3" (
    echo 启动守护进程模式...
    echo 按 Ctrl+C 停止
    uv run python main.py
) else if "%choice%"=="4" (
    echo 启动CLI交互模式...
    uv run python main.py --help
    echo.
    echo 常用CLI命令示例:
    echo uv run python main.py add "测试提醒" --content "这是一个测试" --minutes 2
    echo uv run python main.py list
    echo uv run python main.py stats
) else (
    echo 无效选择
)

pause
