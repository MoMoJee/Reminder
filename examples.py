#!/usr/bin/env python3
"""
智能提醒器示例代码
演示如何使用各种功能：固定时间、倒计时、RRULE重复规则
"""

import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from reminder import (
    Reminder, ReminderDatabase, SchedulerEngine, WindowsNotifier,
    NotificationLevel, ReminderStatus, MissPolicy, QuietBehavior,
    TimeZoneHandling, PreAlert, NotificationAction, TimeZoneUtils
)
from logger import logger

def example_basic_reminders():
    """示例1: 基础提醒功能"""
    print("\n=== 示例1: 基础提醒功能 ===")

    # 初始化数据库和通知器
    db = ReminderDatabase("examples/basic_reminders.sqlite")
    notifier = WindowsNotifier()

    # 1. 固定时间提醒
    fixed_time_reminder = Reminder(
        title="HIGH 会议提醒",
        content="下午3点有项目会议，记得准备材料",
        priority=NotificationLevel.HIGH,
        trigger_at=TimeZoneUtils.now_utc() + timedelta(minutes=1),  # 1分钟后触发
        tags=["工作", "会议"]
    )

    # 2. 倒计时提醒
    countdown_reminder = Reminder(
        title="NORMAL 番茄工作法",
        content="专注工作25分钟后休息5分钟",
        priority=NotificationLevel.NORMAL,
        duration=timedelta(seconds=30),  # 半分钟倒计时（演示用）
        tags=["工作", "专注"]
    )

    # 3. 带提前提醒的重要事项
    important_reminder = Reminder(
        title="重要约会",
        content="CRITICAL 明天上午10点与客户见面",
        priority=NotificationLevel.CRITICAL,
        trigger_at=TimeZoneUtils.now_utc() + timedelta(seconds=150),
        pre_alerts=[
            PreAlert(timedelta(minutes=1), NotificationLevel.NORMAL, "NORMAL 1分钟后有重要约会"),
            PreAlert(timedelta(seconds=30), NotificationLevel.HIGH, "HIGH 30s后开始重要约会")
        ],
        tags=["重要", "客户"]
    )

    # 保存到数据库
    db.save_reminder(fixed_time_reminder)
    db.save_reminder(countdown_reminder)
    db.save_reminder(important_reminder)

    print(f"创建了3个基础提醒:")
    print(f"1. {fixed_time_reminder.title} - {fixed_time_reminder.get_display_time()}")
    print(f"2. {countdown_reminder.title} - {countdown_reminder.get_display_time()}")
    print(f"3. {important_reminder.title} - {important_reminder.get_display_time()}")

    # 显示更详细的时间信息
    current_time = TimeZoneUtils.now_utc()  # 修复：使用UTC时间
    print("\n详细时间信息:")
    for i, reminder in enumerate([fixed_time_reminder, countdown_reminder, important_reminder], 1):
        if reminder.next_trigger:
            time_diff = reminder.next_trigger - current_time
            if time_diff.total_seconds() > 0:
                print(f"{i}. {reminder.title}: {int(time_diff.total_seconds())}秒后触发")
            else:
                print(f"{i}. {reminder.title}: 已过期，应立即触发")
        else:
            print(f"{i}. {reminder.title}: 未设置触发时间")

    return db, [fixed_time_reminder, countdown_reminder, important_reminder]

def example_rrule_reminders():
    """示例2: RRULE重复提醒"""
    print("\n=== 示例2: RRULE重复提醒 ===")

    db = ReminderDatabase("examples/rrule_reminders.sqlite")

    # 为了演示效果，创建一些即将触发的RRULE提醒
    current_time = TimeZoneUtils.now_utc()

    # 1. 每2分钟重复的演示提醒（仅用于演示）
    frequent_reminder = Reminder(
        title="演示用重复提醒",
        content="每2分钟重复一次的演示提醒，共3次",
        priority=NotificationLevel.LOW,
        trigger_at=current_time + timedelta(minutes=1),
        rrule="FREQ=MINUTELY;INTERVAL=2;COUNT=3",  # 每2分钟重复，共3次
        tags=["演示", "测试"]
    )

    # 2. 每日提醒（设置为合适的时间）
    daily_reminder = Reminder(
        title="每日站会",
        content="上午9:30的每日站会，分享昨天进度和今天计划",
        priority=NotificationLevel.NORMAL,
        trigger_at=TimeZoneUtils.now_utc().replace(hour=9, minute=30, second=0, microsecond=0),
        rrule="FREQ=DAILY;BYHOUR=9;BYMINUTE=30",
        tags=["工作", "例会"]
    )

    # 3. 工作日提醒
    workday_reminder = Reminder(
        title="工作日检查清单",
        content="检查今日任务完成情况",
        priority=NotificationLevel.LOW,
        trigger_at=TimeZoneUtils.now_utc().replace(hour=17, minute=0, second=0, microsecond=0),
        rrule="FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=17;BYMINUTE=0",
        tags=["工作", "总结"]
    )

    # 4. 每周一提醒
    weekly_reminder = Reminder(
        title="周计划制定",
        content="制定本周工作计划和目标",
        priority=NotificationLevel.HIGH,
        trigger_at=TimeZoneUtils.now_utc().replace(hour=10, minute=0, second=0, microsecond=0),
        rrule="FREQ=WEEKLY;BYDAY=MO;BYHOUR=10;BYMINUTE=0",
        tags=["计划", "周例行"]
    )

    # 5. 每月第一个周五提醒（限制12次）
    monthly_reminder = Reminder(
        title="月度团建",
        content="每月第一个周五下午的团建活动",
        priority=NotificationLevel.NORMAL,
        trigger_at=TimeZoneUtils.now_utc().replace(hour=15, minute=0, second=0, microsecond=0),
        rrule="FREQ=MONTHLY;BYDAY=1FR;BYHOUR=15;BYMINUTE=0;COUNT=12",  # 在RRULE中直接指定次数
        tags=["团建", "社交"]
    )

    # 保存重复提醒
    reminders = [frequent_reminder, daily_reminder, workday_reminder, weekly_reminder, monthly_reminder]
    for reminder in reminders:
        db.save_reminder(reminder)

    print("创建了5个RRULE重复提醒:")
    for i, reminder in enumerate(reminders, 1):
        print(f"{i}. {reminder.title}")
        print(f"   规则: {reminder.rrule}")

        # 检查RRULE中是否有COUNT限制
        if reminder.rrule and "COUNT=" in reminder.rrule:
            import re
            count_match = re.search(r'COUNT=(\d+)', reminder.rrule)
            if count_match:
                print(f"   次数限制: {count_match.group(1)}")

        # 显示下次触发时间
        if reminder.next_trigger:
            time_diff = reminder.next_trigger - current_time
            if time_diff.total_seconds() > 0:
                print(f"   下次触发: {int(time_diff.total_seconds())}秒后")
            else:
                print(f"   状态: 已过期，应立即触发")

    print(f"\n💡 提示: '{frequent_reminder.title}' 将在1分钟后开始演示RRULE重复功能")

    return db, reminders

def example_quiet_hours():
    """示例3: 静默时段和通知等级"""
    print("\n=== 示例3: 静默时段和通知等级 ===")

    db = ReminderDatabase("examples/quiet_hours.sqlite")

    # 不同优先级的提醒
    critical_reminder = Reminder(
        title="紧急：服务器故障",
        content="生产服务器出现异常，需要立即处理",
        priority=NotificationLevel.CRITICAL,
        trigger_at=TimeZoneUtils.now_utc() + timedelta(seconds=30),
        persistent_notification=True,
        tags=["紧急", "运维"]
    )

    high_priority_reminder = Reminder(
        title="客户电话",
        content="重要客户来电，请及时回复",
        priority=NotificationLevel.HIGH,
        trigger_at=TimeZoneUtils.now_utc() + timedelta(minutes=1),
        tags=["客户", "重要"]
    )

    normal_reminder = Reminder(
        title="午休时间",
        content="该休息一下了，劳逸结合",
        priority=NotificationLevel.NORMAL,
        trigger_at=TimeZoneUtils.now_utc() + timedelta(minutes=2),
        tags=["休息"]
    )

    low_priority_reminder = Reminder(
        title="天气预报",
        content="明天有雨，记得带伞",
        priority=NotificationLevel.LOW,
        trigger_at=TimeZoneUtils.now_utc() + timedelta(minutes=3),
        tags=["生活", "天气"]
    )

    # 保存提醒
    reminders = [critical_reminder, high_priority_reminder, normal_reminder, low_priority_reminder]
    for reminder in reminders:
        db.save_reminder(reminder)

    print("创建了不同优先级的提醒:")
    for reminder in reminders:
        print(f"- {reminder.priority.name}: {reminder.title}")

    print("\n静默时段逻辑:")
    print("- CRITICAL: 永远不会被静默")
    print("- HIGH: 可以打破大部分静默时段")
    print("- NORMAL: 在正常时段显示")
    print("- LOW: 只在非忙碌时段显示")

    return db, reminders

def example_snooze_and_actions():
    """示例4: 延后功能和快速操作"""
    print("\n=== 示例4: 延后功能和快速操作 ===")

    db = ReminderDatabase("examples/snooze_actions.sqlite")

    # 创建带自定义操作的提醒
    meeting_reminder = Reminder(
        title="视频会议开始",
        content="与产品团队的需求讨论会议",
        priority=NotificationLevel.HIGH,
        trigger_at=TimeZoneUtils.now_utc() + timedelta(minutes=1),
        notification_actions=[
            NotificationAction("join_meeting", "加入会议", "open_url", {
                "url": "https://meet.google.com/abc-def-ghi"
            }),
            NotificationAction("snooze_5", "延后5分钟", "snooze", {"minutes": 5}),
            NotificationAction("snooze_15", "延后15分钟", "snooze", {"minutes": 15}),
            NotificationAction("reschedule", "重新安排", "reschedule", {}),
            NotificationAction("complete", "标记完成", "complete", {})
        ],
        tags=["会议", "产品"]
    )

    # 药物提醒（重要健康提醒）
    medicine_reminder = Reminder(
        title="服药提醒",
        content="记得服用维生素D，每日一次",
        priority=NotificationLevel.CRITICAL,
        trigger_at=TimeZoneUtils.now_utc() + timedelta(minutes=2),
        rrule="FREQ=DAILY;BYHOUR=20;BYMINUTE=0",
        miss_policy=MissPolicy.IMMEDIATE,  # 错过了立即补发
        notification_actions=[
            NotificationAction("taken", "已服用", "complete", {}),
            NotificationAction("snooze_30", "30分钟后提醒", "snooze", {"minutes": 30}),
            NotificationAction("skip_today", "今天跳过", "skip", {})
        ],
        tags=["健康", "药物"]
    )

    db.save_reminder(meeting_reminder)
    db.save_reminder(medicine_reminder)

    print("创建了2个带快速操作的提醒:")
    print(f"1. {meeting_reminder.title}")
    print(f"   操作: {[action.label for action in meeting_reminder.notification_actions]}")
    print(f"2. {medicine_reminder.title}")
    print(f"   操作: {[action.label for action in medicine_reminder.notification_actions]}")

    return db, [meeting_reminder, medicine_reminder]

def run_scheduler_demo(db, reminders, duration_minutes=5):
    """运行调度器演示"""
    print(f"\n=== 启动调度器演示（运行{duration_minutes}分钟）===")

    # 创建通知器和调度器
    notifier = WindowsNotifier()
    scheduler = SchedulerEngine(db, notifier)

    print("调度器启动中...")
    scheduler.start()

    try:
        # 运行指定时间
        for remaining in range(duration_minutes * 60, 0, -10):
            minutes, seconds = divmod(remaining, 60)

            # 获取调度器状态
            status = scheduler.get_status()
            queued_count = status.get('queued_reminders', 0)
            next_triggers = status.get('next_triggers', [])

            print(f"\r剩余时间: {minutes:02d}:{seconds:02d} - 队列中提醒: {queued_count}", end="")

            # 如果有即将触发的提醒，显示详细信息
            if next_triggers:
                next_time, next_id = next_triggers[0]
                next_seconds = (next_time - TimeZoneUtils.now_utc()).total_seconds()
                if next_seconds > 0:
                    print(f" | 下个提醒: {int(next_seconds)}秒后", end="")

            time.sleep(10)

        print("\n演示结束")

    except KeyboardInterrupt:
        print("\n用户中断演示")
    finally:
        scheduler.stop()
        print("调度器已停止")

def show_reminder_status(db):
    """显示提醒状态信息"""
    try:
        all_reminders = db.get_all_reminders()
        print(f"\n📊 数据库状态:")
        print(f"   总提醒数: {len(all_reminders)}")

        # 按状态分类
        status_count = {}
        for reminder in all_reminders:
            status = reminder.status.value
            status_count[status] = status_count.get(status, 0) + 1

        for status, count in status_count.items():
            print(f"   {status}: {count}个")

        # 显示即将触发的提醒
        due_reminders = db.get_due_reminders()
        if due_reminders:
            print(f"\n⏰ 即将触发的提醒:")
            for reminder in due_reminders[:3]:
                print(f"   - {reminder.title}")
        else:
            print("\n✅ 当前没有即将触发的提醒")

    except Exception as e:
        print(f"获取状态信息失败: {e}")

def main():
    """主演示函数"""
    print("🔔 智能提醒器功能演示")
    print("=" * 50)

    # 创建示例目录
    Path("examples").mkdir(exist_ok=True)

    print("\n可用演示:")
    print("1. 基础提醒功能")
    print("2. RRULE重复提醒") 
    print("3. 静默时段和优先级")
    print("4. 延后功能和快速操作")
    print("5. 运行完整演示（所有功能）")
    print("6. 查看数据库状态")

    try:
        choice = input("\n请选择演示 (1-6): ").strip()

        if choice == "1":
            db, reminders = example_basic_reminders()
            show_reminder_status(db)
            run_scheduler_demo(db, reminders, 8)

        elif choice == "2":
            db, reminders = example_rrule_reminders()
            show_reminder_status(db)
            print("\n注意: RRULE演示需要较长时间才能看到重复效果")
            print("建议修改时间到即将到来的时间点进行测试")

        elif choice == "3":
            db, reminders = example_quiet_hours()
            show_reminder_status(db)
            run_scheduler_demo(db, reminders, 5)

        elif choice == "4":
            db, reminders = example_snooze_and_actions()
            show_reminder_status(db)
            run_scheduler_demo(db, reminders, 3)

        elif choice == "5":
            print("\n运行完整演示...")

            # 运行所有示例
            db1, r1 = example_basic_reminders()
            db2, r2 = example_rrule_reminders()  
            db3, r3 = example_quiet_hours()
            db4, r4 = example_snooze_and_actions()

            # 使用第一个数据库运行演示
            all_reminders = r1 + r3 + r4  # 排除RRULE演示，因为时间较长
            show_reminder_status(db1)
            run_scheduler_demo(db1, all_reminders, 5)

        elif choice == "6":
            # 查看现有数据库状态
            try:
                from reminder import ReminderDatabase
                db = ReminderDatabase("data/reminders.sqlite")
                show_reminder_status(db)

                # 询问是否运行现有提醒
                if input("\n是否启动调度器处理现有提醒? (y/N): ").lower() == 'y':
                    run_scheduler_demo(db, [], 3)
            except Exception as e:
                print(f"无法访问主数据库: {e}")

        else:
            print("无效选择")

    except KeyboardInterrupt:
        print("\n演示已取消")
    except Exception as e:
        logger.error(f"演示过程中出错: {e}")
        print(f"出错了: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
