#!/usr/bin/env python3
"""
测试通知过滤器配置文件写入功能
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.models import NotificationLevel
from reminder.notification_filter import NotificationLevelFilter, FilteredBehavior
from reminder.database import ReminderDatabase
import yaml

def test_config_persistence():
    """测试配置持久化功能"""
    
    print("=== 测试通知过滤器配置持久化 ===\n")
    
    # 读取当前配置文件状态
    print("1. 读取当前配置文件状态...")
    with open("../../config.yaml", 'r', encoding='utf-8') as f:
        original_config = yaml.safe_load(f)
    
    original_min_level = original_config['notifications']['level_filter']['min_level']
    original_behavior = original_config['notifications']['level_filter']['filtered_behavior']
    
    print(f"   原始最低等级: {original_min_level}")
    print(f"   原始过滤行为: {original_behavior}")
    
    # 创建过滤器实例
    print("\n2. 创建过滤器实例...")
    db = ReminderDatabase("test_config.sqlite")
    filter = NotificationLevelFilter("../../config.yaml", db)
    
    print(f"   加载的最低等级: {filter.config.min_level.name}")
    print(f"   加载的过滤行为: {filter.config.filtered_behavior.value}")
    
    # 测试更新等级
    print("\n3. 测试更新过滤等级...")
    new_level = NotificationLevel.HIGH
    filter.update_filter_level(new_level)
    
    # 立即重新读取配置文件，检查是否已写入
    with open("../../config.yaml", 'r', encoding='utf-8') as f:
        updated_config = yaml.safe_load(f)
    
    written_level = updated_config['notifications']['level_filter']['min_level']
    print(f"   配置文件中的新等级: {written_level}")
    
    if written_level == new_level.name:
        print("   ✅ 等级更新成功写入配置文件")
    else:
        print(f"   ❌ 等级写入失败: 期望 {new_level.name}, 实际 {written_level}")
    
    # 测试更新行为
    print("\n4. 测试更新过滤行为...")
    new_behavior = FilteredBehavior.QUEUE
    filter.set_filtered_behavior(new_behavior)
    
    # 重新读取配置文件
    with open("../../config.yaml", 'r', encoding='utf-8') as f:
        updated_config = yaml.safe_load(f)
    
    written_behavior = updated_config['notifications']['level_filter']['filtered_behavior']
    print(f"   配置文件中的新行为: {written_behavior}")
    
    if written_behavior == new_behavior.value:
        print("   ✅ 行为更新成功写入配置文件")
    else:
        print(f"   ❌ 行为写入失败: 期望 {new_behavior.value}, 实际 {written_behavior}")
    
    # 测试重新加载配置
    print("\n5. 测试重新加载配置...")
    new_filter = NotificationLevelFilter("../../config.yaml", db)
    
    print(f"   重新加载的等级: {new_filter.config.min_level.name}")
    print(f"   重新加载的行为: {new_filter.config.filtered_behavior.value}")
    
    if (new_filter.config.min_level == new_level and 
        new_filter.config.filtered_behavior == new_behavior):
        print("   ✅ 配置重新加载成功，设置已持久化")
    else:
        print("   ❌ 配置重新加载失败，设置未正确持久化")
    
    # 恢复原始配置
    print("\n6. 恢复原始配置...")
    original_level = NotificationLevel[original_min_level]
    original_behavior_enum = FilteredBehavior(original_behavior)
    
    filter.update_filter_level(original_level)
    filter.set_filtered_behavior(original_behavior_enum)
    
    # 验证恢复
    with open("../../config.yaml", 'r', encoding='utf-8') as f:
        restored_config = yaml.safe_load(f)
    
    restored_level = restored_config['notifications']['level_filter']['min_level']
    restored_behavior = restored_config['notifications']['level_filter']['filtered_behavior']
    
    print(f"   恢复后的等级: {restored_level}")
    print(f"   恢复后的行为: {restored_behavior}")
    
    if (restored_level == original_min_level and 
        restored_behavior == original_behavior):
        print("   ✅ 原始配置恢复成功")
    else:
        print("   ❌ 原始配置恢复失败")
    
    print("\n=== 配置持久化测试完成 ===")

if __name__ == "__main__":
    test_config_persistence()
