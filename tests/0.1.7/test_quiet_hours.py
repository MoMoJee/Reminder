#!/usr/bin/env python3
"""
测试静默时段功能
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))

from datetime import datetime, time as datetime_time
from reminder.quiet_hours import QuietHoursManager
from reminder.models import NotificationLevel
import yaml

def test_quiet_hours():
    print("🔔 测试静默时段功能")
    
    # 加载配置
    with open('config.yaml', 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    # 创建静默时段管理器
    manager = QuietHoursManager(config)
    
    print(f"📋 加载了 {len(manager.quiet_periods)} 个静默时段：")
    for period in manager.quiet_periods:
        print(f"  - {period.name}: {period.start_time} - {period.end_time} (阈值: {period.level_threshold})")
    
    # 测试当前时间
    now = datetime.now()
    
    # 调试系统静默状态
    system_quiet = manager._is_system_quiet()
    print(f"\n🖥️ 系统静默状态: {system_quiet}")
    
    is_quiet, period = manager.is_quiet_time(now, NotificationLevel.NORMAL)
    
    print(f"\n⏰ 当前时间: {now.strftime('%Y-%m-%d %H:%M:%S')} (周{now.weekday() + 1})")
    print(f"🔇 是否处于静默时段: {is_quiet}")
    
    # 调试：检查每个时段
    print(f"\n🔍 调试 - 检查各个静默时段:")
    for i, period in enumerate(manager.quiet_periods):
        in_period = period.is_in_quiet_hours(now)
        weekday_match = period.days_of_week is None or now.weekday() in period.days_of_week
        print(f"  {i+1}. {period.name}: 时段内={in_period}, 星期匹配={weekday_match}, 时间={period.start_time}-{period.end_time}, 星期={period.days_of_week}")
    
    if is_quiet and period:
        print(f"📍 当前静默时段: {period.name}")
        print(f"🎯 级别阈值: {period.level_threshold}")
        print(f"⚡ 行为策略: {period.behavior}")
        
        # 测试下一个活跃时间
        next_active = manager.get_next_active_time(now)
        if next_active:
            print(f"⏭️ 下一个活跃时间: {next_active.strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 测试不同级别的通知
    print(f"\n🔔 不同级别通知的静默状态:")
    for level in NotificationLevel:
        is_quiet_level, _ = manager.is_quiet_time(now, level)
        status = "🔇 静默" if is_quiet_level else "🔔 活跃"
        print(f"  {level.name}: {status}")
    
    return True

if __name__ == "__main__":
    try:
        test_quiet_hours()
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
