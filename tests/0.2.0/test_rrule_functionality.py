#!/usr/bin/env python3
"""
测试RRule相关功能是否正常工作
"""
import sys
import os
from datetime import datetime, timedelta
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from reminder.rrule_parser import RRuleParser, RRuleBuilder, daily, weekly, monthly, yearly
from reminder.rrule_engine import RRuleEngine
from reminder.models import TimeZoneHandling, RRuleComplexity, Reminder, NotificationLevel
from reminder.timezone_utils import TimeZoneUtils

def test_rrule_parser():
    """测试RRule解析器"""
    print("🔍 测试RRule解析器...")
    
    parser = RRuleParser()
    
    # 测试用例
    test_cases = [
        "FREQ=DAILY",
        "FREQ=WEEKLY;BYDAY=MO,WE,FR",
        "FREQ=MONTHLY;BYMONTHDAY=15",
        "FREQ=MONTHLY;BYDAY=1FR",
        "FREQ=YEARLY;BYMONTH=12;BYMONTHDAY=25",
        "FREQ=DAILY;INTERVAL=2;COUNT=10",
        "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=9;BYMINUTE=0"
    ]
    
    dtstart = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)
    
    for i, rrule_str in enumerate(test_cases, 1):
        print(f"\n  测试 {i}: {rrule_str}")
        try:
            # 验证RRULE字符串
            is_valid, errors = parser.validate_rrule_string(rrule_str)
            print(f"    验证结果: {'✅ 有效' if is_valid else '❌ 无效'}")
            if errors:
                print(f"    错误: {errors}")
            
            if is_valid:
                # 解析RRULE
                rrule_info = parser.parse_rrule(rrule_str, dtstart)
                print(f"    复杂度: {rrule_info.complexity}")
                print(f"    预估次数: {rrule_info.estimated_occurrences}")
                print(f"    缓存的触发时间数量: {len(rrule_info.next_occurrences_cache)}")
                
                # 获取下几次触发时间
                if rrule_info.next_occurrences_cache:
                    print(f"    前3次触发: {rrule_info.next_occurrences_cache[:3]}")
                
        except Exception as e:
            print(f"    ❌ 异常: {e}")
            import traceback
            traceback.print_exc()

def test_rrule_builder():
    """测试RRule构建器"""
    print("\n🔧 测试RRule构建器...")
    
    try:
        # 测试便捷构建函数
        print("  1. 每日重复:")
        daily_rule = daily().build()
        print(f"    {daily_rule}")
        
        print("  2. 工作日重复:")
        workday_rule = daily().on_weekdays(['MO', 'TU', 'WE', 'TH', 'FR']).build()
        print(f"    {workday_rule}")
        
        print("  3. 每周重复:")
        weekly_rule = weekly(1, ['MO', 'WE']).build()
        print(f"    {weekly_rule}")
        
        print("  4. 每月15日:")
        monthly_rule = monthly().on_month_day([15]).build()
        print(f"    {monthly_rule}")
        
        print("  5. 限制10次:")
        limited_rule = daily().count(10).build()
        print(f"    {limited_rule}")
        
        print("  6. 链式构建:")
        complex_rule = (RRuleBuilder()
                       .weekly(2)
                       .on_weekdays(['TU', 'TH'])
                       .count(5)
                       .build())
        print(f"    {complex_rule}")
        
    except Exception as e:
        print(f"    ❌ 构建器异常: {e}")
        import traceback
        traceback.print_exc()

def test_rrule_engine():
    """测试RRule引擎"""
    print("\n⚙️ 测试RRule引擎...")
    
    try:
        engine = RRuleEngine()
        
        # 测试RRULE解释
        test_rules = [
            "FREQ=DAILY",
            "FREQ=WEEKLY;BYDAY=MO,WE,FR",
            "FREQ=MONTHLY;BYMONTHDAY=15",
            "FREQ=MONTHLY;BYDAY=1FR",
        ]
        
        for rule in test_rules:
            explanation = engine.explain_rrule(rule)
            print(f"  {rule} -> {explanation}")
        
        # 测试示例生成
        print("\n  生成的RRULE示例:")
        examples = engine.generate_rrule_examples()
        for desc, rule in list(examples.items())[:5]:  # 只显示前5个
            print(f"    {desc}: {rule}")
            
    except Exception as e:
        print(f"    ❌ 引擎异常: {e}")
        import traceback
        traceback.print_exc()

def test_rrule_with_reminder():
    """测试RRule与Reminder集成"""
    print("\n🔔 测试RRule与Reminder集成...")
    
    try:
        # 创建带RRULE的提醒
        reminder = Reminder(
            title="每日站立会议",
            content="团队每日站立会议",
            priority=NotificationLevel.HIGH,
            trigger_at=datetime.now().replace(hour=9, minute=30, second=0, microsecond=0),
            rrule="FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=9;BYMINUTE=30",
            tags=["工作", "会议"]
        )
        
        print(f"  提醒标题: {reminder.title}")
        print(f"  RRULE: {reminder.rrule}")
        print(f"  触发时间: {reminder.trigger_at}")
        
        # 测试解析
        parser = RRuleParser()
        if reminder.rrule and reminder.trigger_at:
            rrule_info = parser.parse_rrule(reminder.rrule, reminder.trigger_at)
            print(f"  解析成功，复杂度: {rrule_info.complexity}")
            print(f"  下几次触发: {rrule_info.next_occurrences_cache[:3]}")
        
    except Exception as e:
        print(f"    ❌ 集成测试异常: {e}")
        import traceback
        traceback.print_exc()

def test_edge_cases():
    """测试边界情况"""
    print("\n🧪 测试边界情况...")
    
    parser = RRuleParser()
    
    # 无效的RRULE
    invalid_rules = [
        "INVALID_RULE",
        "FREQ=INVALID",
        "FREQ=DAILY;INVALID=VALUE",
        "FREQ=MONTHLY;BYMONTHDAY=32",  # 无效日期
        "",  # 空字符串
    ]
    
    for rule in invalid_rules:
        print(f"  测试无效规则: '{rule}'")
        try:
            is_valid, errors = parser.validate_rrule_string(rule)
            print(f"    结果: {'有效' if is_valid else '无效'}")
            if errors:
                print(f"    错误: {errors[:2]}")  # 只显示前2个错误
        except Exception as e:
            print(f"    异常: {e}")

def main():
    """主测试函数"""
    print("🔄 RRule功能兼容性测试")
    print("=" * 60)
    
    try:
        test_rrule_parser()
        test_rrule_builder()
        test_rrule_engine()
        test_rrule_with_reminder()
        test_edge_cases()
        
        print("\n" + "=" * 60)
        print("✅ RRule功能测试完成")
        
    except Exception as e:
        print(f"\n❌ 测试过程中发生严重错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
