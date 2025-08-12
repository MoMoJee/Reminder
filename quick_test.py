#!/usr/bin/env python3
"""
快速测试脚本 - 验证智能提醒器基本功能
"""

import sys
from datetime import datetime, timedelta
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from reminder import (
    Reminder, ReminderDatabase, WindowsNotifier, 
    NotificationLevel, PreAlert
)
from logger import logger

def test_notification():
    """测试通知功能"""
    print("🔔 测试Windows通知...")

    notifier = WindowsNotifier()

    # 创建测试提醒
    test_reminder = Reminder(
        title="测试通知",
        content="这是一个测试通知，验证Windows Toast通知是否正常工作。",
        priority=NotificationLevel.NORMAL
    )

    # 发送通知
    result = notifier.send_notification(test_reminder)

    if result.success:
        print("✅ 通知发送成功！")
        return True
    else:
        print(f"❌ 通知发送失败: {result.error_message}")
        return False

def test_database():
    """测试数据库功能"""
    print("\n💾 测试数据库功能...")

    # 创建测试数据库
    db = ReminderDatabase("test_reminders.sqlite")

    # 创建测试提醒
    test_reminder = Reminder(
        title="数据库测试",
        content="测试数据库保存和加载功能",
        priority=NotificationLevel.HIGH,
        trigger_at=datetime.now() + timedelta(minutes=1),
        tags=["测试", "数据库"]
    )

    # 保存提醒
    if db.save_reminder(test_reminder):
        print("✅ 提醒保存成功")
    else:
        print("❌ 提醒保存失败")
        return False

    # 加载提醒
    loaded_reminder = db.get_reminder(test_reminder.id)
    if loaded_reminder:
        print(f"✅ 提醒加载成功: {loaded_reminder.title}")
    else:
        print("❌ 提醒加载失败")
        return False

    # 获取所有提醒
    all_reminders = db.get_all_reminders()
    print(f"✅ 数据库中共有 {len(all_reminders)} 个提醒")

    return True

def test_rrule_basic():
    """测试基础RRULE功能"""
    print("\n📅 测试RRULE功能...")

    try:
        # 创建重复提醒
        rrule_reminder = Reminder(
            title="重复提醒测试",
            content="每分钟重复的测试提醒（仅用于测试）",
            priority=NotificationLevel.LOW,
            trigger_at=datetime.now().replace(second=0, microsecond=0) + timedelta(minutes=1),
            rrule="FREQ=MINUTELY;INTERVAL=1;COUNT=3",  # 每分钟重复，共3次
            tags=["测试", "RRULE"]
        )

        print(f"✅ RRULE提醒创建成功")
        print(f"   规则: {rrule_reminder.rrule}")
        print(f"   是否重复: {rrule_reminder.is_recurring()}")

        return rrule_reminder

    except Exception as e:
        print(f"❌ RRULE测试失败: {e}")
        return None

def test_pre_alerts():
    """测试提前提醒功能"""
    print("\n⏰ 测试提前提醒功能...")

    try:
        # 创建带提前提醒的提醒
        pre_alert_reminder = Reminder(
            title="带提前提醒的测试",
            content="这个提醒有30秒和10秒的提前提醒",
            priority=NotificationLevel.NORMAL,
            trigger_at=datetime.now() + timedelta(seconds=60),  # 1分钟后
            pre_alerts=[
                PreAlert(timedelta(seconds=30), NotificationLevel.LOW, "30秒后开始"),
                PreAlert(timedelta(seconds=10), NotificationLevel.NORMAL, "10秒后开始")
            ],
            tags=["测试", "提前提醒"]
        )

        print(f"✅ 提前提醒创建成功")
        print(f"   主提醒时间: {pre_alert_reminder.get_display_time()}")
        print(f"   提前提醒数量: {len(pre_alert_reminder.pre_alerts)}")

        return pre_alert_reminder

    except Exception as e:
        print(f"❌ 提前提醒测试失败: {e}")
        return None

def run_quick_demo():
    """运行快速演示"""
    print("\n🚀 运行30秒快速演示...")

    # 创建数据库和通知器
    db = ReminderDatabase("quick_test.sqlite")
    notifier = WindowsNotifier()

    # 创建几个即将触发的提醒
    reminders = [
        Reminder(
            title="即时测试",
            content="这个提醒会立即触发",
            priority=NotificationLevel.HIGH,
            trigger_at=datetime.now() + timedelta(seconds=5)
        ),
        Reminder(
            title="10秒后提醒",
            content="10秒后的测试提醒",
            priority=NotificationLevel.NORMAL,
            trigger_at=datetime.now() + timedelta(seconds=10)
        ),
        Reminder(
            title="20秒后提醒",
            content="20秒后的测试提醒",
            priority=NotificationLevel.LOW,
            trigger_at=datetime.now() + timedelta(seconds=20)
        )
    ]

    # 保存提醒
    for reminder in reminders:
        db.save_reminder(reminder)

    # 启动调度器
    from reminder.scheduler import SchedulerEngine
    scheduler = SchedulerEngine(db, notifier)
    scheduler.start()

    try:
        import time
        print("演示开始，观察Windows通知...")

        for i in range(30):
            remaining = 30 - i
            print(f"\r剩余时间: {remaining:2d}秒", end="", flush=True)
            time.sleep(1)

        print("\n✅ 演示完成！")

    except KeyboardInterrupt:
        print("\n演示被中断")
    finally:
        scheduler.stop()

def main():
    """主测试函数"""
    print("🧪 智能提醒器快速测试")
    print("=" * 40)

    # 基础功能测试
    success_count = 0
    total_tests = 4

    if test_notification():
        success_count += 1

    if test_database():
        success_count += 1

    if test_rrule_basic():
        success_count += 1

    if test_pre_alerts():
        success_count += 1

    print(f"\n📊 测试结果: {success_count}/{total_tests} 通过")

    if success_count == total_tests:
        print("✅ 所有基础功能正常！")

        # 询问是否运行演示
        try:
            demo_choice = input("\n是否运行30秒快速演示? (y/N): ").lower()
            if demo_choice == 'y':
                run_quick_demo()
        except KeyboardInterrupt:
            print("\n已取消")
    else:
        print("❌ 部分功能有问题，请检查错误信息")

if __name__ == "__main__":
    main()
