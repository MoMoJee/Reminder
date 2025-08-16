#!/usr/bin/env python3
"""
静默时段系统最终验收测试
验证所有功能的完整性和正确性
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
from reminder.models import NotificationLevel
from logger import logger

def run_final_acceptance_test():
    """最终验收测试"""
    print("=" * 80)
    print("🎯 静默时段系统最终验收测试")
    print("=" * 80)
    
    test_results = []
    
    try:
        # 初始化组件
        config_manager = get_config_manager()
        database = ReminderDatabase("../../data/test_reminders.sqlite")
        notification_filter = NotificationLevelFilter("../../config.yaml", database)
        
        print(f"✅ 1. 组件初始化测试")
        quiet_manager = QuietHoursFilterManager(
            config_manager.get_raw_config(),
            notification_filter,
            config_manager
        )
        test_results.append(("组件初始化", True, "成功创建所有组件"))
        
        # 测试 2: 配置加载
        print(f"✅ 2. 配置加载测试")
        status = quiet_manager.get_status()
        periods_loaded = status['quiet_periods_count'] > 0
        test_results.append(("配置加载", periods_loaded, f"加载了 {status['quiet_periods_count']} 个静默时段"))
        
        # 测试 3: 监控启动和停止
        print(f"✅ 3. 监控启动/停止测试")
        quiet_manager.start_monitoring()
        running_after_start = quiet_manager.get_status()['enabled']
        quiet_manager.stop_monitoring()
        running_after_stop = quiet_manager.get_status()['enabled']
        monitoring_test = running_after_start and not running_after_stop
        test_results.append(("监控启动/停止", monitoring_test, "监控正确启动和停止"))
        
        # 测试 4: 时间判断准确性
        print(f"✅ 4. 时间判断准确性测试")
        test_cases = [
            ('08:00', False, '工作时间'),
            ('12:30', True, '午休时间'),
            ('14:30', False, '工作时间'),
            ('22:30', True, '夜间静默'),
            ('02:00', True, '深夜静默')
        ]
        
        time_judgment_correct = 0
        for test_time, expected_quiet, description in test_cases:
            result = quiet_manager.test_quiet_hours(test_time)
            if 'error' not in result:
                actual_quiet = result['in_quiet_hours']
                if actual_quiet == expected_quiet:
                    time_judgment_correct += 1
                    print(f"    ✅ {test_time} ({description}): {'静默' if actual_quiet else '活跃'}")
                else:
                    print(f"    ❌ {test_time} ({description}): 期望 {'静默' if expected_quiet else '活跃'}, 实际 {'静默' if actual_quiet else '活跃'}")
        
        time_test_passed = time_judgment_correct == len(test_cases)
        test_results.append(("时间判断", time_test_passed, f"{time_judgment_correct}/{len(test_cases)} 测试用例通过"))
        
        # 测试 5: 用户修改检测
        print(f"✅ 5. 用户修改检测测试")
        quiet_manager.start_monitoring()
        
        # 静默时段系统修改 - 不应触发用户修改标志
        notification_filter.update_filter_level(NotificationLevel.CRITICAL, source="quiet_hours")
        time.sleep(0.5)
        user_modified_after_system = quiet_manager.get_status()['user_modified_filter']
        
        # 用户手动修改 - 应该触发用户修改标志
        notification_filter.update_filter_level(NotificationLevel.LOW, source="manual")
        time.sleep(0.5)
        user_modified_after_manual = quiet_manager.get_status()['user_modified_filter']
        
        user_detection_test = not user_modified_after_system and user_modified_after_manual
        test_results.append(("用户修改检测", user_detection_test, "正确检测用户手动修改"))
        
        quiet_manager.stop_monitoring()
        
        # 测试 6: 持久化状态
        print(f"✅ 6. 持久化状态测试")
        # 创建新实例来测试持久化
        config_manager.reload_config()
        quiet_manager2 = QuietHoursFilterManager(
            config_manager.get_raw_config(),
            notification_filter,
            config_manager
        )
        
        # 检查用户修改标志是否被持久化
        persistent_state_loaded = quiet_manager2.get_status()['user_modified_filter']
        test_results.append(("持久化状态", persistent_state_loaded, "用户修改标志成功持久化"))
        
        # 重置用户修改标志并测试持久化
        quiet_manager2.reset_user_modification()
        config_manager.reload_config()
        quiet_manager3 = QuietHoursFilterManager(
            config_manager.get_raw_config(),
            notification_filter,
            config_manager
        )
        
        reset_persisted = not quiet_manager3.get_status()['user_modified_filter']
        test_results.append(("重置持久化", reset_persisted, "重置状态成功持久化"))
        
        # 测试 7: 临时禁用功能
        print(f"✅ 7. 临时禁用功能测试")
        quiet_manager3.temporarily_disable_quiet_hours(1)  # 禁用1分钟
        disabled_status = quiet_manager3.get_status()['temporarily_disabled']
        
        quiet_manager3.enable_quiet_hours()
        enabled_status = not quiet_manager3.get_status()['temporarily_disabled']
        
        temp_disable_test = disabled_status and enabled_status
        test_results.append(("临时禁用", temp_disable_test, "临时禁用和重新启用正常"))
        
        # 测试 8: 回调机制
        print(f"✅ 8. 回调机制测试")
        callback_triggered = [False]
        
        def test_callback(old_level, new_level, source):
            callback_triggered[0] = True
        
        notification_filter.add_level_change_callback(test_callback)
        notification_filter.update_filter_level(NotificationLevel.HIGH, source="test")
        time.sleep(0.1)
        
        callback_test = callback_triggered[0]
        test_results.append(("回调机制", callback_test, "过滤器变更回调正常工作"))
        
        # 汇总测试结果
        print("\n" + "=" * 80)
        print("📊 测试结果汇总")
        print("=" * 80)
        
        passed = 0
        total = len(test_results)
        
        for test_name, result, description in test_results:
            status = "✅ 通过" if result else "❌ 失败"
            print(f"{status} {test_name}: {description}")
            if result:
                passed += 1
        
        print(f"\n🎯 总体结果: {passed}/{total} 测试通过 ({passed/total*100:.1f}%)")
        
        if passed == total:
            print("🎉 所有测试通过！静默时段系统完全正常工作！")
        else:
            print("⚠️ 部分测试失败，需要进一步检查")
        
        # 额外信息
        print(f"\n📈 系统信息:")
        final_status = quiet_manager3.get_status()
        print(f"  - 静默时段数量: {final_status['quiet_periods_count']}")
        print(f"  - 过滤器等级: {final_status['current_filter_level']}")
        print(f"  - 用户修改标志: {final_status['user_modified_filter']}")
        print(f"  - 变更历史记录: {final_status['filter_changes']} 条")
        
        print("\n" + "=" * 80)
        print("✅ 最终验收测试完成")
        print("=" * 80)
        
    except Exception as e:
        logger.error(f"验收测试失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    run_final_acceptance_test()
