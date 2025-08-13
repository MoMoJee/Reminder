#!/usr/bin/env python3
"""
测试静默通知功能
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reminder.models import Reminder, NotificationLevel
from reminder.improved_notifier import ImprovedWindowsNotifier
from datetime import datetime

def test_silent_notification():
    """测试静默通知功能"""
    
    print("=== 测试静默通知功能 ===\n")
    
    notifier = ImprovedWindowsNotifier()
    
    # 测试1：正常通知（有声音）
    print("1. 测试正常通知（应该有声音）...")
    normal_reminder = Reminder(
        title="正常通知测试",
        content="这是一个正常的通知，应该有声音",
        priority=NotificationLevel.HIGH
    )
    
    # 检测是否为静默通知
    is_silent = notifier._is_silent_notification(normal_reminder)
    print(f"   正常通知静默检测结果: {is_silent}")
    
    if not is_silent:
        print("   ✅ 正常通知正确识别为非静默")
    else:
        print("   ❌ 正常通知错误识别为静默")
    
    # 发送正常通知
    result = notifier.send_notification(normal_reminder)
    print(f"   正常通知发送结果: {result.success}")
    
    input("   请确认是否听到声音，然后按回车继续...")
    
    # 测试2：静默通知（无声音）
    print("\n2. 测试静默通知（应该无声音）...")
    silent_reminder = Reminder(
        id="test-reminder_silent",  # 包含_silent后缀
        title="🔇 静默通知测试",
        content="[静默通知] 这是一个静默通知，应该无声音",
        priority=NotificationLevel.LOW,
        tags=["静默通知"],
        custom_sound=None
    )
    
    # 检测是否为静默通知
    is_silent = notifier._is_silent_notification(silent_reminder)
    print(f"   静默通知静默检测结果: {is_silent}")
    
    if is_silent:
        print("   ✅ 静默通知正确识别为静默")
    else:
        print("   ❌ 静默通知错误识别为非静默")
    
    # 发送静默通知
    result = notifier.send_notification(silent_reminder)
    print(f"   静默通知发送结果: {result.success}")
    
    input("   请确认是否没有听到声音，然后按回车继续...")
    
    # 测试3：不同的静默标识
    print("\n3. 测试不同的静默标识...")
    
    test_cases = [
        {
            "name": "ID后缀静默",
            "reminder": Reminder(id="test123_silent", title="测试", content="测试内容")
        },
        {
            "name": "标题图标静默", 
            "reminder": Reminder(title="🔇 测试", content="测试内容")
        },
        {
            "name": "内容标识静默",
            "reminder": Reminder(title="测试", content="[静默通知] 测试内容")
        },
        {
            "name": "标签静默",
            "reminder": Reminder(title="测试", content="测试内容", tags=["静默通知"])
        },
        {
            "name": "自定义声音为None",
            "reminder": Reminder(title="测试", content="测试内容", custom_sound=None)
        }
    ]
    
    for case in test_cases:
        is_silent = notifier._is_silent_notification(case["reminder"])
        status = "✅" if is_silent else "❌"
        print(f"   {status} {case['name']}: {is_silent}")
    
    print("\n=== 静默通知功能测试完成 ===")

if __name__ == "__main__":
    test_silent_notification()
