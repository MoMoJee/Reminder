#!/usr/bin/env python3
"""
验证自动恢复功能的完整性测试
"""

import time
import subprocess
import sys
from datetime import datetime, timedelta

def run_command(cmd):
    """运行命令并返回结果"""
    print(f"\n> {cmd}")
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"❌ 命令失败 (返回码: {result.returncode})")
        if result.stderr:
            print(f"错误: {result.stderr}")
    else:
        print("✓ 命令执行成功")
    if result.stdout:
        print(result.stdout.strip())
    return result.returncode == 0

def verify_auto_restore():
    """验证自动恢复功能"""
    print("=== 验证守护进程自动恢复队列通知功能 ===")
    
    # 1. 停止任何运行中的守护进程
    print("\n1. 停止守护进程...")
    run_command("python main.py stop")
    
    # 2. 设置过滤级别为 HIGH，这样会过滤掉 DEBUG/LOW 级别的通知
    print("\n2. 设置过滤级别为 HIGH...")
    if not run_command("python main.py filter level high"):
        print("❌ 设置过滤级别失败")
        return False
    
    # 3. 创建一个 DEBUG 级别的测试提醒
    print("\n3. 创建一个 DEBUG 级别的测试提醒...")
    trigger_time = (datetime.now() + timedelta(seconds=8)).strftime("%Y-%m-%d %H:%M:%S")
    if not run_command(f'python main.py create "验证测试提醒" -t "{trigger_time}" --priority debug'):
        print("❌ 创建提醒失败")
        return False
    
    # 4. 启动守护进程并等待提醒被过滤
    print("\n4. 启动守护进程并等待提醒被过滤...")
    daemon_process = subprocess.Popen("python main.py daemon", shell=True, 
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    
    # 等待提醒被触发和过滤
    print("等待 12 秒...")
    time.sleep(12)
    
    # 5. 停止守护进程
    print("\n5. 停止守护进程...")
    daemon_process.terminate()
    time.sleep(2)
    run_command("python main.py stop")
    
    # 6. 检查队列中是否有被过滤的通知
    print("\n6. 检查队列状态...")
    result = subprocess.run("python main.py queue status", shell=True, capture_output=True, text=True)
    if "队列为空" in result.stdout:
        print("❌ 队列应该包含被过滤的通知，但队列为空")
        return False
    elif "验证测试提醒" in result.stdout:
        print("✓ 队列中包含被过滤的通知")
    else:
        print("❌ 无法确定队列状态")
        print(result.stdout)
        return False
    
    # 7. 更改过滤级别为 DEBUG（允许所有级别）
    print("\n7. 更改过滤级别为 DEBUG...")
    if not run_command("python main.py filter level debug"):
        print("❌ 设置过滤级别失败")
        return False
    
    # 8. 重启守护进程
    print("\n8. 重启守护进程（应该自动恢复队列通知）...")
    daemon_process = subprocess.Popen("python main.py daemon", shell=True, 
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    
    # 等待自动恢复
    print("等待 3 秒进行自动恢复...")
    time.sleep(3)
    
    # 9. 检查队列是否已清空
    print("\n9. 检查队列状态（应该为空）...")
    result = subprocess.run("python main.py queue status", shell=True, capture_output=True, text=True)
    if "队列为空" in result.stdout:
        print("✓ 队列已清空，通知已自动恢复")
        success = True
    else:
        print("❌ 队列仍有内容，自动恢复可能失败")
        print(result.stdout)
        success = False
    
    # 10. 停止守护进程
    print("\n10. 停止守护进程...")
    daemon_process.terminate()
    time.sleep(2)
    run_command("python main.py stop")
    
    return success

if __name__ == "__main__":
    success = verify_auto_restore()
    if success:
        print("\n🎉 自动恢复功能验证成功！")
        sys.exit(0)
    else:
        print("\n❌ 自动恢复功能验证失败！")
        sys.exit(1)
