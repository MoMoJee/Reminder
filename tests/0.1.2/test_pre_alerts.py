#!/usr/bin/env python3
"""
测试PreAlert提前提醒功能
"""

import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from reminder import (
    Reminder, ReminderDatabase, SchedulerEngine, WindowsNotifier,
    NotificationLevel, ReminderStatus, PreAlert, TimeZoneUtils
)
from logger import logger

def test_pre_alerts():
    """测试提前提醒功能"""
    print("🧪 测试PreAlert提前提醒功能")
    print("=" * 50)
    
    # 初始化组件
    db = ReminderDatabase("test_pre_alerts.sqlite")
    notifier = WindowsNotifier()
    scheduler = SchedulerEngine(db, notifier)
    
    print("✅ 组件初始化完成")
    
    # 创建带提前提醒的测试提醒
    current_time = TimeZoneUtils.now_utc()
    
    test_reminder = Reminder(
        id="test_pre_alert_demo",
        title="重要会议演示",
        content="这是一个测试提前提醒功能的演示会议",
        priority=NotificationLevel.HIGH,
        trigger_at=current_time + timedelta(seconds=90),  # 90秒后主要提醒
        pre_alerts=[
            PreAlert(
                offset=timedelta(seconds=60),  # 60秒前（即30秒后触发）
                level=NotificationLevel.NORMAL,
                message_template="📢 提前提醒：1分钟后有重要会议",
                triggered=False
            ),
            PreAlert(
                offset=timedelta(seconds=30),  # 30秒前（即60秒后触发）
                level=NotificationLevel.HIGH,
                message_template="⚡ 最后提醒：30秒后会议即将开始！",
                triggered=False
            )
        ],
        tags=["测试", "会议"]
    )
    
    # 保存到数据库
    success = db.save_reminder(test_reminder)
    if success:
        print(f"✅ 测试提醒已保存: {test_reminder.id}")
    else:
        print("❌ 保存测试提醒失败")
        return
    
    # 显示时间计划
    print(f"\n⏰ 时间计划:")
    print(f"   当前时间: {current_time.strftime('%H:%M:%S')}")
    print(f"   提前提醒1: {(current_time + timedelta(seconds=30)).strftime('%H:%M:%S')} (30秒后)")
    print(f"   提前提醒2: {(current_time + timedelta(seconds=60)).strftime('%H:%M:%S')} (60秒后)")
    print(f"   主要提醒: {(current_time + timedelta(seconds=90)).strftime('%H:%M:%S')} (90秒后)")
    
    # 启动调度器
    scheduler.start()
    print("✅ 调度器已启动")
    
    # 添加提醒到调度队列
    scheduler.add_reminder(test_reminder)
    print("✅ 提醒已添加到调度队列")
    
    # 监控提醒状态
    print(f"\n🔍 开始监控提醒状态...")
    print("   等待提前提醒触发...")
    
    try:
        # 监控2分钟
        for i in range(120):
            time.sleep(1)
            
            # 每10秒检查一次状态
            if i % 10 == 0:
                current_reminder = db.get_reminder("test_pre_alert_demo")
                if current_reminder:
                    triggered_alerts = [alert for alert in current_reminder.pre_alerts if alert.triggered]
                    print(f"   已触发的提前提醒: {len(triggered_alerts)}/{len(current_reminder.pre_alerts)}")
                    
                    for j, alert in enumerate(current_reminder.pre_alerts):
                        status = "✅ 已触发" if alert.triggered else "⏳ 等待中"
                        trigger_time = alert.get_trigger_time(current_reminder.trigger_at or current_time + timedelta(seconds=90))
                        print(f"     提前提醒{j+1}: {status} (计划: {trigger_time.strftime('%H:%M:%S')})")
                
                if current_reminder and current_reminder.status == ReminderStatus.COMPLETED:
                    print("✅ 主要提醒已完成")
                    break
                    
        print("\n🏁 监控结束")
        
    except KeyboardInterrupt:
        print("\n⚠️ 用户中断测试")
    
    finally:
        # 停止调度器
        scheduler.stop()
        print("✅ 调度器已停止")
        
        # 显示最终状态
        final_reminder = db.get_reminder("test_pre_alert_demo")
        if final_reminder:
            print(f"\n📊 最终状态:")
            print(f"   提醒状态: {final_reminder.status.value}")
            print(f"   触发次数: {final_reminder.trigger_count}")
            
            print(f"   提前提醒状态:")
            for i, alert in enumerate(final_reminder.pre_alerts):
                status = "✅ 已触发" if alert.triggered else "❌ 未触发"
                triggered_time = alert.triggered_at.strftime('%H:%M:%S') if alert.triggered_at else "无"
                print(f"     {i+1}. {status} (触发时间: {triggered_time})")
        
        # 查看通知日志
        print(f"\n📋 通知日志:")
        with db._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT reminder_id, timestamp, success, error_message 
                FROM notification_logs 
                WHERE reminder_id LIKE 'test_pre_alert_demo%'
                ORDER BY timestamp
            ''')
            logs = cursor.fetchall()
            
            for log in logs:
                status = "✅" if log[2] else "❌"
                print(f"     {status} {log[0]} - {log[1]}")

def main():
    """主函数"""
    try:
        test_pre_alerts()
    except Exception as e:
        logger.error(f"测试失败: {e}")
        print(f"❌ 测试失败: {e}")

if __name__ == "__main__":
    main()
