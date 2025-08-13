import time
from datetime import timedelta

from reminder import WindowsNotifier, NotificationLevel, Reminder, TimeZoneUtils, PreAlert, ReminderDatabase, \
    SchedulerEngine

# 初始化数据库和通知器
db = ReminderDatabase("data/reminders.sqlite")
notifier = WindowsNotifier()

important_reminder = Reminder(
    title="重要约会",
    content="明天上午10点与客户见面",
    priority=NotificationLevel.CRITICAL,
    trigger_at=TimeZoneUtils.now_utc() + timedelta(minutes=1.5),
    pre_alerts=[
        PreAlert(timedelta(minutes=1), NotificationLevel.NORMAL, "1分钟后有重要约会"),
        PreAlert(timedelta(seconds=30), NotificationLevel.HIGH, "半分钟后开始重要约会")
    ],
    tags=["重要", "客户"]
)

db.save_reminder(important_reminder)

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

            time.sleep(1)

        print("\n演示结束")

    except KeyboardInterrupt:
        print("\n用户中断演示")
    finally:
        scheduler.stop()
        print("调度器已停止")

# run_scheduler_demo(db, [important_reminder])