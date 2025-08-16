#!/usr/bin/env python3
"""
调试确认提示和图标问题
"""
import sys
from datetime import datetime, timedelta
from reminder.models import Reminder, NotificationLevel
from reminder.improved_notifier import ImprovedWindowsNotifier
from reminder.timezone_utils import TimeZoneUtils

def debug_notification_issues():
    """调试通知配置问题"""
    print("🔍 调试通知配置问题")
    print("=" * 50)
    
    # 创建通知器
    from reminder.config_manager import get_config_manager
    config_manager = get_config_manager()
    
    print("\n📋 配置信息:")
    print("格式配置:", config_manager.notifications.format)
    
    notif_config = {
        'win11_integration': config_manager.notifications.win11_integration,
        'windows_toast_enabled': config_manager.notifications.windows_toast_enabled,
        'powershell_fallback': config_manager.notifications.powershell_fallback,
        'persistent_critical': config_manager.notifications.persistent_critical,
        'duration_by_priority': config_manager.notifications.duration_by_priority,
        'win11_features': config_manager.notifications.win11_features,
        'format': config_manager.notifications.format
    }
    
    print("\n🔧 通知器配置:")
    print("格式配置:", notif_config.get('format', {}))
    
    notifier = ImprovedWindowsNotifier(notif_config)
    now_utc = TimeZoneUtils.now_utc()
    
    # 测试不同优先级的提醒
    priorities = [
        (NotificationLevel.CRITICAL, "关键测试"),
        (NotificationLevel.HIGH, "高优先级测试"),
        (NotificationLevel.NORMAL, "普通测试"),
        (NotificationLevel.LOW, "低优先级测试"),
        (NotificationLevel.DEBUG, "调试测试")
    ]
    
    for priority, title in priorities:
        print(f"\n🔹 测试 {priority.name} 优先级:")
        print(f"  优先级对象: {priority}")
        print(f"  优先级名称: {priority.name}")
        print(f"  优先级值: {priority.value}")
        
        reminder = Reminder(
            id=f"test-{priority.name.lower()}",
            title=title,
            content=f"这是一个{priority.name}级别的测试通知",
            priority=priority,
            trigger_at=now_utc
        )
        reminder.original_trigger_time = reminder.trigger_at
        
        # 获取格式配置
        format_config = notifier.config.get('format', {})
        print(f"  格式配置: {format_config}")
        
        # 测试图标获取
        priority_icons = format_config.get('priority_icons', {})
        print(f"  优先级图标配置: {priority_icons}")
        icon = priority_icons.get(priority.name, "📢")
        print(f"  获取的图标: {icon}")
        
        # 测试确认提示判断
        confirmation_config = format_config.get('confirmation_prompt', {})
        print(f"  确认提示配置: {confirmation_config}")
        
        enabled = confirmation_config.get('enabled', True)
        allowed_priorities = confirmation_config.get('only_for_priorities', [])
        should_show = enabled and (not allowed_priorities or priority.name in allowed_priorities)
        print(f"  是否启用: {enabled}")
        print(f"  允许的优先级: {allowed_priorities}")
        print(f"  当前优先级在允许列表中: {priority.name in allowed_priorities if allowed_priorities else '无限制'}")
        print(f"  应该显示确认提示: {should_show}")
        
        # 构建实际内容
        title, message = notifier._build_notification_content(reminder)
        print(f"  最终标题: {title}")
        print(f"  最终消息: {message}")
        print(f"  包含确认提示: {'是' if '💡 提示' in message else '否'}")

if __name__ == "__main__":
    try:
        debug_notification_issues()
    except Exception as e:
        print(f"❌ 调试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
