#!/usr/bin/env python3
"""
测试用户修改标志重置功能的完整工作流程
"""

import subprocess
import sys
import time

def run_command(cmd):
    """运行命令并返回输出"""
    print(f"\n🔧 执行命令: {cmd}")
    print("-" * 50)
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, 
                              cwd=r"D:\PROJECTS\Reminder")
        if result.stdout:
            print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        return result.returncode == 0
    except Exception as e:
        print(f"命令执行失败: {e}")
        return False

def check_config_flag():
    """检查配置文件中的 user_modified_filter 状态"""
    try:
        with open(r"/config.yaml", 'r', encoding='utf-8') as f:
            content = f.read()
            if 'user_modified_filter: true' in content:
                return True
            elif 'user_modified_filter: false' in content:
                return False
            else:
                return None
    except Exception as e:
        print(f"读取配置文件失败: {e}")
        return None

def test_workflow():
    """测试完整的工作流程"""
    print("=" * 70)
    print("🧪 测试用户修改标志重置功能的完整工作流程")
    print("=" * 70)
    
    # 1. 检查初始状态
    print("\n1️⃣ 检查初始状态")
    flag = check_config_flag()
    print(f"配置文件中 user_modified_filter = {flag}")
    
    # 2. 用户修改过滤器等级
    print("\n2️⃣ 用户修改过滤器等级")
    success = run_command(r"D:/PROJECTS/Reminder/.venv/Scripts/python.exe main.py filter level normal")
    if success:
        print("✅ 过滤器等级修改成功")
    
    # 检查标志是否被设置
    time.sleep(1)
    flag = check_config_flag()
    print(f"修改后配置文件中 user_modified_filter = {flag}")
    if flag:
        print("✅ 用户修改标志正确设置为 true")
    else:
        print("❌ 用户修改标志未正确设置")
    
    # 3. 查看静默时段状态（应该显示自动调整被禁用）
    print("\n3️⃣ 查看静默时段状态")
    run_command(r"D:/PROJECTS/Reminder/.venv/Scripts/python.exe main.py quiet status")
    
    # 4. 尝试普通的 enable（不应该重置标志）
    print("\n4️⃣ 尝试普通的 quiet enable")
    run_command(r"D:/PROJECTS/Reminder/.venv/Scripts/python.exe main.py quiet enable")
    
    # 检查标志是否保持
    time.sleep(1)
    flag = check_config_flag()
    print(f"普通 enable 后配置文件中 user_modified_filter = {flag}")
    if flag:
        print("✅ 用户修改标志正确保持为 true")
    else:
        print("❌ 用户修改标志意外被重置")
    
    # 5. 使用 --reset 选项
    print("\n5️⃣ 使用 quiet enable --reset 重置标志")
    run_command(r"D:/PROJECTS/Reminder/.venv/Scripts/python.exe main.py quiet enable --reset")
    
    # 检查标志是否被重置
    time.sleep(1)
    flag = check_config_flag()
    print(f"--reset 后配置文件中 user_modified_filter = {flag}")
    if not flag:
        print("✅ 用户修改标志正确重置为 false")
    else:
        print("❌ 用户修改标志未正确重置")
    
    # 6. 最终状态检查
    print("\n6️⃣ 最终状态检查")
    run_command(r"D:/PROJECTS/Reminder/.venv/Scripts/python.exe main.py quiet status")
    
    print("\n" + "=" * 70)
    print("🎯 测试完成")
    print("=" * 70)

if __name__ == "__main__":
    test_workflow()
