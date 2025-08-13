#!/usr/bin/env python3
"""
调试 'NoneType' object has no attribute 'id' 错误
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.models import Reminder, NotificationLevel
from reminder.notification_filter import NotificationLevelFilter
from reminder.database import ReminderDatabase
from reminder.improved_notifier import ImprovedWindowsNotifier
from reminder.scheduler import SchedulerEngine
from datetime import datetime, timedelta
import logging

# 设置日志级别
logging.basicConfig(level=logging.DEBUG)

def test_none_error():
    """测试导致 NoneType 错误的场景"""
    
    # 创建测试数据库和组件
    db = ReminderDatabase("../../debug_test.sqlite")
    notifier = ImprovedWindowsNotifier()
    
    # 创建一个低优先级提醒
    low_priority_reminder = Reminder(
        title="低优先级测试",
        content="这是一个低优先级的提醒，应该被过滤",
        priority=NotificationLevel.LOW,
        trigger_at=datetime.now() + timedelta(seconds=1)
    )
    
    print(f"创建的提醒ID: {low_priority_reminder.id}")
    print(f"提醒优先级: {low_priority_reminder.priority}")
    
    # 保存到数据库
    db.save_reminder(low_priority_reminder)
    
    # 创建过滤器，设置为只允许 HIGH 及以上等级
    filter = NotificationLevelFilter("../../config.yaml", db)
    
    # 手动设置过滤配置来模拟问题
    filter.config.enabled = True
    filter.config.min_level = NotificationLevel.HIGH  # 只允许HIGH及以上
    filter.config.filtered_behavior = filter.config.filtered_behavior  # 使用当前配置
    
    print(f"过滤器配置: 最低等级={filter.config.min_level}, 行为={filter.config.filtered_behavior}")
    
    # 测试过滤处理
    filter_result = filter.process_notification(low_priority_reminder)
    print(f"过滤结果: {filter_result}")
    
    # 测试通知器发送
    if filter_result['allow']:
        reminder_to_send = filter_result.get('modified_reminder', low_priority_reminder)
        print(f"准备发送的提醒ID: {reminder_to_send.id if reminder_to_send else 'None'}")
        
        if reminder_to_send:
            try:
                result = notifier.send_notification(reminder_to_send)
                print(f"通知发送结果: {result}")
            except Exception as e:
                print(f"通知发送异常: {e}")
        else:
            print("reminder_to_send 为 None，无法发送通知")
    else:
        print("通知被过滤，不发送")
    
    # 测试调度器执行
    print("\n=== 测试调度器执行 ===")
    scheduler = SchedulerEngine(db, notifier, "../../config.yaml")
    
    try:
        result = scheduler._execute_reminder(low_priority_reminder)
        print(f"调度器执行结果: {result}")
    except Exception as e:
        print(f"调度器执行异常: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_none_error()
