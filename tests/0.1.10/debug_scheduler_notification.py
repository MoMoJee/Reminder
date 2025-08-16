#!/usr/bin/env python3
"""完全模拟真实调度器环境的调试脚本"""

import sys
import os
from datetime import datetime, timedelta

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.models import Reminder, NotificationLevel
from reminder.config_manager import ConfigManager
from reminder.improved_notifier import ImprovedWindowsNotifier
from reminder.database import ReminderDatabase
from reminder.scheduler import SchedulerEngine

def debug_scheduler_notification():
    """完全模拟调度器的通知发送过程"""
    print("🔍 完全模拟调度器的通知发送过程")
    print("=" * 60)
    
    # 1. 初始化配置管理器（就像main.py那样）
    config_manager = ConfigManager()
    print(f"📋 配置管理器初始化完成")
    
    # 2. 初始化数据库（就像main.py那样）
    database = ReminderDatabase()
    print(f"🗄️ 数据库初始化完成")
    
    # 3. 初始化通知器（就像main.py那样）
    notifier = ImprovedWindowsNotifier()
    print(f"🔔 通知器初始化完成，使用方法: {notifier.notification_method}")
    
    # 4. 初始化调度器（就像main.py那样）
    scheduler = SchedulerEngine(database, notifier, config_manager=config_manager)
    print(f"⏰ 调度器初始化完成")
    
    # 5. 创建测试提醒（就像你的命令那样）
    print(f"\n🔸 创建测试提醒")
    
    test_reminder = Reminder(
        title="老板的7点会议",
        content="重要会议提醒",
        trigger_at=datetime.now() + timedelta(seconds=5),  # 5秒后触发
        priority=NotificationLevel.CRITICAL
    )
    test_reminder.__post_init__()
    
    # 6. 保存到数据库（就像CLI那样）
    success = database.save_reminder(test_reminder)
    reminder_id = test_reminder.id
    print(f"📝 提醒已保存到数据库: {reminder_id} (成功: {success})")
    
    # 7. 模拟调度器的通知发送逻辑
    print(f"\n🔸 模拟调度器通知发送")
    
    # 从数据库重新加载（就像调度器那样）
    saved_reminder = database.get_reminder(reminder_id)
    if saved_reminder:
        print(f"📖 从数据库加载提醒: {saved_reminder.title}")
        
        # 设置通知上下文（就像调度器那样）
        scheduler._set_notification_context(saved_reminder)
        print(f"🔧 通知上下文设置完成")
        
        # 调试通知器配置
        print(f"\n📋 通知器配置调试:")
        print(f"  完整配置: {notifier.config}")
        
        format_config = notifier.config.get('format', {})
        print(f"  格式配置: {format_config}")
        
        # 构建通知内容（就像通知器那样）
        title, message = notifier._build_notification_content(saved_reminder)
        print(f"\n📨 构建的通知内容:")
        print(f"  标题: {title}")
        print(f"  消息: {message}")
        
        # 分析配置应用情况
        print(f"\n🔍 配置应用分析:")
        
        # 图标检查
        priority_icons = format_config.get('priority_icons', {})
        expected_icon = priority_icons.get(saved_reminder.priority.name, "📢")
        actual_icon = title.split(' ')[0] if title else "无"
        print(f"  优先级: {saved_reminder.priority.name}")
        print(f"  期望图标: {expected_icon}")
        print(f"  实际图标: {actual_icon}")
        print(f"  图标正确: {'✅' if actual_icon == expected_icon else '❌'}")
        
        # 确认提示检查
        confirmation_config = format_config.get('confirmation_prompt', {})
        has_confirmation = "💡 提示：" in message
        should_have = saved_reminder.priority.name in confirmation_config.get('only_for_priorities', [])
        print(f"  应该有确认提示: {should_have}")
        print(f"  实际有确认提示: {has_confirmation}")
        print(f"  确认提示正确: {'✅' if has_confirmation == should_have else '❌'}")
        
        # 实际发送通知
        print(f"\n🚀 实际发送通知:")
        result = notifier.send_notification(saved_reminder)
        print(f"  发送结果: {'成功' if result.success else '失败'}")
        
    else:
        print(f"❌ 无法从数据库加载提醒")
    
    # 清理
    try:
        database.delete_reminder(reminder_id)
        print(f"🧹 清理测试数据完成")
    except:
        pass

if __name__ == "__main__":
    debug_scheduler_notification()
