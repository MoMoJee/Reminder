#!/usr/bin/env python3
"""模拟CLI创建提醒的完整过程"""

import sys
import os
from datetime import datetime, timedelta

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.models import Reminder, NotificationLevel, TimeZoneHandling
from reminder.timezone_utils import TimeZoneUtils
from reminder.database import ReminderDatabase
from reminder.improved_notifier import ImprovedWindowsNotifier
from reminder.scheduler import SchedulerEngine

def simulate_cli_creation():
    """完全模拟CLI创建提醒的过程"""
    print("🔍 模拟CLI创建提醒的完整过程")
    print("=" * 50)
    
    # 1. 模拟CLI参数解析
    title = "老板的7点会议"
    content = "重要会议提醒"
    priority = NotificationLevel.CRITICAL
    timezone_str = "America/New_York"
    time_str = "2025-08-16 06:59:30"
    
    print(f"📋 模拟CLI参数:")
    print(f"  标题: {title}")
    print(f"  内容: {content}")
    print(f"  优先级: {priority.name}")
    print(f"  时区: {timezone_str}")
    print(f"  时间: {time_str}")
    
    # 2. 模拟CLI的时区处理（就像CLI代码那样）
    timezone_handling = TimeZoneHandling.SPECIFIC
    specific_timezone = timezone_str
    
    # 3. 创建提醒对象（就像CLI那样）
    reminder = Reminder(
        title=title,
        content=content,
        tags=[],
        priority=priority,
        timezone_handling=timezone_handling,
        specific_timezone=specific_timezone
    )
    
    # 4. 解析时间（就像CLI那样）
    trigger_time = TimeZoneUtils.parse_datetime_input(time_str, input_timezone=timezone_str)
    reminder.trigger_at = trigger_time
    reminder.next_trigger = trigger_time
    
    print(f"\n⏰ 时间解析结果:")
    print(f"  触发时间(UTC): {trigger_time}")
    print(f"  本地时间: {TimeZoneUtils.to_local(trigger_time)}")
    
    # 5. 模拟守护进程状态检查（这可能是关键！）
    # 假设守护进程离线
    daemon_running = False  # 模拟离线情况
    
    print(f"\n🔧 守护进程状态: {'运行中' if daemon_running else '离线'}")
    
    if not daemon_running:
        reminder.set_notification_context('daemon_offline', True)
        reminder.set_notification_context('created_when_offline', True)
        print(f"  设置了离线创建上下文")
    
    # 6. 调用 __post_init__（就像CLI那样）
    reminder.__post_init__()
    
    # 7. 保存到数据库
    database = ReminderDatabase()
    success = database.save_reminder(reminder)
    print(f"\n💾 保存到数据库: {'成功' if success else '失败'}")
    
    # 8. 从数据库重新加载（就像调度器那样）
    saved_reminder = database.get_reminder(reminder.id)
    
    if saved_reminder:
        print(f"\n📖 从数据库重新加载成功")
        
        # 9. 初始化通知器和调度器
        notifier = ImprovedWindowsNotifier()
        print(f"🔔 通知器初始化: {notifier.notification_method}")
        
        # 10. 设置通知上下文（就像调度器那样）
        from reminder.config_manager import ConfigManager
        config_manager = ConfigManager()
        scheduler = SchedulerEngine(database, notifier, config_manager=config_manager)
        scheduler._set_notification_context(saved_reminder)
        
        print(f"\n🔧 通知上下文:")
        print(f"  完整上下文: {saved_reminder.notification_context}")
        
        # 11. 构建通知内容
        title_built, message_built = notifier._build_notification_content(saved_reminder)
        
        print(f"\n📨 构建的通知内容:")
        print(f"  标题: '{title_built}'")
        print(f"  消息: '{message_built}'")
        
        # 12. 分析配置应用
        format_config = notifier.config.get('format', {})
        print(f"\n🔍 配置分析:")
        
        # 图标检查
        priority_icons = format_config.get('priority_icons', {})
        expected_icon = priority_icons.get(saved_reminder.priority.name, "📢")
        actual_icon = title_built.split(' ')[0] if title_built else "无"
        print(f"  期望图标: {expected_icon}")
        print(f"  实际图标: {actual_icon}")
        print(f"  图标正确: {'✅' if actual_icon == expected_icon else '❌'}")
        
        # 确认提示检查
        confirmation_config = format_config.get('confirmation_prompt', {})
        has_confirmation = "💡 提示：" in message_built
        should_have = saved_reminder.priority.name in confirmation_config.get('only_for_priorities', [])
        print(f"  应该有确认提示: {should_have}")
        print(f"  实际有确认提示: {has_confirmation}")
        print(f"  确认提示正确: {'✅' if has_confirmation == should_have else '❌'}")
        
        # 13. 实际发送通知
        print(f"\n🚀 发送通知:")
        result = notifier.send_notification(saved_reminder)
        print(f"  发送结果: {'成功' if result.success else '失败'}")
        
        # 清理
        database.delete_reminder(reminder.id)
        print(f"🧹 清理完成")
        
    else:
        print(f"❌ 无法从数据库重新加载提醒")

if __name__ == "__main__":
    simulate_cli_creation()
