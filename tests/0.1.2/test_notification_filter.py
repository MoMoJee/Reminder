#!/usr/bin/env python3
"""
测试通知等级过滤功能
"""

import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from reminder import (
    Reminder, ReminderDatabase, SchedulerEngine, WindowsNotifier,
    NotificationLevel, ReminderStatus, TimeZoneUtils
)
from reminder.notification_filter import NotificationLevelFilter, FilteredBehavior
from logger import logger

def test_notification_filter():
    """测试通知过滤功能"""
    print("🎯 测试通知等级过滤功能")
    print("=" * 50)
    
    # 初始化组件
    db = ReminderDatabase("../../test_notification_filter.sqlite")
    notifier = WindowsNotifier()
    scheduler = SchedulerEngine(db, notifier)
    
    print("✅ 组件初始化完成")
    
    # 显示当前过滤器状态
    filter_status = scheduler.get_notification_filter_status()
    print(f"\n📊 过滤器状态:")
    print(f"   启用: {filter_status['enabled']}")
    print(f"   最低等级: {filter_status['current_min_level']}")
    print(f"   过滤行为: {filter_status['filtered_behavior']}")
    
    # 设置过滤等级为NORMAL（只允许NORMAL及以上等级）
    scheduler.update_notification_filter_level(NotificationLevel.NORMAL)
    print(f"\n🔧 设置过滤等级为 NORMAL")
    
    # 创建不同等级的测试提醒
    current_time = TimeZoneUtils.now_utc()
    
    test_reminders = [
        Reminder(
            id="test_critical",
            title="CRITICAL 紧急提醒",
            content="这是一个紧急级别的提醒",
            priority=NotificationLevel.CRITICAL,
            trigger_at=current_time + timedelta(seconds=10),
            tags=["测试", "紧急"]
        ),
        Reminder(
            id="test_high", 
            title="HIGH 高优先级提醒",
            content="这是一个高优先级的提醒",
            priority=NotificationLevel.HIGH,
            trigger_at=current_time + timedelta(seconds=20),
            tags=["测试", "高优先级"]
        ),
        Reminder(
            id="test_normal",
            title="NORMAL 普通提醒",
            content="这是一个普通的提醒",
            priority=NotificationLevel.NORMAL,
            trigger_at=current_time + timedelta(seconds=30),
            tags=["测试", "普通"]
        ),
        Reminder(
            id="test_low",
            title="LOW 低优先级提醒",
            content="这是一个低优先级的提醒",
            priority=NotificationLevel.LOW,
            trigger_at=current_time + timedelta(seconds=40),
            tags=["测试", "低优先级"]
        ),
        Reminder(
            id="test_debug",
            title="DEBUG 调试提醒",
            content="这是一个调试级别的提醒",
            priority=NotificationLevel.DEBUG,
            trigger_at=current_time + timedelta(seconds=50),
            tags=["测试", "调试"]
        )
    ]
    
    # 保存所有测试提醒
    for reminder in test_reminders:
        db.save_reminder(reminder)
        print(f"✅ 创建测试提醒: {reminder.title}")
    
    print(f"\n⏰ 预期行为:")
    print(f"   CRITICAL, HIGH, NORMAL: 应该正常通知")
    print(f"   LOW, DEBUG: 应该被过滤（当前行为: {filter_status['filtered_behavior']}）")
    
    # 启动调度器
    scheduler.start()
    print("\n🚀 调度器已启动，开始监控...")
    
    # 添加所有提醒到调度队列
    for reminder in test_reminders:
        scheduler.add_reminder(reminder)
    
    try:
        # 监控1分钟
        for i in range(60):
            time.sleep(1)
            
            # 每10秒检查一次状态
            if i % 10 == 0 and i > 0:
                current_filter_status = scheduler.get_notification_filter_status()
                print(f"\n📋 过滤状态 ({i}s):")
                print(f"   队列中过滤通知: {current_filter_status['queue_total']}")
                if current_filter_status['queue_by_level']:
                    for level, count in current_filter_status['queue_by_level'].items():
                        print(f"     {level}: {count}")
        
        print(f"\n🔄 测试过滤行为变更...")
        
        # 测试不同的过滤行为
        behaviors_to_test = [
            (FilteredBehavior.SILENT, "静默通知"),
            (FilteredBehavior.QUEUE, "排队等待"),
            (FilteredBehavior.LOG_ONLY, "仅记录日志"),
            (FilteredBehavior.IGNORE, "完全忽略")
        ]
        
        for behavior, description in behaviors_to_test:
            print(f"\n🎛️ 设置过滤行为为: {description}")
            scheduler.notification_filter.set_filtered_behavior(behavior)
            
            # 创建一个低优先级测试提醒
            test_low_reminder = Reminder(
                id=f"test_behavior_{behavior.value}",
                title=f"测试 {behavior.value.upper()} 行为",
                content=f"这是测试 {description} 行为的提醒",
                priority=NotificationLevel.LOW,
                trigger_at=TimeZoneUtils.now_utc() + timedelta(seconds=5),
                tags=["测试", "行为"]
            )
            
            db.save_reminder(test_low_reminder)
            scheduler.add_reminder(test_low_reminder)
            
            # 等待触发
            time.sleep(10)
        
        print(f"\n🔧 测试过滤等级变更...")
        
        # 将过滤等级降低到DEBUG（允许所有等级）
        reprocessed = scheduler.update_notification_filter_level(NotificationLevel.DEBUG)
        print(f"📤 重新处理了 {reprocessed} 个排队通知")
        
        # 等待一段时间观察结果
        time.sleep(10)
        
    except KeyboardInterrupt:
        print("\n⚠️ 用户中断测试")
    
    finally:
        # 停止调度器
        scheduler.stop()
        print("\n✅ 调度器已停止")
        
        # 显示最终状态
        final_status = scheduler.get_notification_filter_status()
        print(f"\n📊 最终过滤器状态:")
        print(f"   最低等级: {final_status['current_min_level']}")
        print(f"   过滤行为: {final_status['filtered_behavior']}")
        print(f"   剩余队列: {final_status['queue_total']}")
        
        # 显示通知日志统计
        print(f"\n📋 通知日志统计:")
        with db._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT 
                    CASE 
                        WHEN reminder_id LIKE '%_filtered' THEN '过滤'
                        WHEN reminder_id LIKE '%_silent' THEN '静默'
                        WHEN reminder_id LIKE '%_logged' THEN '记录'
                        ELSE '正常'
                    END as type,
                    COUNT(*) as count
                FROM notification_logs 
                WHERE reminder_id LIKE 'test_%'
                GROUP BY type
                ORDER BY count DESC
            ''')
            
            for row in cursor.fetchall():
                print(f"   {row[0]}: {row[1]}")

def test_filter_cli():
    """测试过滤器CLI命令"""
    print(f"\n🖥️ 测试过滤器CLI命令")
    print("=" * 40)
    
    # 这里可以添加CLI命令测试
    print("可以使用以下CLI命令测试过滤功能:")
    print("  reminder filter status          # 查看过滤状态")
    print("  reminder filter level normal    # 设置最低等级为normal")
    print("  reminder filter behavior silent # 设置过滤行为为静默")
    print("  reminder filter cleanup         # 清理过期队列")

def main():
    """主函数"""
    try:
        test_notification_filter()
        test_filter_cli()
    except Exception as e:
        logger.error(f"测试失败: {e}")
        print(f"❌ 测试失败: {e}")

if __name__ == "__main__":
    main()
