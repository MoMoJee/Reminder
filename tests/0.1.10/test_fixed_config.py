#!/usr/bin/env python3
"""测试修复后的配置加载"""

import sys
import os
from datetime import datetime, timedelta

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.models import Reminder, NotificationLevel
from reminder.config_manager import ConfigManager
from reminder.improved_notifier import ImprovedWindowsNotifier

def test_fixed_config_loading():
    """测试修复后的配置加载"""
    print("🔍 测试修复后的配置加载")
    print("=" * 50)
    
    # 1. 模拟main.py中的初始化方式
    print("📋 模拟main.py的初始化方式:")
    config_manager = ConfigManager()
    
    # 使用修复后的方式传递完整配置
    notif_config = config_manager._raw_config.get('notifications', {})
    notifier = ImprovedWindowsNotifier(notif_config)
    
    print(f"🔔 通知器初始化: {notifier.notification_method}")
    
    # 2. 检查配置完整性
    print(f"\n📋 配置完整性检查:")
    print(f"  完整配置键: {list(notifier.config.keys())}")
    
    # 检查关键配置是否存在
    format_config = notifier.config.get('format', {})
    print(f"  format配置存在: {'✅' if format_config else '❌'}")
    
    if format_config:
        print(f"  确认提示配置: {format_config.get('confirmation_prompt', {})}")
        print(f"  图标配置: {format_config.get('priority_icons', {})}")
    
    # 3. 测试通知构建
    print(f"\n📨 测试通知构建:")
    
    # CRITICAL级别测试
    critical_reminder = Reminder(
        title="测试CRITICAL",
        content="这是一个CRITICAL级别的测试",
        trigger_at=datetime.now(),
        priority=NotificationLevel.CRITICAL
    )
    critical_reminder.__post_init__()
    
    title_c, message_c = notifier._build_notification_content(critical_reminder)
    print(f"  CRITICAL标题: '{title_c}'")
    print(f"  CRITICAL消息: '{message_c}'")
    
    # 检查CRITICAL结果
    has_critical_icon = title_c.startswith('🚨')
    has_confirmation = "💡 提示：" in message_c
    print(f"  CRITICAL图标正确: {'✅' if has_critical_icon else '❌'}")
    print(f"  CRITICAL确认提示: {'✅' if has_confirmation else '❌'}")
    
    # NORMAL级别测试
    normal_reminder = Reminder(
        title="测试NORMAL",
        content="这是一个NORMAL级别的测试",
        trigger_at=datetime.now(),
        priority=NotificationLevel.NORMAL
    )
    normal_reminder.__post_init__()
    
    title_n, message_n = notifier._build_notification_content(normal_reminder)
    print(f"\n  NORMAL标题: '{title_n}'")
    print(f"  NORMAL消息: '{message_n}'")
    
    # 检查NORMAL结果
    has_normal_icon = title_n.startswith('🔔')
    no_confirmation = "💡 提示：" not in message_n
    print(f"  NORMAL图标正确: {'✅' if has_normal_icon else '❌'}")
    print(f"  NORMAL无确认提示: {'✅' if no_confirmation else '❌'}")
    
    # 4. 发送实际通知测试
    print(f"\n🚀 发送实际通知测试:")
    
    print(f"  发送CRITICAL通知...")
    result_c = notifier.send_notification(critical_reminder)
    print(f"  CRITICAL发送: {'成功' if result_c.success else '失败'}")
    
    import time
    time.sleep(3)
    
    print(f"  发送NORMAL通知...")
    result_n = notifier.send_notification(normal_reminder)
    print(f"  NORMAL发送: {'成功' if result_n.success else '失败'}")
    
    print(f"\n✅ 修复验证完成！请检查实际通知是否显示正确。")

if __name__ == "__main__":
    test_fixed_config_loading()
