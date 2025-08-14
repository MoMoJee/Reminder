#!/usr/bin/env python3
"""
测试静默时段功能 - 模拟不同时间
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime, time as datetime_time
from reminder.quiet_hours import QuietHoursManager
from reminder.models import NotificationLevel
import yaml

def test_time_simulation():
    print("🔔 测试静默时段功能 - 时间模拟")
    
    # 加载配置
    with open('../../config.yaml', 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    # 创建静默时段管理器
    manager = QuietHoursManager(config)
    
    # 测试不同时间点
    test_times = [
        (datetime(2025, 8, 14, 8, 0), "周四早上8点"),   # 工作日，不在静默时段
        (datetime(2025, 8, 14, 12, 30), "周四中午12:30"), # 工作日午休时段
        (datetime(2025, 8, 14, 23, 0), "周四晚上11点"),  # 工作日夜间静默
        (datetime(2025, 8, 16, 14, 30), "周六下午2:30"), # 周末下午静默
        (datetime(2025, 8, 16, 20, 0), "周六晚上8点"),   # 周末，不在静默时段
    ]
    
    for test_time, desc in test_times:
        print(f"\n⏰ 测试时间: {desc} ({test_time.strftime('%Y-%m-%d %H:%M')})")
        
        # 测试不同级别的通知
        for level in [NotificationLevel.CRITICAL, NotificationLevel.HIGH, NotificationLevel.NORMAL]:
            is_quiet, period = manager.is_quiet_time(test_time, level)
            status = "🔇 静默" if is_quiet else "🔔 活跃"
            period_name = f" (在 {period.name} 时段)" if period else ""
            print(f"  {level.name}: {status}{period_name}")

if __name__ == "__main__":
    try:
        test_time_simulation()
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
