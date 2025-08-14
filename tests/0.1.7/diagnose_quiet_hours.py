#!/usr/bin/env python3
"""
静默时段诊断工具 - 检查静默时段配置和实现的问题
"""

import sys
import os
import yaml
from datetime import datetime, time as datetime_time
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def analyze_quiet_hours():
    """分析静默时段的配置和实现"""
    
    print("🔍 静默时段诊断分析")
    print("=" * 60)
    
    # 1. 检查配置文件
    config_path = project_root / "config.yaml"
    print(f"\n📄 配置文件检查: {config_path}")
    
    if not config_path.exists():
        print("❌ 配置文件不存在!")
        return
    
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    quiet_config = config.get('quiet_hours', {})
    print(f"✅ 静默时段配置存在: {quiet_config.get('enabled', False)}")
    
    # 显示配置内容
    if quiet_config:
        print(f"🔧 配置内容:")
        for key, value in quiet_config.items():
            print(f"  {key}: {value}")
    
    # 2. 检查实现类
    print(f"\n🏗️ 实现类检查:")
    
    try:
        from reminder.quiet_hours import QuietHoursManager
        print("✅ QuietHoursManager 导入成功")
        
        # 创建管理器
        manager = QuietHoursManager(config)
        print(f"✅ 管理器创建成功，加载了 {len(manager.quiet_periods)} 个静默时段")
        
        # 显示加载的时段
        for i, period in enumerate(manager.quiet_periods, 1):
            print(f"  {i}. {period.name}: {period.start_time}-{period.end_time} (阈值: {period.level_threshold.name}, 星期: {period.days_of_week})")
            
    except ImportError as e:
        print(f"❌ 导入失败: {e}")
        return
    except Exception as e:
        print(f"❌ 创建管理器失败: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # 3. 检查过滤器实现
    print(f"\n🔄 过滤器实现检查:")
    
    try:
        from reminder.quiet_hours_filter import QuietHoursFilterManager
        from reminder.notification_filter import NotificationLevelFilter
        
        print("✅ QuietHoursFilterManager 导入成功")
        print("✅ NotificationLevelFilter 导入成功")
        
        # 创建过滤器
        filter_manager = NotificationLevelFilter("../../config.yaml")
        quiet_filter = QuietHoursFilterManager(config, filter_manager)
        
        print(f"✅ 过滤器管理器创建成功，加载了 {len(quiet_filter.quiet_periods)} 个静默时段")
        
    except Exception as e:
        print(f"❌ 过滤器创建失败: {e}")
        import traceback
        traceback.print_exc()
    
    # 4. 测试当前时间的静默状态
    print(f"\n⏰ 当前时间测试:")
    
    now = datetime.now()
    print(f"当前时间: {now.strftime('%Y-%m-%d %H:%M:%S')} (周{now.weekday() + 1})")
    
    try:
        from reminder.models import NotificationLevel
        
        # 测试所有级别
        for level in NotificationLevel:
            is_quiet, period = manager.is_quiet_time(now, level)
            status = "🔇 静默" if is_quiet else "🔔 活跃"
            period_info = f" (在 {period.name} 时段)" if period else ""
            print(f"  {level.name}: {status}{period_info}")
            
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
    
    # 5. 检查配置格式问题
    print(f"\n🔧 配置格式检查:")
    
    weekdays = quiet_config.get('weekdays', {})
    weekends = quiet_config.get('weekends', {})
    
    if weekdays:
        print(f"工作日配置: {list(weekdays.keys())}")
        for name, period_config in weekdays.items():
            try:
                start_time = datetime.strptime(period_config.get('start', '00:00'), '%H:%M').time()
                end_time = datetime.strptime(period_config.get('end', '00:00'), '%H:%M').time()
                print(f"  ✅ {name}: {start_time}-{end_time}")
            except Exception as e:
                print(f"  ❌ {name}: 时间格式错误 - {e}")
    
    if weekends:
        print(f"周末配置: {list(weekends.keys())}")
        for name, period_config in weekends.items():
            try:
                start_time = datetime.strptime(period_config.get('start', '00:00'), '%H:%M').time()
                end_time = datetime.strptime(period_config.get('end', '00:00'), '%H:%M').time()
                print(f"  ✅ {name}: {start_time}-{end_time}")
            except Exception as e:
                print(f"  ❌ {name}: 时间格式错误 - {e}")
    
    # 6. 问题总结
    print(f"\n📊 诊断总结:")
    
    issues = []
    
    # 检查是否有明显的配置问题
    if not quiet_config.get('enabled', True):
        issues.append("静默时段功能被禁用")
    
    if not weekdays and not weekends:
        issues.append("没有配置任何静默时段")
    
    if len(manager.quiet_periods) == 0:
        issues.append("没有成功加载任何静默时段")
    
    # 检查当前配置的静默时段是否覆盖了现在的时间
    current_period = None
    for period in manager.quiet_periods:
        if period.is_in_quiet_hours(now):
            current_period = period
            break
    
    if current_period:
        print(f"✅ 当前时间在静默时段 '{current_period.name}' 内")
    else:
        print(f"ℹ️ 当前时间不在任何静默时段内")
    
    if issues:
        print(f"⚠️ 发现的问题:")
        for i, issue in enumerate(issues, 1):
            print(f"  {i}. {issue}")
    else:
        print(f"✅ 未发现明显的配置问题")
    
    return len(issues) == 0

if __name__ == "__main__":
    try:
        success = analyze_quiet_hours()
        if success:
            print(f"\n🎉 静默时段诊断完成，功能正常!")
        else:
            print(f"\n⚠️ 静默时段存在问题，需要修复!")
    except Exception as e:
        print(f"\n❌ 诊断过程出错: {e}")
        import traceback
        traceback.print_exc()
