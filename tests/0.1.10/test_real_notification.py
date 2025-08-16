#!/usr/bin/env python3
"""
实际通知发送测试
"""
import sys
from datetime import datetime, timedelta
from reminder.models import Reminder, NotificationLevel
from reminder.improved_notifier import ImprovedWindowsNotifier
from reminder.timezone_utils import TimeZoneUtils

def test_real_notification():
    """发送实际的测试通知"""
    print("🧪 发送实际测试通知")
    print("=" * 50)
    
    # 创建通知器（使用实际配置）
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
    
    # 测试 1: 队列恢复通知
    print("\n⚠️ 测试 1: 发送队列恢复通知")
    now_utc = TimeZoneUtils.now_utc()
    reminder = Reminder(
        id="test-queue-notification",
        title="队列恢复测试",
        content="这是一个从队列恢复的测试通知",
        priority=NotificationLevel.HIGH,
        trigger_at=now_utc - timedelta(minutes=5)  # 5分钟前设定
    )
    
    # 设置队列恢复上下文
    reminder.original_trigger_time = reminder.trigger_at
    reminder.next_trigger = now_utc
    reminder.set_notification_context('from_queue', True)
    
    result = notifier.send_notification(reminder)
    if result.success:
        print("✅ 队列恢复通知发送成功")
    else:
        print(f"❌ 队列恢复通知发送失败: {result.error_message}")
    
    # 等待一下再发送下一个
    import time
    time.sleep(2)
    
    # 测试 2: 普通通知（无确认提示）
    print("\n🔔 测试 2: 发送普通通知")
    reminder2 = Reminder(
        id="test-normal-notification",
        title="普通测试通知",
        content="这是一个普通优先级的测试通知，应该没有确认提示",
        priority=NotificationLevel.NORMAL,
        trigger_at=now_utc
    )
    
    reminder2.original_trigger_time = reminder2.trigger_at
    
    result2 = notifier.send_notification(reminder2)
    if result2.success:
        print("✅ 普通通知发送成功")
    else:
        print(f"❌ 普通通知发送失败: {result2.error_message}")
    
    print("\n🎉 实际通知测试完成！")
    print("请检查通知是否正确显示了:")
    print("1. 正确的时间（原始设定时间）")
    print("2. 适当的状态标签")
    print("3. 正确的确认提示策略")

if __name__ == "__main__":
    try:
        test_real_notification()
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
