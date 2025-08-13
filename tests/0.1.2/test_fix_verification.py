#!/usr/bin/env python3
"""
完整测试修复后的通知过滤功能
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.models import Reminder, NotificationLevel
from reminder.notification_filter import NotificationLevelFilter, FilteredBehavior
from reminder.database import ReminderDatabase
from reminder.improved_notifier import ImprovedWindowsNotifier
from reminder.scheduler import SchedulerEngine
from datetime import datetime, timedelta

def test_all_scenarios():
    """测试所有修复后的场景"""
    
    print("=== 测试修复后的通知过滤功能 ===\n")
    
    db = ReminderDatabase("../../test_fix.sqlite")
    notifier = ImprovedWindowsNotifier()
    
    # 测试场景1：过滤器禁用时
    print("1. 测试过滤器禁用...")
    filter_disabled = NotificationLevelFilter("../../config.yaml", db)
    filter_disabled.config.enabled = False
    
    reminder = Reminder(
        title="测试禁用过滤器", 
        content="过滤器被禁用时的测试",
        priority=NotificationLevel.LOW
    )
    
    result = filter_disabled.process_notification(reminder)
    print(f"   结果: allow={result['allow']}, action={result['action']}")
    print(f"   modified_reminder是否为None: {result['modified_reminder'] is None}")
    
    if not result['modified_reminder'] is None:
        print(f"   ✅ modified_reminder正确返回: {result['modified_reminder'].id}")
    else:
        print(f"   ❌ modified_reminder为None")
    
    # 测试场景2：正常通过过滤
    print("\n2. 测试正常通过过滤...")
    filter_normal = NotificationLevelFilter("../../config.yaml", db)
    filter_normal.config.enabled = True
    filter_normal.config.min_level = NotificationLevel.LOW  # 允许所有等级
    
    result = filter_normal.process_notification(reminder)
    print(f"   结果: allow={result['allow']}, action={result['action']}")
    print(f"   modified_reminder是否为None: {result['modified_reminder'] is None}")
    
    if not result['modified_reminder'] is None:
        print(f"   ✅ modified_reminder正确返回: {result['modified_reminder'].id}")
    else:
        print(f"   ❌ modified_reminder为None")
    
    # 测试场景3：静默通知
    print("\n3. 测试静默通知...")
    filter_silent = NotificationLevelFilter("../../config.yaml", db)
    filter_silent.config.enabled = True
    filter_silent.config.min_level = NotificationLevel.HIGH  # 只允许HIGH及以上
    filter_silent.config.filtered_behavior = FilteredBehavior.SILENT
    
    result = filter_silent.process_notification(reminder)
    print(f"   结果: allow={result['allow']}, action={result['action']}")
    print(f"   modified_reminder是否为None: {result['modified_reminder'] is None}")
    
    if not result['modified_reminder'] is None:
        print(f"   ✅ 静默提醒ID: {result['modified_reminder'].id}")
        print(f"   ✅ 静默提醒标题: {result['modified_reminder'].title}")
    else:
        print(f"   ❌ modified_reminder为None")
    
    # 测试场景4：调度器集成测试
    print("\n4. 测试调度器执行...")
    scheduler = SchedulerEngine(db, notifier, "../../config.yaml")
    
    # 测试正常通知
    reminder_normal = Reminder(
        title="调度器测试 - 正常",
        content="这是一个正常优先级的提醒",
        priority=NotificationLevel.NORMAL
    )
    
    try:
        result = scheduler._execute_reminder(reminder_normal)
        print(f"   正常提醒执行结果: {result.success}")
        if not result.success:
            print(f"   错误信息: {result.error_message}")
        else:
            print(f"   ✅ 正常提醒执行成功")
    except Exception as e:
        print(f"   ❌ 正常提醒执行异常: {e}")
        import traceback
        traceback.print_exc()
    
    # 测试被过滤的通知
    reminder_filtered = Reminder(
        title="调度器测试 - 被过滤",
        content="这是一个低优先级的提醒，应该被过滤",
        priority=NotificationLevel.LOW
    )
    
    # 设置过滤器只允许HIGH及以上
    scheduler.notification_filter.config.min_level = NotificationLevel.HIGH
    scheduler.notification_filter.config.filtered_behavior = FilteredBehavior.SILENT
    
    try:
        result = scheduler._execute_reminder(reminder_filtered)
        print(f"   过滤提醒执行结果: {result.success}")
        if not result.success:
            print(f"   错误信息: {result.error_message}")
        else:
            print(f"   ✅ 过滤提醒执行成功(静默通知)")
    except Exception as e:
        print(f"   ❌ 过滤提醒执行异常: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n=== 修复验证完成 ===")

if __name__ == "__main__":
    test_all_scenarios()
