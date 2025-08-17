#!/usr/bin/env python3
"""
RRule 交互式示例和测试工具
用于学习和测试各种RRule表达式
"""

import sys
from datetime import datetime, timedelta
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from reminder.rrule_parser import RRuleParser, RRuleBuilder, COMMON_RRULES
from reminder.models import TimeZoneHandling

def show_examples():
    """显示示例RRule"""
    print("📚 常用RRule示例")
    print("=" * 50)
    
    examples = {
        "基础重复": [
            ("每天", "FREQ=DAILY"),
            ("每周", "FREQ=WEEKLY"),
            ("每月", "FREQ=MONTHLY"),
            ("每年", "FREQ=YEARLY"),
        ],
        "工作时间": [
            ("工作日每天", "FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR"),
            ("每周一上午9点", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=9"),
            ("每周三五", "FREQ=WEEKLY;BYDAY=WE,FR"),
            ("每个周末", "FREQ=WEEKLY;BYDAY=SA,SU"),
        ],
        "月度模式": [
            ("每月1号", "FREQ=MONTHLY;BYMONTHDAY=1"),
            ("每月15号", "FREQ=MONTHLY;BYMONTHDAY=15"),
            ("每月最后一天", "FREQ=MONTHLY;BYMONTHDAY=-1"),
            ("每月第一个周一", "FREQ=MONTHLY;BYDAY=1MO"),
        ],
        "时间指定": [
            ("每天早上9点", "FREQ=DAILY;BYHOUR=9"),
            ("每天9:30", "FREQ=DAILY;BYHOUR=9;BYMINUTE=30"),
            ("每天三次", "FREQ=DAILY;BYHOUR=9,14,18"),
            ("工作日早会", "FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=9;BYMINUTE=30"),
        ],
        "限制条件": [
            ("每天，共10次", "FREQ=DAILY;COUNT=10"),
            ("每隔一天", "FREQ=DAILY;INTERVAL=2"),
            ("每两周", "FREQ=WEEKLY;INTERVAL=2"),
            ("到年底", "FREQ=DAILY;UNTIL=20251231T235959"),
        ]
    }
    
    for category, rules in examples.items():
        print(f"\n🔸 {category}")
        for desc, rule in rules:
            print(f"  {desc:12} → {rule}")

def test_rrule_interactive():
    """交互式测试RRule"""
    print("\n🧪 RRule交互式测试")
    print("=" * 50)
    print("输入RRule表达式来查看效果，输入 'q' 退出")
    print("输入 'examples' 查看示例")
    print()
    
    parser = RRuleParser()
    
    while True:
        try:
            rrule_input = input("RRule> ").strip()
            
            if rrule_input.lower() in ['q', 'quit', 'exit']:
                break
            elif rrule_input.lower() == 'examples':
                show_examples()
                continue
            elif not rrule_input:
                continue
            
            # 验证规则
            is_valid, errors = parser.validate_rrule_string(rrule_input)
            
            if not is_valid:
                print(f"❌ 无效的RRule: {errors}")
                continue
            
            print(f"✅ RRule有效: {rrule_input}")
            
            # 解析并显示详细信息
            start_time = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)
            rrule_info = parser.parse_rrule(rrule_input, start_time, TimeZoneHandling.UTC)
            
            print(f"📊 复杂度: {rrule_info.complexity.name}")
            print(f"🔢 预估次数: {rrule_info.estimated_occurrences or '无限'}")
            
            if rrule_info.next_occurrences_cache:
                print(f"📅 接下来的5次触发时间:")
                for i, dt in enumerate(rrule_info.next_occurrences_cache[:5], 1):
                    # 转换为本地时间显示
                    local_dt = dt.replace(tzinfo=None) + timedelta(hours=8)  # 假设+8时区
                    print(f"  {i}. {local_dt.strftime('%Y-%m-%d %H:%M:%S')}")
            else:
                print("📅 无法计算触发时间")
            
            print()
            
        except KeyboardInterrupt:
            print("\n👋 再见!")
            break
        except Exception as e:
            print(f"❌ 错误: {e}")

def demo_builder():
    """演示RRuleBuilder的使用"""
    print("\n🔧 RRuleBuilder 示例")
    print("=" * 50)
    
    builder_examples = [
        ("每日重复", lambda: RRuleBuilder().daily().build()),
        ("每隔2天", lambda: RRuleBuilder().daily(2).build()),
        ("工作日", lambda: RRuleBuilder().daily().on_weekdays(['MO','TU','WE','TH','FR']).build()),
        ("每周一三五", lambda: RRuleBuilder().weekly().on_weekdays(['MO','WE','FR']).build()),
        ("每月15日", lambda: RRuleBuilder().monthly().on_month_day([15]).build()),
        ("10次重复", lambda: RRuleBuilder().daily().count(10).build()),
        ("复杂组合", lambda: RRuleBuilder().weekly(2).on_weekdays(['TU','TH']).count(5).build()),
    ]
    
    for desc, builder_func in builder_examples:
        try:
            rrule = builder_func()
            print(f"{desc:10} → {rrule}")
        except Exception as e:
            print(f"{desc:10} → 错误: {e}")

def demo_common_templates():
    """演示常用模板"""
    print("\n📋 常用模板")
    print("=" * 50)
    
    print("预定义模板:")
    for name, rrule in COMMON_RRULES.items():
        print(f"  {name:15} → {rrule}")

def main():
    """主函数"""
    print("🎯 RRule 学习和测试工具")
    print("=" * 60)
    
    while True:
        print("\n选择功能:")
        print("1. 查看示例")
        print("2. 交互式测试")
        print("3. Builder示例")
        print("4. 常用模板")
        print("5. 退出")
        
        choice = input("\n请选择 (1-5): ").strip()
        
        if choice == '1':
            show_examples()
        elif choice == '2':
            test_rrule_interactive()
        elif choice == '3':
            demo_builder()
        elif choice == '4':
            demo_common_templates()
        elif choice == '5':
            print("👋 再见!")
            break
        else:
            print("❌ 无效选择，请输入1-5")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n👋 再见!")
    except Exception as e:
        print(f"❌ 程序错误: {e}")
        sys.exit(1)
