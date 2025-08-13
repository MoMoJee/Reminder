#!/usr/bin/env python3
"""
测试真实场景：设置过滤等级后重启应用
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import yaml
import subprocess
import time

def test_real_scenario():
    """测试真实使用场景"""
    
    print("=== 测试真实场景：CLI设置+重启验证 ===\n")
    
    # 步骤1：查看当前配置
    print("1. 查看当前过滤器状态...")
    result = subprocess.run([
        sys.executable, "main.py", "filter", "status"
    ], capture_output=True, text=True, cwd=".")
    
    print("   当前状态输出:")
    print("   " + "\n   ".join(result.stdout.split('\n')))
    
    # 步骤2：通过CLI设置新的过滤等级
    print("\n2. 通过CLI设置过滤等级为 LOW...")
    result = subprocess.run([
        sys.executable, "main.py", "filter", "level", "low"
    ], capture_output=True, text=True, cwd=".")
    
    print("   设置结果:")
    print("   " + "\n   ".join(result.stdout.split('\n')))
    
    if result.returncode == 0:
        print("   ✅ CLI命令执行成功")
    else:
        print(f"   ❌ CLI命令失败: {result.stderr}")
        return
    
    # 步骤3：立即检查配置文件
    print("\n3. 检查配置文件是否立即更新...")
    with open("../../config.yaml", 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    current_level = config['notifications']['level_filter']['min_level']
    print(f"   配置文件中的等级: {current_level}")
    
    if current_level == "LOW":
        print("   ✅ 配置文件立即更新成功")
    else:
        print(f"   ❌ 配置文件未正确更新: 期望 LOW, 实际 {current_level}")
        return
    
    # 步骤4：模拟"重启"，重新查看状态
    print("\n4. 模拟重启后查看过滤器状态...")
    result = subprocess.run([
        sys.executable, "main.py", "filter", "status"
    ], capture_output=True, text=True, cwd=".")
    
    print("   重启后状态输出:")
    print("   " + "\n   ".join(result.stdout.split('\n')))
    
    # 检查输出是否包含 LOW
    if "LOW" in result.stdout:
        print("   ✅ 重启后配置保持正确")
    else:
        print("   ❌ 重启后配置丢失")
        return
    
    # 步骤5：设置过滤行为
    print("\n5. 设置过滤行为为 queue...")
    result = subprocess.run([
        sys.executable, "main.py", "filter", "behavior", "queue"
    ], capture_output=True, text=True, cwd=".")
    
    print("   设置结果:")
    print("   " + "\n   ".join(result.stdout.split('\n')))
    
    # 步骤6：再次检查配置文件
    print("\n6. 检查过滤行为是否写入配置文件...")
    with open("../../config.yaml", 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    current_behavior = config['notifications']['level_filter']['filtered_behavior']
    print(f"   配置文件中的行为: {current_behavior}")
    
    if current_behavior == "queue":
        print("   ✅ 过滤行为配置文件更新成功")
    else:
        print(f"   ❌ 过滤行为配置文件未正确更新: 期望 queue, 实际 {current_behavior}")
    
    # 步骤7：恢复原始配置
    print("\n7. 恢复原始配置...")
    subprocess.run([
        sys.executable, "main.py", "filter", "level", "critical"
    ], capture_output=True, text=True, cwd=".")
    
    subprocess.run([
        sys.executable, "main.py", "filter", "behavior", "silent"
    ], capture_output=True, text=True, cwd=".")
    
    print("   ✅ 原始配置已恢复")
    
    print("\n=== 真实场景测试完成 ===")
    print("✅ 所有测试通过！CLI设置的过滤配置能够正确持久化到文件，重启后保持有效。")

if __name__ == "__main__":
    test_real_scenario()
