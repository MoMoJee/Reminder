#!/usr/bin/env python3
"""
静默时段系统综合测试
测试自动调整、用户修改检测、持久化等完整功能
"""

import sys
import os
import time
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.config_manager import get_config_manager
from reminder.notification_filter import NotificationLevelFilter
from reminder.quiet_hours_filter import QuietHoursFilterManager
from reminder.database import ReminderDatabase
from reminder.models import NotificationLevel
from logger import logger

def test_complete_system():
    """完整系统测试"""
    print("=" * 70)
    print("静默时段系统综合测试")
    print("=" * 70)
    
    try:
        # 初始化组件
        config_manager = get_config_manager()
        database = ReminderDatabase("../../data/test_reminders.sqlite")
        notification_filter = NotificationLevelFilter("../../config.yaml", database)
        
        print(f"1. 创建并启动静默时段管理器...")
        quiet_manager = QuietHoursFilterManager(
            config_manager.get_raw_config(),
            notification_filter,
            config_manager
        )
        
        # 启动监控
        quiet_manager.start_monitoring()
        
        # 显示初始状态
        status = quiet_manager.get_status()
        print(f"初始状态:")
        print(f"  - 监控运行: {status['enabled']}")
        print(f"  - 当前时间: {status['current_time']}")
        print(f"  - 在静默时段: {status['in_quiet_hours']}")
        print(f"  - 当前时段: {status['current_period']}")
        print(f"  - 过滤器等级: {status['current_filter_level']}")
        print(f"  - 用户修改标志: {status['user_modified_filter']}")
        print(f"  - 静默时段数量: {status['quiet_periods_count']}")
        print()
        
        print(f"2. 测试静默时段状态查询...")
        test_times = ['08:00', '12:30', '14:30', '22:30', '02:00']
        for test_time in test_times:
            result = quiet_manager.test_quiet_hours(test_time)
            if 'error' not in result:
                icon = '🔇' if result['in_quiet_hours'] else '🔊'
                status_text = '在' if result['in_quiet_hours'] else '不在'
                period_text = f"({result['period_name']})" if result['period_name'] else ''
                print(f"  {test_time}: {icon} {status_text}静默时段 {period_text}")
            else:
                print(f"  {test_time}: 错误 - {result['error']}")
        print()
        
        print(f"3. 测试用户手动修改检测...")
        original_level = notification_filter.config.min_level
        print(f"  原始过滤器等级: {original_level.name}")
        
        # 模拟用户手动修改
        notification_filter.config.min_level = NotificationLevel.CRITICAL
        print(f"  手动修改为: {notification_filter.config.min_level.name}")
        
        # 等待检测
        time.sleep(2)
        quiet_manager.force_check()
        
        status = quiet_manager.get_status()
        print(f"  检测结果: {'✅ 已检测到' if status['user_modified_filter'] else '❌ 未检测到'}")
        print()
        
        print(f"4. 测试临时禁用功能...")
        quiet_manager.temporarily_disable_quiet_hours(2)  # 禁用2分钟
        
        status = quiet_manager.get_status()
        print(f"  临时禁用状态: {status['temporarily_disabled']}")
        print(f"  禁用截止时间: {status['disable_until']}")
        print()
        
        print(f"5. 测试状态恢复...")
        quiet_manager.enable_quiet_hours()
        quiet_manager.reset_user_modification()
        
        status = quiet_manager.get_status()
        print(f"  静默时段启用: {not status['temporarily_disabled']}")
        print(f"  用户修改标志: {status['user_modified_filter']}")
        print()
        
        print(f"6. 查询下一个静默时段...")
        next_period = quiet_manager.get_next_quiet_period()
        if next_period:
            period, start_time = next_period
            print(f"  下一个静默时段: {period.name}")
            print(f"  开始时间: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"  过滤器等级: {period.level_threshold.name}")
        else:
            print(f"  未找到下一个静默时段")
        print()
        
        print(f"7. 显示变更历史...")
        history = quiet_manager.filter_change_history
        if history:
            print(f"  过滤器变更历史 (最近 {len(history)} 条):")
            for i, change in enumerate(history[-5:], 1):  # 显示最近5条
                print(f"    {i}. {change['timestamp'].strftime('%H:%M:%S')} "
                      f"[{change['source']}] -> {change['level_name']}")
        else:
            print(f"  无变更历史")
        print()
        
        # 停止监控
        print(f"8. 停止监控...")
        quiet_manager.stop_monitoring()
        
        status = quiet_manager.get_status()
        print(f"  监控状态: {'已停止' if not status['enabled'] else '仍在运行'}")
        
        print("\n" + "=" * 70)
        print("综合测试完成 ✅")
        print("=" * 70)
        
    except Exception as e:
        logger.error(f"测试失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # 确保清理资源
        pass

if __name__ == "__main__":
    test_complete_system()
