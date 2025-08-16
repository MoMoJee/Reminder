#!/usr/bin/env python3
"""调试配置传递问题"""

import sys
import os
from datetime import datetime, timedelta

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.models import Reminder, NotificationLevel
from reminder.improved_notifier import ImprovedWindowsNotifier
from reminder.config_manager import ConfigManager

def debug_config_passing():
    """调试配置传递问题"""
    print("🔍 调试配置传递问题")
    print("=" * 50)
    
    # 初始化
    config_manager = ConfigManager()
    print(f"📁 原始配置: {config_manager._raw_config}")
    
    # 构建完整的配置
    full_config = config_manager._raw_config.copy()
    print(f"📋 传递给通知器的配置: {full_config}")
    
    notifier = ImprovedWindowsNotifier(full_config)
    print(f"🔧 通知器内部配置: {notifier.config}")
    
    # 创建一个测试提醒
    reminder = Reminder(
        title='测试提醒',
        content='这是一个测试',
        trigger_at=datetime.now() + timedelta(minutes=1),
        priority=NotificationLevel.CRITICAL
    )
    reminder.__post_init__()
    
    # 获取格式配置
    format_config = notifier.config.get('notifications', {}).get('format', {})
    print(f"📝 格式配置: {format_config}")
    
    # 调试：直接从 notifications 获取
    notifications_config = notifier.config.get('notifications', {})
    print(f"📋 通知配置: {notifications_config}")
    print(f"📋 通知配置类型: {type(notifications_config)}")
    
    if 'format' in notifications_config:
        print(f"📝 格式配置存在: {notifications_config['format']}")
    else:
        print("❌ 格式配置不存在")
    
    # 测试各个部分
    print(f"\n🔸 优先级图标配置: {format_config.get('priority_icons', {})}")
    print(f"🔸 确认提示配置: {format_config.get('confirmation_prompt', {})}")
    
    # 测试图标获取
    priority_icons = format_config.get('priority_icons', {})
    icon = priority_icons.get(reminder.priority.name, "📢")
    print(f"🔸 获取的图标: {icon} (优先级: {reminder.priority.name})")
    
    # 测试确认提示判断
    confirmation_config = format_config.get('confirmation_prompt', {})
    should_show = notifier._should_show_confirmation_prompt(reminder, confirmation_config)
    print(f"🔸 应该显示确认提示: {should_show}")

if __name__ == "__main__":
    debug_config_passing()
