#!/usr/bin/env python3
"""
测试临时禁用状态的持久性
"""

import sys
import os
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.config_manager import get_config_manager
from reminder.notification_filter import NotificationLevelFilter
from reminder.quiet_hours_filter import QuietHoursFilterManager
from reminder.database import ReminderDatabase
from logger import logger

def test_temporary_disable_persistence():
    """测试临时禁用状态的持久性"""
    print("=" * 70)
    print("🧪 测试临时禁用状态的持久性")
    print("=" * 70)
    
    try:
        # 创建第一个实例
        print("1️⃣ 创建第一个静默时段管理器实例...")
        config_manager = get_config_manager()
        database = ReminderDatabase("../../data/test_reminders.sqlite")
        notification_filter = NotificationLevelFilter("../../config.yaml", database)
        
        quiet_manager1 = QuietHoursFilterManager(
            config_manager.get_raw_config(),
            notification_filter,
            config_manager
        )
        
        # 检查初始状态
        status1 = quiet_manager1.get_status()
        print(f"初始临时禁用状态: {status1['temporarily_disabled']}")
        if status1['disable_until']:
            print(f"禁用截止时间: {status1['disable_until']}")
        
        # 如果没有临时禁用，设置一个
        if not status1['temporarily_disabled']:
            print("\n2️⃣ 设置临时禁用（2分钟）...")
            quiet_manager1.temporarily_disable_quiet_hours(2)
            status1_after = quiet_manager1.get_status()
            print(f"设置后临时禁用状态: {status1_after['temporarily_disabled']}")
            print(f"禁用截止时间: {status1_after['disable_until']}")
        
        # 创建新实例来测试持久性
        print("\n3️⃣ 创建新实例测试持久性...")
        config_manager.reload_config()
        quiet_manager2 = QuietHoursFilterManager(
            config_manager.get_raw_config(),
            notification_filter,
            config_manager
        )
        
        status2 = quiet_manager2.get_status()
        print(f"新实例临时禁用状态: {status2['temporarily_disabled']}")
        if status2['disable_until']:
            print(f"新实例禁用截止时间: {status2['disable_until']}")
        
        # 验证一致性
        if status1.get('temporarily_disabled') == status2.get('temporarily_disabled'):
            print("✅ 临时禁用状态持久性测试通过")
        else:
            print("❌ 临时禁用状态持久性测试失败")
        
        # 测试自动过期
        print("\n4️⃣ 测试自动过期检查...")
        if status2['disable_until']:
            # 直接访问完整的 disable_until 时间戳
            disable_time = quiet_manager2.disable_until
            if disable_time:
                now = datetime.now()
                time_diff = (disable_time - now).total_seconds()
                print(f"距离过期还有: {time_diff:.1f} 秒")
                
                if time_diff > 0 and time_diff < 120:  # 如果在2分钟内
                    print(f"⏳ 等待 {min(5, time_diff + 1):.1f} 秒来测试过期检查...")
                    time.sleep(min(5, time_diff + 1))
                    
                    # 创建新实例检查过期
                    config_manager.reload_config()
                    quiet_manager3 = QuietHoursFilterManager(
                        config_manager.get_raw_config(),
                        notification_filter,
                        config_manager
                    )
                    
                    status3 = quiet_manager3.get_status()
                    print(f"过期检查后临时禁用状态: {status3['temporarily_disabled']}")
                    
                    if not status3['temporarily_disabled']:
                        print("✅ 自动过期检查正常工作")
                    else:
                        print("⚠️ 自动过期检查未生效（可能时间未到）")
                else:
                    print(f"⏭️ 过期时间太远，跳过自动过期测试")
            else:
                print("❌ 无法获取完整的禁用截止时间")
        
        # 手动清理
        print("\n5️⃣ 手动清理临时禁用状态...")
        quiet_manager2.enable_quiet_hours()
        
        status_final = quiet_manager2.get_status()
        print(f"清理后临时禁用状态: {status_final['temporarily_disabled']}")
        
        print("\n" + "=" * 70)
        print("✅ 临时禁用持久性测试完成")
        print("=" * 70)
        
    except Exception as e:
        logger.error(f"测试失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_temporary_disable_persistence()
