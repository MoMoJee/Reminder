#!/usr/bin/env python3
"""调试真实通知发送问题"""

import sys
import os
from datetime import datetime, timedelta

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.models import Reminder, NotificationLevel
from reminder.config_manager import ConfigManager
from reminder.improved_notifier import ImprovedWindowsNotifier

def debug_real_notification():
    """调试真实的通知发送问题"""
    print("🔍 调试真实通知发送问题")
    print("=" * 50)
    
    # 初始化配置管理器 - 就像调度器那样
    config_manager = ConfigManager()
    
    # 初始化通知器 - 就像调度器那样
    notifier = ImprovedWindowsNotifier()
    
    print(f"📋 通知器配置: {notifier.config}")
    
    # 创建测试提醒
    test_cases = [
        {
            'title': '重要会议',
            'content': '部门例会开始',
            'priority': NotificationLevel.CRITICAL,
            'description': 'CRITICAL级别 - 应该显示确认提示和🚨图标'
        },
        {
            'title': '买菜提醒',
            'content': '别忘记买菜',
            'priority': NotificationLevel.NORMAL,
            'description': 'NORMAL级别 - 不应该显示确认提示，使用🔔图标'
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
        reminder.__post_init__()
        
        # 获取格式配置
        format_config = notifier.config.get('format', {})
        print(f"  📝 格式配置: {format_config}")
        
        # 测试构建通知内容
        title, message = notifier._build_notification_content(reminder)
        
        print(f"  📋 构建的标题: {title}")
        print(f"  💬 构建的消息: {message}")
        
        # 测试确认提示逻辑
        confirmation_config = format_config.get('confirmation_prompt', {})
        should_show = notifier._should_show_confirmation_prompt(reminder, confirmation_config)
        print(f"  🔸 确认提示配置: {confirmation_config}")
        print(f"  🔸 应该显示确认提示: {should_show}")
        print(f"  🔸 优先级名称: {reminder.priority.name}")
        print(f"  🔸 允许的优先级: {confirmation_config.get('only_for_priorities', [])}")
        
        # 测试图标
        priority_icons = format_config.get('priority_icons', {})
        icon = priority_icons.get(reminder.priority.name, "📢")
        print(f"  🔸 图标配置: {priority_icons}")
        print(f"  🔸 获取的图标: {icon}")

if __name__ == "__main__":
    debug_real_notification()
