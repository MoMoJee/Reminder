#!/usr/bin/env python3
"""验证配置加载的一致性"""

import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.config_manager import ConfigManager
from reminder.improved_notifier import ImprovedWindowsNotifier

def verify_config_consistency():
    """验证配置加载的一致性"""
    print("🔍 验证配置加载的一致性")
    print("=" * 40)
    
    # 1. 直接从ConfigManager加载
    config_manager = ConfigManager()
    raw_config = config_manager._raw_config
    
    print("📋 ConfigManager原始配置:")
    notifications_config = raw_config.get('notifications', {})
    format_config = notifications_config.get('format', {})
    
    print(f"  notifications.format存在: {'是' if format_config else '否'}")
    if format_config:
        print(f"  确认提示配置: {format_config.get('confirmation_prompt', {})}")
        print(f"  图标配置: {format_config.get('priority_icons', {})}")
    
    # 2. 通过ImprovedWindowsNotifier加载
    notifier = ImprovedWindowsNotifier()
    notifier_config = notifier.config
    notifier_format = notifier_config.get('format', {})
    
    print(f"\n🔔 通知器配置:")
    print(f"  format存在: {'是' if notifier_format else '否'}")
    if notifier_format:
        print(f"  确认提示配置: {notifier_format.get('confirmation_prompt', {})}")
        print(f"  图标配置: {notifier_format.get('priority_icons', {})}")
    
    # 3. 比较一致性
    print(f"\n🔍 一致性检查:")
    
    # 检查确认提示配置
    cm_prompt = format_config.get('confirmation_prompt', {})
    notifier_prompt = notifier_format.get('confirmation_prompt', {})
    
    print(f"  确认提示配置一致: {'✅' if cm_prompt == notifier_prompt else '❌'}")
    if cm_prompt != notifier_prompt:
        print(f"    ConfigManager: {cm_prompt}")
        print(f"    通知器: {notifier_prompt}")
    
    # 检查图标配置
    cm_icons = format_config.get('priority_icons', {})
    notifier_icons = notifier_format.get('priority_icons', {})
    
    print(f"  图标配置一致: {'✅' if cm_icons == notifier_icons else '❌'}")
    if cm_icons != notifier_icons:
        print(f"    ConfigManager: {cm_icons}")
        print(f"    通知器: {notifier_icons}")
    
    # 4. 检查配置文件时间戳
    import os
    config_path = "../../config.yaml"
    if os.path.exists(config_path):
        mtime = os.path.getmtime(config_path)
        import datetime
        mod_time = datetime.datetime.fromtimestamp(mtime)
        print(f"\n📅 配置文件修改时间: {mod_time}")
    
    # 5. 检查具体的配置值
    print(f"\n📝 具体配置值:")
    print(f"  CRITICAL图标: {notifier_icons.get('CRITICAL', '未设置')}")
    print(f"  确认提示启用: {notifier_prompt.get('enabled', '未设置')}")
    print(f"  确认提示文本: {notifier_prompt.get('text', '未设置')}")
    print(f"  仅对优先级: {notifier_prompt.get('only_for_priorities', '未设置')}")

if __name__ == "__main__":
    verify_config_consistency()
