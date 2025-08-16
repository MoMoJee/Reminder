#!/usr/bin/env python3
"""测试当前通知系统"""

import sys
import os
from datetime import datetime, timedelta

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.models import Reminder, NotificationLevel
from reminder.improved_notifier import ImprovedWindowsNotifier
from reminder.config_manager import ConfigManager

def test_current_notifications():
    """测试当前的通知系统"""
    print("🧪 测试当前通知系统")
    print("=" * 50)
    
    # 初始化
    config_manager = ConfigManager()
    
    # 直接初始化通知器，就像调度器那样
    notifier = ImprovedWindowsNotifier()
    
    # 创建测试提醒
    test_cases = [
        {
            'title': '重要会议',
            'content': '部门例会开始',
            'priority': NotificationLevel.CRITICAL,
            'description': 'CRITICAL级别 - 应该显示确认提示和🚨图标'
        },
        {
            'title': '医生预约',
            'content': '下午3点医生预约',
            'priority': NotificationLevel.HIGH,
            'description': 'HIGH级别 - 应该显示确认提示和⚠️图标'
        },
        {
            'title': '买菜提醒',
            'content': '别忘记买菜',
            'priority': NotificationLevel.NORMAL,
            'description': 'NORMAL级别 - 不应该显示确认提示，使用🔔图标'
        },
        {
            'title': '检查邮件',
            'content': '定期检查邮件',
            'priority': NotificationLevel.LOW,
            'description': 'LOW级别 - 不应该显示确认提示，使用ℹ️图标'
        }
    ]
    
    for i, case in enumerate(test_cases, 1):
        print(f"\n🔸 测试 {i}: {case['description']}")
        
        # 创建提醒
        reminder = Reminder(
            title=case['title'],
            content=case['content'],
            trigger_at=datetime.now() + timedelta(minutes=1),
            priority=case['priority']
        )
        
        # 手动调用后初始化方法
        reminder.__post_init__()
        
        # 构建通知内容
        title, message = notifier._build_notification_content(reminder)
        
        print(f"  标题: {title}")
        print(f"  消息: {message}")
        
        # 验证期望
        if case['priority'] in [NotificationLevel.CRITICAL, NotificationLevel.HIGH]:
            has_confirmation = "💡 提示：" in message
            print(f"  确认提示: {'✅ 有' if has_confirmation else '❌ 无'}")
        else:
            has_confirmation = "💡 提示：" in message
            print(f"  确认提示: {'❌ 错误显示' if has_confirmation else '✅ 正确无'}")
        
        # 检查图标
        expected_icons = {
            NotificationLevel.CRITICAL: '🚨',
            NotificationLevel.HIGH: '⚠️',
            NotificationLevel.NORMAL: '🔔',
            NotificationLevel.LOW: 'ℹ️',
            NotificationLevel.DEBUG: '🔧'
        }
        
        expected_icon = expected_icons[case['priority']]
        has_correct_icon = title.startswith(expected_icon)
        print(f"  图标正确: {'✅' if has_correct_icon else '❌'} (期望: {expected_icon})")

if __name__ == "__main__":
    test_current_notifications()
