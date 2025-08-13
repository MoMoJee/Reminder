#!/usr/bin/env python3
"""
详细测试不同过滤行为下的通知处理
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
import logging

# 设置日志级别
logging.basicConfig(level=logging.DEBUG)

def test_all_filter_behaviors():
    """测试所有过滤行为"""
    
    # 创建测试数据库和组件
    db = ReminderDatabase("../../debug_behaviors.sqlite")
    notifier = ImprovedWindowsNotifier()
    
    # 测试不同的过滤行为
    behaviors = [
        FilteredBehavior.IGNORE,
        FilteredBehavior.SILENT,
        FilteredBehavior.QUEUE,
        FilteredBehavior.LOG_ONLY
    ]
    
    for behavior in behaviors:
        print(f"\n=== 测试过滤行为: {behavior.value} ===")
        
        # 创建一个低优先级提醒
        reminder = Reminder(
            title=f"测试提醒 - {behavior.value}",
            content=f"测试过滤行为 {behavior.value}",
            priority=NotificationLevel.LOW,
            trigger_at=datetime.now() + timedelta(seconds=1)
        )
        
        print(f"创建的提醒ID: {reminder.id}")
        db.save_reminder(reminder)
        
        # 创建过滤器
        filter = NotificationLevelFilter("../../config.yaml", db)
        
        # 手动设置过滤配置
        filter.config.enabled = True
        filter.config.min_level = NotificationLevel.HIGH  # 只允许HIGH及以上
        filter.config.filtered_behavior = behavior
        
        print(f"过滤器配置: 最低等级={filter.config.min_level}, 行为={behavior.value}")
        
        # 测试过滤处理
        try:
            filter_result = filter.process_notification(reminder)
            print(f"过滤结果: allow={filter_result['allow']}, action={filter_result['action']}")
            
            # 测试调度器执行
            scheduler = SchedulerEngine(db, notifier, "../../config.yaml")
            scheduler.notification_filter = filter  # 使用我们配置的过滤器
            
            result = scheduler._execute_reminder(reminder)
            print(f"调度器执行结果: {result}")
            
        except Exception as e:
            print(f"异常: {e}")
            import traceback
            traceback.print_exc()

def test_edge_cases():
    """测试边界情况"""
    print("\n=== 测试边界情况 ===")
    
    # 创建空的提醒对象
    empty_reminder = Reminder()
    print(f"空提醒ID: {empty_reminder.id}")
    
    # 测试None id的情况（虽然不应该发生）
    broken_reminder = Reminder(title="测试")
    # 人为地将id设为None来测试错误处理
    broken_reminder.id = None
    
    try:
        db = ReminderDatabase("../../debug_edge.sqlite")
        notifier = ImprovedWindowsNotifier()
        
        print("测试发送空ID提醒...")
        result = notifier.send_notification(broken_reminder)
        print(f"结果: {result}")
        
    except Exception as e:
        print(f"预期的异常: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_all_filter_behaviors()
    test_edge_cases()
