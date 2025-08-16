#!/usr/bin/env python3
"""
测试状态标签修复
"""
import sys
from datetime import datetime, timedelta
from reminder.models import Reminder, NotificationLevel
from reminder.improved_notifier import ImprovedWindowsNotifier
from reminder.timezone_utils import TimeZoneUtils

def test_status_tags():
    """测试不同情况下的状态标签"""
    print("🧪 测试状态标签修复")
    print("=" * 50)
    
    # 创建通知器
    from reminder.config_manager import get_config_manager
    config_manager = get_config_manager()
    
    notif_config = {
        'win11_integration': config_manager.notifications.win11_integration,
        'windows_toast_enabled': config_manager.notifications.windows_toast_enabled,
        'powershell_fallback': config_manager.notifications.powershell_fallback,
        'persistent_critical': config_manager.notifications.persistent_critical,
        'duration_by_priority': config_manager.notifications.duration_by_priority,
        'win11_features': config_manager.notifications.win11_features,
        'format': config_manager.notifications.format
    }
    
    notifier = ImprovedWindowsNotifier(notif_config)
    now_utc = TimeZoneUtils.now_utc()
    
    # 测试 1: 队列恢复通知
    print("\n🔹 测试 1: 队列恢复通知")
    reminder1 = Reminder(
        id="test-queue",
        title="队列测试",
        content="这是一个队列恢复的通知",
        priority=NotificationLevel.HIGH,
        trigger_at=now_utc - timedelta(minutes=5)
    )
    reminder1.original_trigger_time = reminder1.trigger_at
    reminder1.next_trigger = now_utc
    reminder1.set_notification_context('from_queue', True)
    
    title, message = notifier._build_notification_content(reminder1)
    print(f"标题: {title}")
    print(f"期望: 包含 '[队列恢复]'")
    print(f"实际结果: {'✅ 正确' if '[队列恢复]' in title else '❌ 错误'}")
    
    # 测试 2: 普通延迟通知
    print("\n🔹 测试 2: 延迟触发通知")
    reminder2 = Reminder(
        id="test-delayed",
        title="延迟测试", 
        content="这是一个延迟触发的通知",
        priority=NotificationLevel.NORMAL,
        trigger_at=now_utc - timedelta(hours=1)  # 1小时前设定
    )
    reminder2.original_trigger_time = reminder2.trigger_at
    reminder2.next_trigger = now_utc  # 现在触发
    
    title, message = notifier._build_notification_content(reminder2)
    print(f"标题: {title}")
    print(f"期望: 包含 '[延迟触发]'")
    print(f"实际结果: {'✅ 正确' if '[延迟触发]' in title else '❌ 错误'}")
    
    # 测试 3: 提前提醒
    print("\n🔹 测试 3: 提前提醒通知")
    reminder3 = Reminder(
        id="test-pre-alert",
        title="提前提醒测试",
        content="这是一个提前提醒",
        priority=NotificationLevel.LOW,
        trigger_at=now_utc + timedelta(minutes=30)
    )
    reminder3.original_trigger_time = reminder3.trigger_at
    reminder3.set_notification_context('pre_alert', True)
    
    title, message = notifier._build_notification_content(reminder3)
    print(f"标题: {title}")
    print(f"期望: 包含 '[提前提醒]'")
    print(f"实际结果: {'✅ 正确' if '[提前提醒]' in title else '❌ 错误'}")
    
    # 测试 4: 离线新增（守护进程停止时创建）
    print("\n🔹 测试 4: 离线新增通知")
    reminder4 = Reminder(
        id="test-offline",
        title="离线新增测试",
        content="这是在守护进程停止时创建的通知",
        priority=NotificationLevel.NORMAL,
        trigger_at=now_utc
    )
    reminder4.original_trigger_time = reminder4.trigger_at
    reminder4.set_notification_context('daemon_offline', True)
    reminder4.set_notification_context('created_when_offline', True)
    
    title, message = notifier._build_notification_content(reminder4)
    print(f"标题: {title}")
    print(f"期望: 包含 '[离线新增]'")
    print(f"实际结果: {'✅ 正确' if '[离线新增]' in title else '❌ 错误'}")
    
    # 测试 5: 普通通知（无特殊状态）
    print("\n🔹 测试 5: 普通通知（无状态标签）")
    reminder5 = Reminder(
        id="test-normal",
        title="普通测试",
        content="这是一个普通通知",
        priority=NotificationLevel.NORMAL,
        trigger_at=now_utc
    )
    reminder5.original_trigger_time = reminder5.trigger_at
    
    title, message = notifier._build_notification_content(reminder5)
    print(f"标题: {title}")
    print(f"期望: 不包含任何状态标签")
    has_tags = any(tag in title for tag in ['[队列恢复]', '[延迟触发]', '[提前提醒]', '[离线新增]'])
    print(f"实际结果: {'✅ 正确' if not has_tags else '❌ 错误'}")
    
    print("\n🎉 状态标签测试完成！")

if __name__ == "__main__":
    try:
        test_status_tags()
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
