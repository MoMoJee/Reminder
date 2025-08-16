#!/usr/bin/env python3
"""
测试静默时段管理器的持久化状态功能
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.config_manager import get_config_manager
from reminder.notification_filter import NotificationLevelFilter
from reminder.quiet_hours_filter import QuietHoursFilterManager
from reminder.database import ReminderDatabase
from reminder.models import NotificationLevel
from logger import logger

def test_persistent_state():
    """测试持久化状态功能"""
    print("=" * 60)
    print("测试静默时段管理器的持久化状态功能")
    print("=" * 60)
    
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
        
        # 检查初始状态
        status = quiet_manager.get_status()
        print(f"初始状态:")
        print(f"  - 用户手动修改: {status['user_modified_filter']}")
        print(f"  - 当前过滤器等级: {status['current_filter_level']}")
        print()
        
        print(f"2. 模拟用户手动修改过滤器...")
        # 手动修改过滤器等级
        notification_filter.config.min_level = NotificationLevel.HIGH
        quiet_manager.mark_user_filter_modification()
        
        status = quiet_manager.get_status()
        print(f"修改后状态:")
        print(f"  - 用户手动修改: {status['user_modified_filter']}")
        print(f"  - 当前过滤器等级: {status['current_filter_level']}")
        print()
        
        print(f"3. 创建新的静默时段管理器实例（模拟重启）...")
        # 重新加载配置管理器
        config_manager.reload_config()
        quiet_manager2 = QuietHoursFilterManager(
            config_manager.get_raw_config(),
            notification_filter,
            config_manager
        )
        
        status2 = quiet_manager2.get_status()
        print(f"新实例状态:")
        print(f"  - 用户手动修改: {status2['user_modified_filter']}")
        print(f"  - 当前过滤器等级: {status2['current_filter_level']}")
        print()
        
        if status2['user_modified_filter']:
            print("✅ 持久化状态成功恢复 - 用户手动修改标志被保留")
        else:
            print("❌ 持久化状态恢复失败 - 用户手动修改标志丢失")
        
        print(f"4. 重置用户手动修改标志...")
        quiet_manager2.reset_user_modification()
        
        status3 = quiet_manager2.get_status()
        print(f"重置后状态:")
        print(f"  - 用户手动修改: {status3['user_modified_filter']}")
        print()
        
        print(f"5. 再次创建新实例验证重置是否持久化...")
        config_manager.reload_config()
        quiet_manager3 = QuietHoursFilterManager(
            config_manager.get_raw_config(),
            notification_filter,
            config_manager
        )
        
        status4 = quiet_manager3.get_status()
        print(f"最终状态:")
        print(f"  - 用户手动修改: {status4['user_modified_filter']}")
        print()
        
        if not status4['user_modified_filter']:
            print("✅ 持久化重置成功 - 用户手动修改标志已清除")
        else:
            print("❌ 持久化重置失败 - 用户手动修改标志仍然存在")
        
        print("\n" + "=" * 60)
        print("持久化状态测试完成")
        print("=" * 60)
        
    except Exception as e:
        logger.error(f"测试失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_persistent_state()
