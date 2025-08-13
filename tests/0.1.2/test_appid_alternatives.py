#!/usr/bin/env python3
"""
测试不同AppId的弹出效果和点击行为
找到既能弹出又不会启动其他应用的方案
"""

import subprocess
import time

def test_different_appids():
    """测试不同的AppId方案"""
    
    test_cases = [
        {
            "name": "PowerShell Core",
            "appid": "Microsoft.PowerShell_8wekyb3d8bbwe!PowerShell",
            "description": "PowerShell应用ID"
        },
        {
            "name": "Windows Security", 
            "appid": "Microsoft.Windows.SecHealthUI_cw5n1h2txyewy!SecHealthUI",
            "description": "Windows安全中心"
        },
        {
            "name": "Generic Windows App",
            "appid": "windows.immersivecontrolpanel_cw5n1h2txyewy!microsoft.windows.immersivecontrolpanel",
            "description": "Windows设置应用"
        },
        {
            "name": "Minimal Custom",
            "appid": "ReminderApp",
            "description": "最简自定义ID"
        },
        {
            "name": "No AppId (Default)",
            "appid": "",
            "description": "不指定AppId"
        }
    ]
    
    for i, case in enumerate(test_cases, 1):
        print(f"\n🧪 测试 {i}: {case['name']}")
        print(f"   描述: {case['description']}")
        print(f"   AppId: {case['appid']}")
        
        success = test_single_appid(case['appid'], case['name'])
        
        if success:
            print("   ✅ 发送成功")
            print("   📱 请观察：1) 是否弹出 2) 点击后的行为")
        else:
            print("   ❌ 发送失败")
            
        time.sleep(3)
        input("   按回车继续下一个测试...")

def test_single_appid(appid: str, name: str) -> bool:
    """测试单个AppId"""
    
    # 创建PowerShell脚本
    if appid:
        notifier_line = f'$notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("{appid}")'
    else:
        notifier_line = '$notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier()'
    
    ps_script = f'''
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null

$template = @"
<toast duration="short" activationType="protocol" launch="https://example.com">
    <visual>
        <binding template="ToastGeneric">
            <text>测试: {name}</text>
            <text>AppId: {appid if appid else "默认"}</text>
            <text>点击此通知测试行为</text>
        </binding>
    </visual>
    <audio src="ms-winsoundevent:Notification.Default"/>
</toast>
"@

try {{
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($template)
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    
    $toast.Priority = [Windows.UI.Notifications.ToastNotificationPriority]::High
    $toast.SuppressPopup = $false
    
    {notifier_line}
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
        
        return result.returncode == 0 and "SUCCESS" in result.stdout
        
    except Exception as e:
        print(f"   异常: {e}")
        return False

def test_custom_action_toast():
    """测试自定义行为的Toast"""
    print("\n🎯 特别测试：自定义点击行为的Toast")
    
    ps_script = '''
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null

$template = @"
<toast duration="short" activationType="background">
    <visual>
        <binding template="ToastGeneric">
            <text>智能提醒器</text>
            <text>这是一个自定义行为的通知</text>
            <text>点击应该不会启动其他应用</text>
        </binding>
    </visual>
    <audio src="ms-winsoundevent:Notification.Default"/>
    <actions>
        <action content="确定" arguments="ok" activationType="background"/>
        <action content="忽略" arguments="dismiss" activationType="background"/>
    </actions>
</toast>
"@

try {
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($template)
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    
    $toast.Priority = [Windows.UI.Notifications.ToastNotificationPriority]::High
    $toast.SuppressPopup = $false
    
    # 尝试使用最简单的自定义AppId
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("智能提醒器")
    $notifier.Show($toast)
    
    Write-Output "CUSTOM_SUCCESS"
} catch {
    Write-Output "CUSTOM_ERROR: $($_.Exception.Message)"
    exit 1
}
'''

    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        success = result.returncode == 0 and "CUSTOM_SUCCESS" in result.stdout
        print(f"   结果: {'✅ 成功' if success else '❌ 失败'}")
        print("   📱 请测试点击行为是否正常")
        
        return success
        
    except Exception as e:
        print(f"   异常: {e}")
        return False

def main():
    print("🔍 AppId方案测试 - 找到既弹出又不启动其他应用的方案")
    print("=" * 70)
    print("目标：找到能弹出Toast但点击时不会启动计算器的方案")
    print()
    
    # 测试不同AppId
    test_different_appids()
    
    # 测试自定义行为
    test_custom_action_toast()
    
    print("\n" + "=" * 70)
    print("🎯 测试总结：")
    print("请根据测试结果选择最佳方案：")
    print("1. 能弹出且点击行为正常的AppId")
    print("2. 或者能弹出但需要修改Toast行为的方案")

if __name__ == "__main__":
    main()
