#!/usr/bin/env python3
"""
检查特定提醒ID的数据
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.database import ReminderDatabase
from reminder.models import Reminder
from reminder.notification_filter import NotificationLevelFilter
from reminder.improved_notifier import ImprovedWindowsNotifier
from reminder.scheduler import SchedulerEngine

def check_specific_reminders():
    """检查导致错误的特定提醒"""
    
    # 这些是日志中出现错误的提醒ID
    problem_ids = [
        "8af016ef-e711-4623-adbc-6d256914bcc6",
        "342cd6c8-e505-4530-8184-d583e22e369a"
    ]
    
    db = ReminderDatabase("../../data/reminders.sqlite")
    
    for reminder_id in problem_ids:
        print(f"\n=== 检查提醒: {reminder_id} ===")
        
        try:
            reminder = db.get_reminder(reminder_id)
            
            if reminder:
                print(f"提醒存在:")
                print(f"  ID: {reminder.id}")
                print(f"  标题: {reminder.title}")
                print(f"  内容: {reminder.content}")
                print(f"  优先级: {reminder.priority}")
                print(f"  状态: {reminder.status}")
                print(f"  触发时间: {reminder.trigger_at}")
                print(f"  下次触发: {reminder.next_trigger}")
                
                # 测试过滤器处理
                filter = NotificationLevelFilter("../../config.yaml", db)
                print(f"\n测试过滤器...")
                filter_result = filter.process_notification(reminder)
                print(f"过滤结果: {filter_result}")
                
                # 测试通知器
                print(f"\n测试通知器...")
                notifier = ImprovedWindowsNotifier()
                
                if filter_result['allow']:
                    reminder_to_send = filter_result.get('modified_reminder', reminder)
                    
                    if reminder_to_send is None:
                        print("ERROR: reminder_to_send 是 None!")
                    else:
                        print(f"准备发送的提醒ID: {reminder_to_send.id}")
                        print(f"准备发送的提醒类型: {type(reminder_to_send)}")
                        print(f"准备发送的提醒是否有id属性: {hasattr(reminder_to_send, 'id')}")
                        
                        try:
                            result = notifier.send_notification(reminder_to_send)
                            print(f"通知发送结果: {result}")
                        except Exception as e:
                            print(f"通知发送异常: {e}")
                            import traceback
                            traceback.print_exc()
                else:
                    print("通知被过滤，不发送")
                
            else:
                print("提醒不存在或已删除")
                
        except Exception as e:
            print(f"检查提醒时发生异常: {e}")
            import traceback
            traceback.print_exc()

def check_all_active_reminders():
    """检查所有活跃提醒"""
    print("\n=== 检查所有活跃提醒 ===")
    
    db = ReminderDatabase("../../data/reminders.sqlite")
    
    try:
        from reminder.models import ReminderStatus
        reminders = db.get_all_reminders(ReminderStatus.ACTIVE)
        
        print(f"找到 {len(reminders)} 个活跃提醒:")
        
        for i, reminder in enumerate(reminders):
            print(f"\n{i+1}. {reminder.id}")
            print(f"   标题: {reminder.title}")
            print(f"   优先级: {reminder.priority}")
            print(f"   状态: {reminder.status}")
            print(f"   ID类型: {type(reminder.id)}")
            print(f"   ID值: {repr(reminder.id)}")
            
            # 检查是否有None值
            if reminder.id is None:
                print("   ⚠️  ID 是 None!")
            
            if not hasattr(reminder, 'id'):
                print("   ⚠️  缺少 id 属性!")
                
    except Exception as e:
        print(f"检查活跃提醒时发生异常: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    check_specific_reminders()
    check_all_active_reminders()
