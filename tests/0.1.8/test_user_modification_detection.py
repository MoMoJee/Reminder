#!/usr/bin/env python3
"""
测试改进的用户修改检测功能
"""

import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.config_manager import get_config_manager
from reminder.notification_filter import NotificationLevelFilter
from reminder.quiet_hours_filter import QuietHoursFilterManager
from reminder.database import ReminderDatabase
from reminder.models import NotificationLevel
from logger import logger

def test_user_modification_detection():
    """测试用户修改检测功能"""
    print("=" * 70)
    print("测试改进的用户修改检测功能")
    print("=" * 70)
    
    try:
        # 初始化组件
        config_manager = get_config_manager()
        database = ReminderDatabase("../../data/test_reminders.sqlite")
        notification_filter = NotificationLevelFilter("../../config.yaml", database)
        
        print(f"1. 创建静默时段管理器...")
        quiet_manager = QuietHoursFilterManager(
            config_manager.get_raw_config(),
            notification_filter,
            config_manager
        )
        
        # 启动监控
        quiet_manager.start_monitoring()
        
        status = quiet_manager.get_status()
        print(f"初始状态:")
        print(f"  - 用户修改标志: {status['user_modified_filter']}")
        print(f"  - 过滤器等级: {status['current_filter_level']}")
        print()
        
        print(f"2. 测试静默时段系统内部修改（不应该触发用户修改标志）...")
        # 使用静默时段系统的方式修改
        notification_filter.update_filter_level(NotificationLevel.CRITICAL, source="quiet_hours")
        time.sleep(0.5)
        
        status = quiet_manager.get_status()
        print(f"静默时段系统修改后:")
        print(f"  - 用户修改标志: {status['user_modified_filter']} (应该是 False)")
        print(f"  - 过滤器等级: {status['current_filter_level']}")
        print()
        
        print(f"3. 测试用户手动修改（应该触发用户修改标志）...")
        # 模拟用户手动修改
        notification_filter.update_filter_level(NotificationLevel.LOW, source="manual")
        time.sleep(0.5)
        
        status = quiet_manager.get_status()
        print(f"用户手动修改后:")
        print(f"  - 用户修改标志: {status['user_modified_filter']} (应该是 True)")
        print(f"  - 过滤器等级: {status['current_filter_level']}")
        print()
        
        if status['user_modified_filter']:
            print("✅ 用户修改检测正常工作")
        else:
            print("❌ 用户修改检测失败")
        
        print(f"4. 重置用户修改标志并测试外部修改...")
        quiet_manager.reset_user_modification()
        time.sleep(0.5)
        
        # 直接修改配置（模拟其他方式的修改）
        notification_filter.config.min_level = NotificationLevel.DEBUG
        notification_filter._notify_level_change(NotificationLevel.LOW, NotificationLevel.DEBUG, "external")
        time.sleep(0.5)
        
        status = quiet_manager.get_status()
        print(f"外部修改后:")
        print(f"  - 用户修改标志: {status['user_modified_filter']} (应该是 True)")
        print(f"  - 过滤器等级: {status['current_filter_level']}")
        print()
        
        print(f"5. 测试系统修改（不应该触发用户修改标志）...")
        quiet_manager.reset_user_modification()
        time.sleep(0.5)
        
        notification_filter.update_filter_level(NotificationLevel.NORMAL, source="system")
        time.sleep(0.5)
        
        status = quiet_manager.get_status()
        print(f"系统修改后:")
        print(f"  - 用户修改标志: {status['user_modified_filter']} (应该是 False)")
        print(f"  - 过滤器等级: {status['current_filter_level']}")
        print()
        
        # 显示变更历史
        print(f"6. 过滤器变更历史:")
        history = quiet_manager.filter_change_history
        for i, change in enumerate(history, 1):
            print(f"  {i}. {change['timestamp'].strftime('%H:%M:%S')} "
                  f"[{change['source']}] -> {change['level_name']}")
        print()
        
        # 停止监控
        quiet_manager.stop_monitoring()
        
        print("=" * 70)
        print("用户修改检测测试完成")
        print("=" * 70)
        
    except Exception as e:
        logger.error(f"测试失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_user_modification_detection()
