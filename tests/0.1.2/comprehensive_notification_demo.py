#!/usr/bin/env python3
"""
智能提醒器通知系统综合演示
演示不同等级提醒的弹出效果、声音和自定义按钮功能
"""

import sys
import time
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from reminder.models import Reminder, NotificationLevel
from reminder.improved_notifier import ImprovedWindowsNotifier
from high_visibility_notifier import HighVisibilityNotifier
from logger import logger

def create_test_reminder(title: str, content: str, priority: NotificationLevel, reminder_id: str = "") -> Reminder:
    """创建测试提醒"""
    return Reminder(
        id=reminder_id or f"test_{int(time.time())}",
        title=title,
        content=content,
        trigger_at=datetime.now() + timedelta(seconds=1),
        priority=priority,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

def demo_notification_levels():
    """演示不同等级的通知效果"""
    print("🎬 智能提醒器通知系统综合演示")
    print("=" * 60)
    
    # 初始化通知器
    standard_notifier = ImprovedWindowsNotifier()
    high_vis_notifier = HighVisibilityNotifier()
    
    demos = [
        {
            "level": NotificationLevel.LOW,
            "title": "📝 低优先级提醒",
            "content": "这是一个低优先级提醒示例。会使用标准Toast通知，短时显示。",
            "notifier": standard_notifier,
            "description": "低优先级 - 标准Toast，默认声音，简单按钮"
        },
        {
            "level": NotificationLevel.NORMAL, 
            "title": "📊 普通提醒",
            "content": "这是一个普通优先级提醒。具有标准的弹出效果和声音提示。",
            "notifier": standard_notifier,
            "description": "普通优先级 - 增强Toast，标准声音，自定义按钮"
        },
        {
            "level": NotificationLevel.HIGH,
            "title": "⚠️ 高优先级提醒", 
            "content": "这是一个高优先级提醒！会有特殊的声音提示和持久弹出效果。请注意查看！",
            "notifier": high_vis_notifier,
            "description": "高优先级 - 特殊声音 + 持久Toast + 自定义按钮"
        },
        {
            "level": NotificationLevel.CRITICAL,
            "title": "🚨 紧急提醒",
            "content": "这是一个紧急提醒！！！会使用多种通知方式组合，包括系统声音、持久弹窗和备用对话框。请立即处理！",
            "notifier": high_vis_notifier,
            "description": "紧急级 - 组合通知：特殊声音 + 持久Toast + 系统对话框 + 控制台"
        }
    ]
    
    for i, demo in enumerate(demos, 1):
        print(f"\n🔔 演示 {i}/4: {demo['description']}")
        print(f"   标题: {demo['title']}")
        print(f"   等级: {demo['level'].value}")
        
        # 创建测试提醒
        reminder = create_test_reminder(
            title=demo['title'],
            content=demo['content'],
            priority=demo['level'],
            reminder_id=f"demo_{i}_{int(time.time())}"
        )
        
        # 发送通知
        result = demo['notifier'].send_notification(reminder)
        
        if result.success:
            print(f"   ✅ 通知发送成功")
        else:
            print(f"   ❌ 通知发送失败: {result.error_message}")
        
        # 等待用户确认
        input(f"   👀 请查看通知效果，然后按回车继续下一个演示...")

def demo_custom_buttons():
    """演示自定义按钮功能"""
    print(f"\n🎯 自定义按钮功能演示")
    print("=" * 40)
    
    # 演示不同的按钮配置
    button_demos = [
        {
            "title": "📅 会议提醒",
            "content": "您有一个重要会议即将开始",
            "buttons": ["✅ 参加会议", "⏰ 延迟5分钟", "❌ 取消"]
        },
        {
            "title": "💊 用药提醒", 
            "content": "该吃药了！请按时服用您的药物",
            "buttons": ["✅ 已服用", "⏰ 稍后提醒", "ℹ️ 查看说明"]
        },
        {
            "title": "🏃 运动提醒",
            "content": "今天的运动计划：跑步30分钟",
            "buttons": ["🏃 开始运动", "⏰ 延后1小时", "🚫 今天跳过"]
        }
    ]
    
    for i, demo in enumerate(button_demos, 1):
        print(f"\n🔘 按钮演示 {i}/3: {demo['title']}")
        
        # 创建具有自定义按钮的PowerShell脚本
        buttons_xml = ""
        for j, button_text in enumerate(demo['buttons']):
            buttons_xml += f'<action content="{button_text}" arguments="btn_{j}" activationType="background"/>\n        '
        
        safe_title = demo['title'].replace('"', '""')
        safe_content = demo['content'].replace('"', '""')
        
        ps_script = f'''
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null

$template = @"
<toast duration="long" scenario="reminder" activationType="background">
    <visual>
        <binding template="ToastGeneric">
            <text hint-maxLines="2">{safe_title}</text>
            <text hint-maxLines="3" hint-wrap="true">{safe_content}</text>
            <text hint-style="captionSubtle">自定义按钮演示 - {datetime.now().strftime('%H:%M:%S')}</text>
        </binding>
    </visual>
    <audio src="ms-winsoundevent:Notification.Default"/>
    <actions>
        {buttons_xml}
    </actions>
</toast>
"@

try {{
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($template)
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    
    $toast.Priority = [Windows.UI.Notifications.ToastNotificationPriority]::High
    $toast.SuppressPopup = $false
    $toast.Tag = "custom_btn_demo_{i}"
    $toast.Group = "按钮演示"
    
    $appId = "智能提醒器.ButtonDemo"
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId)
    $notifier.Show($toast)
    
    Write-Output "SUCCESS"
}} catch {{
    Write-Output "ERROR: $($_.Exception.Message)"
    exit 1
}}
'''
        
        try:
            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0 and "SUCCESS" in result.stdout:
                print(f"   ✅ 自定义按钮通知发送成功")
                print(f"   📋 按钮: {', '.join(demo['buttons'])}")
            else:
                print(f"   ❌ 通知发送失败")
                print(f"   📄 输出: {result.stdout}")
                print(f"   ⚠️ 错误: {result.stderr}")
                
        except Exception as e:
            print(f"   ❌ 发送异常: {e}")
        
        input(f"   👀 请查看自定义按钮效果，然后按回车继续...")

def demo_sound_effects():
    """演示不同的声音效果"""
    print(f"\n🔊 声音效果演示")
    print("=" * 30)
    
    sound_demos = [
        {
            "name": "默认通知音",
            "sound": "ms-winsoundevent:Notification.Default",
            "description": "标准的Windows通知声音"
        },
        {
            "name": "提醒音",
            "sound": "ms-winsoundevent:Notification.Reminder", 
            "description": "温和的提醒声音"
        },
        {
            "name": "警报音",
            "sound": "ms-winsoundevent:Notification.Looping.Alarm",
            "description": "紧急情况使用的警报声音"
        },
        {
            "name": "系统音",
            "sound": "ms-winsoundevent:Notification.System",
            "description": "系统级通知声音"
        }
    ]
    
    for i, demo in enumerate(sound_demos, 1):
        print(f"\n🎵 声音演示 {i}/4: {demo['name']}")
        print(f"   描述: {demo['description']}")
        
        ps_script = f'''
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null

$template = @"
<toast duration="short" activationType="background">
    <visual>
        <binding template="ToastGeneric">
            <text>🎵 {demo['name']}</text>
            <text>{demo['description']}</text>
        </binding>
    </visual>
    <audio src="{demo['sound']}" loop="false"/>
    <actions>
        <action content="🔇 静音" arguments="mute" activationType="background"/>
        <action content="✅ 确定" arguments="ok" activationType="background"/>
    </actions>
</toast>
"@

try {{
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($template)
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    
    $toast.Priority = [Windows.UI.Notifications.ToastNotificationPriority]::High
    $toast.SuppressPopup = $false
    
    $appId = "智能提醒器.SoundDemo"
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId)
    $notifier.Show($toast)
    
    Write-Output "SUCCESS"
}} catch {{
    Write-Output "ERROR: $($_.Exception.Message)"
    exit 1
}}
'''
        
        try:
            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0 and "SUCCESS" in result.stdout:
                print(f"   ✅ 声音演示发送成功")
            else:
                print(f"   ❌ 声音演示失败: {result.stderr}")
                
        except Exception as e:
            print(f"   ❌ 发送异常: {e}")
        
        input(f"   👂 请听声音效果，然后按回车继续...")

def main():
    """主函数"""
    print("🚀 启动智能提醒器通知系统综合演示")
    print(f"⏰ 时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("\n这个演示将展示：")
    print("  📊 不同等级提醒的弹出效果")
    print("  🔘 自定义按钮功能")  
    print("  🔊 不同声音效果")
    print("  ⚡ 通知可见性和点击行为")
    
    input("\n按回车开始演示...")
    
    try:
        # 1. 演示不同等级的通知
        demo_notification_levels()
        
        # 2. 演示自定义按钮
        demo_custom_buttons()
        
        # 3. 演示声音效果
        demo_sound_effects()
        
        print("\n🎉 所有演示完成！")
        print("\n📋 功能总结：")
        print("  ✅ 不同等级提醒有不同的弹出和声音效果")
        print("  ✅ 支持自定义按钮内容和样式")
        print("  ✅ 所有按钮都是background activation，点击只关闭通知")
        print("  ✅ Toast通知确保弹出，不会启动其他应用")
        print("  ✅ 紧急提醒有多重通知保障")
        
        print("\n📝 注意事项：")
        print("  ⚠️  按钮点击目前只能关闭通知，无法直接触发Python回调")
        print("  ⚠️  如需更复杂的按钮交互，需要额外的本地服务监听")
        print("  💡 当前实现已满足大部分使用场景的需求")
        
    except KeyboardInterrupt:
        print("\n\n❌ 演示被用户中断")
    except Exception as e:
        print(f"\n\n❌ 演示过程中出现错误: {e}")
        logger.error(f"演示错误: {e}")

if __name__ == "__main__":
    main()
