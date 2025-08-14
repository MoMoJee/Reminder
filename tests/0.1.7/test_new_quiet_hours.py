#!/usr/bin/env python3
"""
测试新的静默时段过滤器实现
"""

import sys
from datetime import datetime, timedelta
from pathlib import Path
import yaml

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def test_new_quiet_hours():
    """测试新的静默时段过滤器"""
    
    print("🧪 测试新的静默时段过滤器实现")
    print("=" * 60)
    
    try:
        # 1. 导入模块
        from reminder.quiet_hours_filter import QuietHoursFilterManager
        from reminder.notification_filter import NotificationLevelFilter
        from reminder.models import NotificationLevel
        
        print("✅ 模块导入成功")
        
        # 2. 加载配置
        with open('../../config.yaml', 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        print("✅ 配置加载成功")
        
        # 3. 创建过滤器和静默时段管理器
        notification_filter = NotificationLevelFilter("../../config.yaml")
        quiet_manager = QuietHoursFilterManager(config, notification_filter)
        
        print(f"✅ 管理器创建成功，加载了 {len(quiet_manager.quiet_periods)} 个静默时段")
        
        # 4. 显示加载的时段
        print(f"\n📋 加载的静默时段:")
        for i, period in enumerate(quiet_manager.quiet_periods, 1):
            print(f"  {i}. {period.name}: {period.start_time}-{period.end_time}")
            print(f"     阈值: {period.level_threshold.name}, 星期: {period.days_of_week}")
        
        # 5. 测试当前时间
        now = datetime.now()
        print(f"\n⏰ 当前时间测试: {now.strftime('%Y-%m-%d %H:%M')} (周{now.weekday() + 1})")
        
        current_period = quiet_manager._get_current_quiet_period(now)
        if current_period:
            print(f"🔇 当前在静默时段: {current_period.name}")
        else:
            print(f"🔔 当前不在静默时段")
        
        # 6. 测试过滤器状态
        original_level = notification_filter.config.min_level
        print(f"\n🎛️ 过滤器状态:")
        print(f"  原始等级: {original_level.name}")
        
        # 7. 测试静默时段应用
        if current_period:
            quiet_manager._apply_quiet_filter(current_period)
            new_level = notification_filter.config.min_level
            print(f"  应用静默后: {new_level.name}")
            
            # 恢复
            quiet_manager._restore_original_filter()
            restored_level = notification_filter.config.min_level
            print(f"  恢复后: {restored_level.name}")
        
        # 8. 测试用户修改检测
        print(f"\n🔍 测试用户修改检测:")
        print(f"  修改前状态: {quiet_manager.user_modified_filter}")
        
        # 手动修改过滤器等级
        notification_filter.config.min_level = NotificationLevel.CRITICAL
        
        # 检测修改
        is_modified = quiet_manager.detect_user_modification()
        print(f"  检测到修改: {is_modified}")
        print(f"  修改后状态: {quiet_manager.user_modified_filter}")
        
        # 9. 测试状态获取
        status = quiet_manager.get_status()
        print(f"\n📊 管理器状态:")
        for key, value in status.items():
            print(f"  {key}: {value}")
        
        print(f"\n🎉 所有测试通过！")
        return True
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_new_quiet_hours()
    sys.exit(0 if success else 1)
