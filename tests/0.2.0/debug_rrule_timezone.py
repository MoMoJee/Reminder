#!/usr/bin/env python3
"""
专门调试RRule时区问题
"""
import sys
from pathlib import Path
from datetime import datetime, timezone
from dateutil import tz

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from reminder.rrule_parser import RRuleParser
from reminder.models import TimeZoneHandling

def debug_timezone_issue():
    """调试时区问题"""
    print("🔍 调试RRule时区问题")
    print("=" * 50)
    
    parser = RRuleParser()
    
    # 测试不同的时区配置
    test_cases = [
        {
            "name": "无时区datetime + LOCAL处理",
            "dtstart": datetime(2025, 8, 17, 9, 0, 0),  # 无时区
            "timezone_handling": TimeZoneHandling.LOCAL
        },
        {
            "name": "无时区datetime + UTC处理", 
            "dtstart": datetime(2025, 8, 17, 9, 0, 0),  # 无时区
            "timezone_handling": TimeZoneHandling.UTC
        },
        {
            "name": "UTC时区datetime + UTC处理",
            "dtstart": datetime(2025, 8, 17, 9, 0, 0, tzinfo=timezone.utc),
            "timezone_handling": TimeZoneHandling.UTC
        },
        {
            "name": "本地时区datetime + LOCAL处理",
            "dtstart": datetime(2025, 8, 17, 9, 0, 0, tzinfo=tz.tzlocal()),
            "timezone_handling": TimeZoneHandling.LOCAL
        }
    ]
    
    rrule_string = "FREQ=DAILY;INTERVAL=1"
    
    for case in test_cases:
        print(f"\n📋 测试: {case['name']}")
        print(f"  dtstart: {case['dtstart']}")
        print(f"  dtstart.tzinfo: {case['dtstart'].tzinfo}")
        print(f"  timezone_handling: {case['timezone_handling']}")
        
        try:
            # 先只解析，不计算触发时间
            rule_dict = parser._parse_rrule_string(rrule_string)
            print(f"  解析结果: ✅ {rule_dict}")
            
            # 创建rrule对象
            rrule_obj = parser._create_rrule_object(rule_dict, case['dtstart'], case['timezone_handling'])
            print(f"  rrule对象创建: ✅")
            
            # 单独测试计算触发时间
            try:
                occurrences = parser._calculate_next_occurrences(rrule_obj, case['dtstart'], count=3)
                print(f"  计算触发时间: ✅ 获得 {len(occurrences)} 个时间")
                for i, occ in enumerate(occurrences[:3]):
                    print(f"    {i+1}: {occ}")
            except Exception as e:
                print(f"  计算触发时间: ❌ {e}")
                
                # 详细调试信息
                current_time = datetime.utcnow()
                print(f"    current_time: {current_time}")
                print(f"    current_time.tzinfo: {current_time.tzinfo}")
                
                # 检查rrule_obj中第一个occurrence的时区
                try:
                    first_occurrence = next(iter(rrule_obj))
                    print(f"    first_occurrence: {first_occurrence}")
                    print(f"    first_occurrence.tzinfo: {first_occurrence.tzinfo}")
                except Exception as e2:
                    print(f"    无法获取第一个occurrence: {e2}")
            
        except Exception as e:
            print(f"  失败: ❌ {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    debug_timezone_issue()
