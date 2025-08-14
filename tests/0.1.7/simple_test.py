#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime
from reminder.quiet_hours import QuietHoursManager
from reminder.models import NotificationLevel
import yaml

with open('../../config.yaml', 'r', encoding='utf-8') as f:
    config = yaml.safe_load(f)

manager = QuietHoursManager(config)

# 测试午休时段
lunch_time = datetime(2025, 8, 14, 12, 30)  # 周四中午12:30
is_quiet, period = manager.is_quiet_time(lunch_time, NotificationLevel.NORMAL)
print(f"午休时段测试: 静默={is_quiet}, 时段={period.name if period else None}")

# 测试CRITICAL级别
is_quiet_critical, period_critical = manager.is_quiet_time(lunch_time, NotificationLevel.CRITICAL)
print(f"CRITICAL级别: 静默={is_quiet_critical}, 时段={period_critical.name if period_critical else None}")
