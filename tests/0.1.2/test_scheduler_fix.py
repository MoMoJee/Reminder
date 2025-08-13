#!/usr/bin/env python3
"""
测试修复后的调度器对特定提醒ID的处理
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.database import ReminderDatabase
from reminder.improved_notifier import ImprovedWindowsNotifier
from reminder.scheduler import SchedulerEngine

def test_specific_scheduler_execution():
    """测试调度器对特定提醒的执行"""
    
    problem_ids = [
        "8af016ef-e711-4623-adbc-6d256914bcc6",
        "342cd6c8-e505-4530-8184-d583e22e369a"
    ]
    
    db = ReminderDatabase("../../data/reminders.sqlite")
    notifier = ImprovedWindowsNotifier()
    scheduler = SchedulerEngine(db, notifier, "../../config.yaml")
    
    print("=== 测试修复后的调度器执行 ===\n")
    
    for reminder_id in problem_ids:
        print(f"测试提醒ID: {reminder_id}")
        
        reminder = db.get_reminder(reminder_id)
        if reminder:
            try:
                result = scheduler._execute_reminder(reminder)
                print(f"  ✅ 执行成功: {result.success}")
                if result.error_message:
                    print(f"  消息: {result.error_message}")
                print()
            except Exception as e:
                print(f"  ❌ 执行异常: {e}")
                import traceback
                traceback.print_exc()
                print()
        else:
            print(f"  提醒不存在")
            print()

if __name__ == "__main__":
    test_specific_scheduler_execution()
