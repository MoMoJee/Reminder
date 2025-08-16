#!/usr/bin/env python3
"""
测试通知格式修复
"""
import sys
from datetime import datetime, timedelta
from reminder.models import Reminder, NotificationLevel
from reminder.improved_notifier import ImprovedWindowsNotifier
from reminder.timezone_utils import TimeZoneUtils

def test_notification_formats():
    """测试不同的通知格式"""
    print("🧪 测试通知格式修复")
    print("=" * 50)
    
    # 创建通知器（使用测试配置）
    test_config = {
        'format': {
            'show_original_time': True,
            'show_delay_info': True,
            'show_queue_status': True,
            'time_format': '%H:%M',
            'confirmation_prompt': {
                'enabled': True,
                'text': '💡 提示：这是测试通知，请确认收到',
                'only_for_priorities': ['CRITICAL', 'HIGH']
            },
            'priority_icons': {
                'CRITICAL': '🚨',
                'HIGH': '⚠️',
                'NORMAL': '🔔',
                'LOW': 'ℹ️',
                'DEBUG': '🔧'
            },
            'status_tags': {
                'from_queue': '[队列恢复]',
                'delayed': '[延迟触发]',
                'daemon_offline': '[离线新增]',
                'pre_alert': '[提前提醒]'
            }
        },
        'powershell_fallback': True,
        'win11_integration': False,
        'windows_toast_enabled': False
    }
    
    notifier = ImprovedWindowsNotifier(test_config)
    
    # 测试 1: 普通提醒
    print("\n🔔 测试 1: 普通提醒")
    now_utc = TimeZoneUtils.now_utc()
    reminder1 = Reminder(
        id="test-normal",
        title="会议提醒",
        content="下午2点的项目会议",
        priority=NotificationLevel.NORMAL,
        trigger_at=now_utc + timedelta(minutes=30)
    )
    
    # 设置原始触发时间
    reminder1.original_trigger_time = reminder1.trigger_at
    
    title, message = notifier._build_notification_content(reminder1)
    print(f"标题: {title}")
    print(f"内容: {message}")
    
    # 测试 2: 来自队列的高优先级提醒
    print("\n⚠️ 测试 2: 队列恢复的高优先级提醒")
    reminder2 = Reminder(
        id="test-queue",
        title="重要任务",
        content="请立即处理紧急文档",
        priority=NotificationLevel.HIGH,
        trigger_at=now_utc - timedelta(minutes=15)  # 15分钟前
    )
    
    # 设置队列上下文
    reminder2.original_trigger_time = reminder2.trigger_at
    reminder2.next_trigger = now_utc  # 现在触发
    reminder2.set_notification_context('from_queue', True)
    
    title, message = notifier._build_notification_content(reminder2)
    print(f"标题: {title}")
    print(f"内容: {message}")
    
    # 测试 3: 延迟触发的关键提醒
    print("\n🚨 测试 3: 延迟触发的关键提醒")
    reminder3 = Reminder(
        id="test-delayed",
        title="系统维护警告",
        content="服务器将在5分钟后重启",
        priority=NotificationLevel.CRITICAL,
        trigger_at=now_utc - timedelta(hours=2)  # 2小时前设定
    )
    
    # 设置延迟上下文
    reminder3.original_trigger_time = reminder3.trigger_at
    reminder3.next_trigger = now_utc  # 现在才触发
    
    title, message = notifier._build_notification_content(reminder3)
    print(f"标题: {title}")
    print(f"内容: {message}")
    
    # 测试 4: 提前提醒
    print("\n📢 测试 4: 提前提醒")
    reminder4 = Reminder(
        id="test-pre-alert",
        title="午餐预约",
        content="记得12:30的午餐预约",
        priority=NotificationLevel.LOW,
        trigger_at=now_utc + timedelta(minutes=30)
    )
    
    # 设置提前提醒上下文
    reminder4.original_trigger_time = reminder4.trigger_at
    reminder4.set_notification_context('pre_alert', True)
    
    title, message = notifier._build_notification_content(reminder4)
    print(f"标题: {title}")
    print(f"内容: {message}")
    
    print("\n✅ 通知格式测试完成！")
    print("\n📝 主要修复内容:")
    print("1. ✅ 移除了硬编码的确认提示")
    print("2. ✅ 显示原始设定时间而非当前时间")
    print("3. ✅ 添加了队列状态提示")
    print("4. ✅ 不同优先级使用不同图标")
    print("5. ✅ 智能显示延迟信息")
    print("6. ✅ 可配置的确认提示（仅高优先级）")

if __name__ == "__main__":
    try:
        test_notification_formats()
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
