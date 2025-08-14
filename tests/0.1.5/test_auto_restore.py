#!/usr/bin/env python3
"""
测试守护进程自动恢复队列通知的功能
"""

import time
import subprocess
import sys
from datetime import datetime, timedelta

def run_command(cmd, wait=True):
    """运行命令并返回结果"""
    print(f"执行命令: {cmd}")
    if wait:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        print(f"返回码: {result.returncode}")
        if result.stdout:
            print(f"输出: {result.stdout}")
        if result.stderr:
            print(f"错误: {result.stderr}")
        return result
    else:
        subprocess.Popen(cmd, shell=True)
        return None

def test_queue_auto_restore():
    """测试队列自动恢复功能"""
    print("=== 测试守护进程自动恢复队列通知功能 ===")
    
    # 1. 停止守护进程（如果正在运行）
    print("\n1. 停止守护进程...")
    run_command("python main.py stop")
    time.sleep(2)
    
    # 2. 设置过滤级别为 CRITICAL，这样会过滤掉 DEBUG 级别的通知
    print("\n2. 设置过滤级别为 CRITICAL...")
    run_command("python main.py filter level critical")
    
    # 3. 创建一个 DEBUG 级别的测试提醒
    print("\n3. 创建一个 DEBUG 级别的测试提醒...")
    trigger_time = (datetime.now() + timedelta(seconds=10)).strftime("%Y-%m-%d %H:%M:%S")
    run_command(f'python main.py create "自动恢复测试提醒" -t "{trigger_time}" --priority debug')
    
    # 4. 启动守护进程
    print("\n4. 启动守护进程...")
    daemon_process = subprocess.Popen("python main.py daemon", shell=True)
    
    # 5. 等待提醒被触发并被过滤到队列
    print("\n5. 等待 15 秒让提醒被触发并过滤...")
    time.sleep(15)
    
    # 6. 检查队列状态
    print("\n6. 检查队列状态...")
    run_command("python main.py queue status")
    
    # 7. 停止守护进程
    print("\n7. 停止守护进程...")
    daemon_process.terminate()
    time.sleep(2)
    run_command("python main.py stop")
    
    # 8. 更改过滤级别为 DEBUG（更低的过滤级别）
    print("\n8. 更改过滤级别为 DEBUG...")
    run_command("python main.py filter level debug")
    
    # 9. 重启守护进程，应该自动恢复队列通知
    print("\n9. 重启守护进程（应该自动恢复队列通知）...")
    daemon_process = subprocess.Popen("python main.py daemon", shell=True)
    
    # 10. 等待并检查队列状态
    print("\n10. 等待 5 秒并检查队列状态...")
    time.sleep(5)
    run_command("python main.py queue status")
    
    # 11. 停止守护进程
    print("\n11. 停止守护进程...")
    daemon_process.terminate()
    time.sleep(2)
    run_command("python main.py stop")
    
    print("\n=== 测试完成 ===")
    print("请检查上述输出，确认:")
    print("1. 在步骤6中，队列应该包含1个被过滤的通知")
    print("2. 在步骤10中，队列应该为空（通知已自动恢复）")

if __name__ == "__main__":
    test_queue_auto_restore()
