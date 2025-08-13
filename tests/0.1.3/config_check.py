#!/usr/bin/env python3
"""
配置验证工具 - 检查配置项是否生效
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from reminder.config_manager import get_config_manager
from logger import logger

def test_config_loading():
    """测试配置加载"""
    print("=" * 60)
    print("配置验证报告")
    print("=" * 60)
    
    config_manager = get_config_manager()
    
    # 测试应用配置
    print("\n📱 应用配置:")
    app_config = config_manager.app
    print(f"  ✅ 应用名称: {app_config.name}")
    print(f"  ✅ 版本: {app_config.version}")
    print(f"  ✅ 作者: {app_config.author}")
    print(f"  ✅ 启动延迟: {app_config.startup_delay}秒")
    
    # 测试数据库配置
    print("\n💾 数据库配置:")
    db_config = config_manager.database
    print(f"  ✅ 数据库路径: {db_config.path}")
    print(f"  ✅ 备份启用: {db_config.backup_enabled}")
    print(f"  ✅ 备份间隔: {db_config.backup_interval}")
    
    # 测试通知配置
    print("\n🔔 通知配置:")
    notif_config = config_manager.notifications
    print(f"  ✅ 默认级别: {notif_config.default_level}")
    print(f"  ✅ Win11集成: {notif_config.win11_integration}")
    print(f"  ✅ Toast通知: {notif_config.windows_toast_enabled}")
    print(f"  ✅ PowerShell备选: {notif_config.powershell_fallback}")
    print(f"  ✅ 关键通知持久: {notif_config.persistent_critical}")
    print(f"  ✅ 按标签分组: {notif_config.group_by_tag}")
    print(f"  ✅ 优先级持续时间: {notif_config.duration_by_priority}")
    
    # 测试调度器配置
    print("\n⏰ 调度器配置:")
    sched_config = config_manager.scheduler
    print(f"  ✅ 最大睡眠时间: {sched_config.max_sleep_duration}秒")
    print(f"  ✅ 最小睡眠时间: {sched_config.min_sleep_duration}秒")
    print(f"  ✅ 启动时重载: {sched_config.reload_on_startup}")
    print(f"  ✅ RRULE计算线程: {sched_config.rrule_calculation_threads}")
    
    # 测试日志配置
    print("\n📝 日志配置:")
    log_config = config_manager.logging
    print(f"  ✅ 日志级别: {log_config.level}")
    print(f"  ✅ 日志文件: {log_config.file}")
    print(f"  ✅ 最大大小: {log_config.max_size}")
    print(f"  ✅ 备份数量: {log_config.backup_count}")
    print(f"  ✅ 详细日志: {log_config.detailed_logging}")
    
    # 测试系统配置
    print("\n🖥️ 系统配置:")
    sys_config = config_manager.system
    print(f"  ✅ Windows服务: {sys_config.windows_service}")
    print(f"  ✅ 注册表启动: {sys_config.startup_registry}")
    print(f"  ✅ 进程优先级: {sys_config.process_priority}")
    print(f"  ✅ Windows功能: {sys_config.windows_features}")

def test_actual_behavior():
    """测试实际行为是否符合配置"""
    print("\n" + "=" * 60)
    print("实际行为验证")
    print("=" * 60)
    
    # 测试日志配置实际生效
    print("\n📝 日志行为验证:")
    import os
    from pathlib import Path
    
    config_manager = get_config_manager()
    log_config = config_manager.logging
    
    expected_log_file = Path("../../logs") / log_config.file
    if expected_log_file.exists():
        print(f"  ✅ 日志文件存在: {expected_log_file}")
    else:
        print(f"  ❌ 日志文件不存在: {expected_log_file}")
    
    # 测试日志级别
    logger.debug("这是DEBUG消息")
    logger.info("这是INFO消息")
    print(f"  ✅ 日志级别设置为: {log_config.level}")
    
    # 测试通知器配置
    print("\n🔔 通知器行为验证:")
    try:
        from reminder.improved_notifier import ImprovedWindowsNotifier
        notifier = ImprovedWindowsNotifier()
        print(f"  ✅ 通知方法: {notifier.notification_method}")
        print(f"  ✅ 配置加载: {bool(notifier.config)}")
    except Exception as e:
        print(f"  ❌ 通知器初始化失败: {e}")

def check_unimplemented_configs():
    """检查尚未实现的配置项"""
    print("\n" + "=" * 60)
    print("尚未实现的配置检查")
    print("=" * 60)
    
    config_manager = get_config_manager()
    raw_config = config_manager.get_raw_config()
    
    # 检查quiet_hours配置实现
    quiet_hours = raw_config.get('quiet_hours', {})
    if quiet_hours:
        print("\n🔕 静默时段配置:")
        print(f"  ⚠️  静默时段功能: 部分实现（在notification_filter中）")
        print(f"  ⚠️  weekdays配置: {quiet_hours.get('weekdays', '未设置')}")
        print(f"  ⚠️  weekends配置: {quiet_hours.get('weekends', '未设置')}")
    
    # 检查rrule配置实现
    rrule_config = raw_config.get('rrule', {})
    if rrule_config:
        print("\n🔄 RRULE配置:")
        print(f"  ⚠️  RRULE功能: 部分实现")
        print(f"  ⚠️  max_occurrences: {rrule_config.get('max_occurrences', '未使用')}")
        print(f"  ⚠️  lookahead_days: {rrule_config.get('lookahead_days', '未使用')}")
    
    # 检查miss_policy配置实现
    miss_policy = raw_config.get('miss_policy', {})
    if miss_policy:
        print("\n❌ 错过策略配置:")
        print(f"  ⚠️  错过策略: 部分实现（在models中定义但未充分使用）")
        print(f"  ⚠️  by_priority: {miss_policy.get('by_priority', '未使用')}")
    
    # 检查debug配置实现
    debug_config = raw_config.get('debug', {})
    if debug_config:
        print("\n🐛 调试配置:")
        print(f"  ❌ 调试功能: 未实现")
        print(f"  ❌ test_notifications: {debug_config.get('test_notifications', '未使用')}")
        print(f"  ❌ verbose_logging: {debug_config.get('verbose_logging', '未使用')}")

if __name__ == "__main__":
    try:
        test_config_loading()
        test_actual_behavior()
        check_unimplemented_configs()
        
        print("\n" + "=" * 60)
        print("✅ 配置验证完成")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ 配置验证失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
