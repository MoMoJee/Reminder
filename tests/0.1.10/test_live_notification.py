#!/usr/bin/env python3
"""实时通知测试 - 直接发送通知并显示具体内容"""

import sys
import os
from datetime import datetime, timedelta

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.models import Reminder, NotificationLevel
from reminder.config_manager import ConfigManager
from reminder.improved_notifier import ImprovedWindowsNotifier

def test_live_notification():
    """测试实时通知发送"""
    print("🚀 实时通知测试")
    print("=" * 40)
    
    # 初始化（就像真实环境）
    notifier = ImprovedWindowsNotifier()
    print(f"🔔 通知器初始化: {notifier.notification_method}")
    
    # 创建CRITICAL级别提醒
    critical_reminder = Reminder(
        title="测试会议提醒",
        content="这是一个CRITICAL级别的测试",
        trigger_at=datetime.now(),
        priority=NotificationLevel.CRITICAL
    )
    critical_reminder.__post_init__()
    
    # 构建并显示通知内容
    title, message = notifier._build_notification_content(critical_reminder)
    
    print(f"\n📋 即将发送的通知内容:")
    print(f"标题: '{title}'")
    print(f"消息: '{message}'")
    print(f"优先级: {critical_reminder.priority.name}")
    
    # 发送通知
    print(f"\n🚀 发送通知中...")
    result = notifier.send_notification(critical_reminder)
    print(f"✅ 通知发送{'成功' if result.success else '失败'}")
    
    print(f"\n请检查您的屏幕右下角，看看实际显示的通知内容是否与上面显示的一致。")
    
    # 5秒后发送一个NORMAL级别的
    print(f"\n等待5秒后发送NORMAL级别通知...")
    import time
    time.sleep(5)
    
    normal_reminder = Reminder(
        title="普通提醒",
        content="这是一个NORMAL级别的测试",
        trigger_at=datetime.now(),
        priority=NotificationLevel.NORMAL
    )
    normal_reminder.__post_init__()
    
    title2, message2 = notifier._build_notification_content(normal_reminder)
    
    print(f"\n📋 第二个通知内容:")
    print(f"标题: '{title2}'")
    print(f"消息: '{message2}'")
    print(f"优先级: {normal_reminder.priority.name}")
    
    result2 = notifier.send_notification(normal_reminder)
    print(f"✅ 第二个通知发送{'成功' if result2.success else '失败'}")
    
    print(f"\n请对比两个通知的区别:")
    print(f"1. CRITICAL应该有🚨图标和确认提示")
    print(f"2. NORMAL应该有🔔图标且无确认提示")

if __name__ == "__main__":
    test_live_notification()
