#!/usr/bin/env python3
"""
测试删除操作和列表显示修复
"""

import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from reminder import ReminderDatabase, ReminderCLI, SchedulerEngine, WindowsNotifier
from reminder.models import Reminder, NotificationLevel
from datetime import datetime, timedelta

def test_list_and_delete_fixes():
    """测试列表显示和删除操作的修复"""
    print("=== 测试删除和列表功能修复 ===\n")
    
    # 使用测试数据库
    test_db_path = "../../test_data/fix_test.sqlite"
    Path(test_db_path).parent.mkdir(exist_ok=True)
    
    db = ReminderDatabase(test_db_path)
    notifier = WindowsNotifier()
    scheduler = SchedulerEngine(db, notifier)
    cli = ReminderCLI(db, scheduler)
    
    # 创建几个测试提醒
    test_reminders = [
        Reminder(
            title="测试提醒1",
            content="这是第一个测试提醒",
            priority=NotificationLevel.HIGH,
            trigger_at=datetime.now() + timedelta(minutes=5),
            tags=["测试", "高优先级"]
        ),
        Reminder(
            title="测试提醒2",
            content="这是第二个测试提醒",
            priority=NotificationLevel.NORMAL,
            trigger_at=datetime.now() + timedelta(hours=1),
            tags=["测试", "普通优先级"]
        ),
        Reminder(
            title="测试提醒3",
            content="这是第三个测试提醒",
            priority=NotificationLevel.LOW,
            trigger_at=datetime.now() + timedelta(days=1),
            tags=["测试", "低优先级"]
        )
    ]
    
    # 添加到数据库
    created_ids = []
    for reminder in test_reminders:
        if db.save_reminder(reminder):
            created_ids.append(reminder.id)
            print(f"✓ 创建测试提醒: {reminder.title} (ID: {reminder.id})")
    
    print(f"\n已创建 {len(created_ids)} 个测试提醒\n")
    
    # 测试列表显示 - 详细格式
    print("1. 测试详细格式列表显示:")
    print("-" * 50)
    class MockArgs:
        status = None
        all = False
        compact = False
    
    mock_args = MockArgs()
    cli.list_reminders(mock_args)
    
    # 测试列表显示 - 紧凑格式
    print("\n2. 测试紧凑格式列表显示:")
    print("-" * 50)
    mock_args.compact = True
    cli.list_reminders(mock_args)
    
    # 测试删除操作
    if created_ids:
        print(f"\n3. 测试删除操作:")
        print("-" * 50)
        
        # 测试删除存在的提醒
        class MockDeleteArgs:
            def __init__(self, reminder_id):
                self.id = reminder_id
        
        delete_args = MockDeleteArgs(created_ids[0])
        print(f"删除第一个提醒 (ID: {created_ids[0][:8]}...):")
        cli.delete_reminder(delete_args)
        
        # 测试删除不存在的提醒
        print(f"\n删除不存在的提醒:")
        fake_delete_args = MockDeleteArgs("non-existent-id-12345")
        cli.delete_reminder(fake_delete_args)
        
        # 再次列出提醒确认删除成功
        print(f"\n4. 删除后的提醒列表:")
        print("-" * 50)
        mock_args.compact = False
        cli.list_reminders(mock_args)
    
    # 清理测试数据
    print(f"\n清理剩余测试数据...")
    for reminder_id in created_ids[1:]:  # 跳过已删除的第一个
        if db.delete_reminder(reminder_id):
            print(f"✓ 清理提醒: {reminder_id[:8]}...")
    
    print("\n=== 测试完成 ===")

if __name__ == "__main__":
    test_list_and_delete_fixes()
