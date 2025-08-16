#!/usr/bin/env python3
"""测试PowerShell通知方法"""

import sys
import os
from datetime import datetime, timedelta

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.models import Reminder, NotificationLevel
from reminder.improved_notifier import ImprovedWindowsNotifier

def test_powershell_notification():
    """测试PowerShell通知方法"""
    print("🔍 测试PowerShell通知方法")
    print("=" * 40)
    
    # 初始化通知器
    notifier = ImprovedWindowsNotifier()
    
    # 强制使用PowerShell方法
    original_method = notifier.notification_method
    notifier.notification_method = "powershell"
    
    print(f"🔔 原始方法: {original_method}")
    print(f"🔔 强制使用: {notifier.notification_method}")
    
    # 创建测试提醒
    test_reminder = Reminder(
        title="PowerShell测试",
        content="这是PowerShell方法的测试",
        trigger_at=datetime.now(),
        priority=NotificationLevel.CRITICAL
    )
    test_reminder.__post_init__()
    
    # 构建通知内容
    title, message = notifier._build_notification_content(test_reminder)
    
    print(f"\n📋 通知内容:")
    print(f"标题: '{title}'")
    print(f"消息: '{message}'")
    
    # 发送通知
    print(f"\n🚀 使用PowerShell发送通知...")
    result = notifier.send_notification(test_reminder)
    print(f"✅ PowerShell通知发送{'成功' if result.success else '失败'}")
    
    print(f"\n请检查PowerShell方法发送的通知是否与native_toast不同。")
    
    # 5秒后使用native_toast发送相同内容
    import time
    time.sleep(5)
    
    # 恢复原始方法
    notifier.notification_method = original_method
    print(f"\n🔄 恢复为: {notifier.notification_method}")
    
    result2 = notifier.send_notification(test_reminder)
    print(f"✅ Native Toast通知发送{'成功' if result2.success else '失败'}")
    
    print(f"\n请对比两种方法发送的通知是否有区别。")

if __name__ == "__main__":
    test_powershell_notification()
