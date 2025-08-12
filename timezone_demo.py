"""
时区处理功能演示脚本
展示如何使用新的时区工具创建和管理提醒
"""

from datetime import datetime, timedelta
from reminder import Reminder, ReminderDatabase, TimeZoneUtils, NotificationLevel

def demo_timezone_features():
    """演示时区处理功能"""
    print("=== 智能提醒器时区处理功能演示 ===\n")
    
    # 1. 创建数据库连接
    print("1. 初始化数据库...")
    db = ReminderDatabase("demo_timezone.sqlite")
    
    # 2. 演示时区工具的基本功能
    print("\n2. 时区工具演示:")
    current_utc = TimeZoneUtils.now_utc()
    current_local = TimeZoneUtils.now_local()
    
    print(f"   当前UTC时间: {TimeZoneUtils.format_for_display(current_utc, local_time=False)}")
    print(f"   当前本地时间: {TimeZoneUtils.format_for_display(current_utc, local_time=True)}")
    
    # 3. 创建使用本地时间输入的提醒
    print("\n3. 创建本地时间提醒:")
    local_reminder_time = TimeZoneUtils.parse_datetime_input("2025-08-15", "14:30")
    reminder1 = Reminder(
        title="会议提醒 (本地时间输入)",
        content="下午2:30的团队会议",
        trigger_at=local_reminder_time,
        priority=NotificationLevel.HIGH
    )
    
    print(f"   设置时间: 2025-08-15 14:30 (本地)")
    print(f"   存储为UTC: {reminder1.trigger_at}")
    print(f"   显示时间: {TimeZoneUtils.format_for_display(reminder1.trigger_at)}")
    
    # 4. 创建使用UTC时间输入的提醒
    print("\n4. 创建UTC时间提醒:")
    utc_reminder_time = TimeZoneUtils.parse_datetime_input("2025-08-15 06:30", input_timezone="UTC")
    reminder2 = Reminder(
        title="国际会议提醒 (UTC时间输入)",
        content="早上6:30的国际会议",
        trigger_at=utc_reminder_time,
        priority=NotificationLevel.CRITICAL
    )
    
    print(f"   设置时间: 2025-08-15 06:30 UTC")
    print(f"   存储为UTC: {reminder2.trigger_at}")
    print(f"   显示时间: {TimeZoneUtils.format_for_display(reminder2.trigger_at)}")
    
    # 5. 创建倒计时提醒
    print("\n5. 创建倒计时提醒:")
    reminder3 = Reminder(
        title="5分钟倒计时",
        content="休息时间结束",
        duration=timedelta(minutes=5),
        priority=NotificationLevel.NORMAL
    )
    
    print(f"   倒计时: 5分钟")
    print(f"   开始时间UTC: {reminder3.countdown_start}")
    print(f"   触发时间UTC: {reminder3.next_trigger}")
    print(f"   显示时间: {TimeZoneUtils.format_for_display(reminder3.next_trigger)}")
    
    # 6. 保存提醒到数据库
    print("\n6. 保存提醒到数据库...")
    db.save_reminder(reminder1)
    db.save_reminder(reminder2)
    db.save_reminder(reminder3)
    
    # 7. 从数据库读取并验证时区处理
    print("\n7. 从数据库读取提醒:")
    all_reminders = db.get_all_reminders()
    
    for i, reminder in enumerate(all_reminders, 1):
        print(f"   提醒 {i}: {reminder.title}")
        print(f"     下次触发: {TimeZoneUtils.format_for_display(reminder.next_trigger)}")
        print(f"     创建时间: {TimeZoneUtils.format_for_display(reminder.created_at)}")
        print()
    
    # 8. 时区转换示例
    print("8. 时区转换示例:")
    sample_utc = TimeZoneUtils.now_utc()
    sample_local = TimeZoneUtils.to_local(sample_utc)
    
    print(f"   UTC时间: {sample_utc.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    print(f"   本地时间: {sample_local.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    
    print("\n=== 演示完成 ===")

def demo_input_parsing():
    """演示不同格式的时间输入"""
    print("\n=== 时间输入格式演示 ===\n")
    
    test_cases = [
        ("2025-12-25", None, None, "圣诞节 (默认00:00本地时间)"),
        ("2025-12-25", "15:30", None, "圣诞节下午 (本地时间)"),
        ("2025-12-25 09:00", None, "UTC", "早上9点 (UTC时间)"),
        ("2025-06-15 14:30", None, "America/New_York", "纽约时间下午2:30"),
    ]
    
    for date_str, time_str, timezone_str, description in test_cases:
        try:
            parsed_time = TimeZoneUtils.parse_datetime_input(date_str, time_str, timezone_str)
            display_time = TimeZoneUtils.format_for_display(parsed_time)
            
            print(f"输入: {date_str} {time_str or ''} {timezone_str or '(本地)'}")
            print(f"描述: {description}")
            print(f"解析结果: {parsed_time}")
            print(f"显示时间: {display_time}")
            print()
        except Exception as e:
            print(f"解析失败: {date_str} {time_str} {timezone_str} - {e}")
            print()

if __name__ == "__main__":
    try:
        demo_timezone_features()
        demo_input_parsing()
    except Exception as e:
        print(f"演示过程中发生错误: {e}")
        import traceback
        traceback.print_exc()
