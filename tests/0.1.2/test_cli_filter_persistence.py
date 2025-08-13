#!/usr/bin/env python3
"""
测试CLI过滤命令的配置持久化
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.database import ReminderDatabase
from reminder.improved_notifier import ImprovedWindowsNotifier
from reminder.scheduler import SchedulerEngine
from reminder.cli import ReminderCLI
import yaml
import argparse

def test_cli_filter_commands():
    """测试CLI过滤命令"""
    
    print("=== 测试CLI过滤命令配置持久化 ===\n")
    
    # 读取原始配置
    print("1. 读取原始配置...")
    with open("../../config.yaml", 'r', encoding='utf-8') as f:
        original_config = yaml.safe_load(f)
    
    original_min_level = original_config['notifications']['level_filter']['min_level']
    original_behavior = original_config['notifications']['level_filter']['filtered_behavior']
    
    print(f"   原始最低等级: {original_min_level}")
    print(f"   原始过滤行为: {original_behavior}")
    
    # 创建CLI实例
    print("\n2. 创建CLI实例...")
    
    # 初始化数据库和调度器
    db = ReminderDatabase("test_cli_filter.sqlite")
    notifier = ImprovedWindowsNotifier()
    scheduler = SchedulerEngine(db, notifier, "../../config.yaml")
    
    cli = ReminderCLI(db)
    cli.scheduler = scheduler
    
    print("   调度器已初始化")
    
    # 测试设置过滤等级
    print("\n3. 测试CLI设置过滤等级...")
    
    # 模拟命令行参数
    args = argparse.Namespace()
    args.min_level = 'normal'
    
    cli.set_filter_level(args)
    
    # 检查配置文件是否更新
    with open("../../config.yaml", 'r', encoding='utf-8') as f:
        updated_config = yaml.safe_load(f)
    
    written_level = updated_config['notifications']['level_filter']['min_level']
    print(f"   配置文件中的新等级: {written_level}")
    
    if written_level == 'NORMAL':
        print("   ✅ CLI等级设置成功写入配置文件")
    else:
        print(f"   ❌ CLI等级设置写入失败: 期望 NORMAL, 实际 {written_level}")
    
    # 测试设置过滤行为
    print("\n4. 测试CLI设置过滤行为...")
    
    args.behavior = 'log_only'
    cli.set_filter_behavior(args)
    
    # 检查配置文件是否更新
    with open("../../config.yaml", 'r', encoding='utf-8') as f:
        updated_config = yaml.safe_load(f)
    
    written_behavior = updated_config['notifications']['level_filter']['filtered_behavior']
    print(f"   配置文件中的新行为: {written_behavior}")
    
    if written_behavior == 'log_only':
        print("   ✅ CLI行为设置成功写入配置文件")
    else:
        print(f"   ❌ CLI行为设置写入失败: 期望 log_only, 实际 {written_behavior}")
    
    # 测试查看过滤状态
    print("\n5. 测试CLI查看过滤状态...")
    cli.show_filter_status(args)
    
    # 恢复原始配置
    print("\n6. 恢复原始配置...")
    from reminder.models import NotificationLevel
    from reminder.notification_filter import FilteredBehavior
    
    args.min_level = original_min_level.lower()
    args.behavior = original_behavior
    
    cli.set_filter_level(args)
    cli.set_filter_behavior(args)
    
    # 验证恢复
    with open("../../config.yaml", 'r', encoding='utf-8') as f:
        restored_config = yaml.safe_load(f)
    
    restored_level = restored_config['notifications']['level_filter']['min_level']
    restored_behavior = restored_config['notifications']['level_filter']['filtered_behavior']
    
    print(f"   恢复后的等级: {restored_level}")
    print(f"   恢复后的行为: {restored_behavior}")
    
    if (restored_level == original_min_level and 
        restored_behavior == original_behavior):
        print("   ✅ CLI配置恢复成功")
    else:
        print("   ❌ CLI配置恢复失败")
    
    print("\n=== CLI过滤命令测试完成 ===")

if __name__ == "__main__":
    test_cli_filter_commands()
