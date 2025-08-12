"""
时区处理功能使用说明和示例

修复完成的功能：
1. 数据库中统一存储UTC时间
2. 在通知器、调度器等中正确使用UTC时间和本地时间的转换
3. 在新增某些提醒的时候，可以使用UTC输入，也可以用本地时间
"""

from reminder import TimeZoneUtils, Reminder, ReminderDatabase, NotificationLevel
from datetime import timedelta

def usage_examples():
    """使用示例"""
    print("=== 智能提醒器时区处理功能使用指南 ===\n")
    
    # 1. 基本时区工具使用
    print("1. 基本时区工具使用:")
    print("   获取当前时间:")
    print(f"     TimeZoneUtils.now_utc()     -> {TimeZoneUtils.now_utc()}")
    print(f"     TimeZoneUtils.now_local()   -> {TimeZoneUtils.now_local()}")
    print()
    
    # 2. 时间输入解析
    print("2. 时间输入解析:")
    print("   本地时间输入:")
    local_time = TimeZoneUtils.parse_datetime_input("2025-12-25", "14:30")
    print(f"     输入: 2025-12-25 14:30 (本地)")
    print(f"     存储: {local_time} (UTC)")
    print(f"     显示: {TimeZoneUtils.format_for_display(local_time)}")
    print()
    
    print("   UTC时间输入:")
    utc_time = TimeZoneUtils.parse_datetime_input("2025-12-25 06:30", input_timezone="UTC")
    print(f"     输入: 2025-12-25 06:30 UTC")
    print(f"     存储: {utc_time} (UTC)")
    print(f"     显示: {TimeZoneUtils.format_for_display(utc_time)}")
    print()
    
    # 3. 创建提醒示例
    print("3. 创建提醒示例:")
    db = ReminderDatabase("example_timezone.sqlite")
    
    # 使用本地时间创建提醒
    reminder1 = Reminder(
        title="本地时间提醒",
        content="这是使用本地时间创建的提醒",
        trigger_at=TimeZoneUtils.parse_datetime_input("2025-08-15", "15:30"),
        priority=NotificationLevel.NORMAL
    )
    
    # 使用UTC时间创建提醒
    reminder2 = Reminder(
        title="UTC时间提醒",
        content="这是使用UTC时间创建的提醒",
        trigger_at=TimeZoneUtils.parse_datetime_input("2025-08-15 07:30", input_timezone="UTC"),
        priority=NotificationLevel.HIGH
    )
    
    # 创建倒计时提醒
    reminder3 = Reminder(
        title="倒计时提醒",
        content="这是一个5分钟倒计时",
        duration=timedelta(minutes=5),
        priority=NotificationLevel.NORMAL
    )
    
    # 保存到数据库
    db.save_reminder(reminder1)
    db.save_reminder(reminder2) 
    db.save_reminder(reminder3)
    
    print(f"   提醒1 (本地输入): {reminder1.title}")
    print(f"     触发时间: {TimeZoneUtils.format_for_display(reminder1.trigger_at)}")
    print(f"     存储为UTC: {reminder1.trigger_at}")
    print()
    
    print(f"   提醒2 (UTC输入): {reminder2.title}")
    print(f"     触发时间: {TimeZoneUtils.format_for_display(reminder2.trigger_at)}")
    print(f"     存储为UTC: {reminder2.trigger_at}")
    print()
    
    print(f"   提醒3 (倒计时): {reminder3.title}")
    print(f"     开始时间: {TimeZoneUtils.format_for_display(reminder3.countdown_start)}")
    print(f"     触发时间: {TimeZoneUtils.format_for_display(reminder3.next_trigger)}")
    print()

def cli_usage_examples():
    """CLI使用示例"""
    print("4. CLI命令行使用示例:")
    print()
    print("   创建本地时间提醒:")
    print('     python main.py create "会议提醒" -t "2025-08-15 14:30"')
    print()
    print("   创建UTC时间提醒:")
    print('     python main.py create "国际会议" -t "2025-08-15 06:30" --timezone UTC')
    print()
    print("   创建倒计时提醒:")
    print('     python main.py create "休息提醒" -d "30m"')
    print()
    print("   查看提醒列表 (时间会自动转换为本地时间显示):")
    print('     python main.py list')
    print()

def database_timezone_info():
    """数据库时区信息"""
    print("5. 数据库时区处理说明:")
    print("   - 所有时间字段在数据库中统一存储为UTC时间")
    print("   - trigger_at, countdown_start, created_at, updated_at 等都是UTC")
    print("   - 读取时自动添加UTC时区信息")
    print("   - 显示时自动转换为本地时间")
    print()

def migration_notes():
    """迁移说明"""
    print("6. 从旧版本迁移的注意事项:")
    print("   - 修复了 datetime.utcnow() 已弃用的问题")
    print("   - 统一使用 TimeZoneUtils.now_utc() 获取当前UTC时间")
    print("   - 改进了时区处理，支持 pytz 和 zoneinfo")
    print("   - CLI 支持 --timezone 参数指定输入时区")
    print("   - 显示时间统一使用 TimeZoneUtils.format_for_display()")
    print()

if __name__ == "__main__":
    usage_examples()
    cli_usage_examples()
    database_timezone_info()
    migration_notes()
    print("=== 时区处理功能修复完成 ===")
