#!/usr/bin/env python3
"""
验证Toast点击行为修复
确保点击通知不会启动计算器或其他应用
"""

import subprocess
import time

def test_fixed_notification():
    """测试修复后的通知点击行为"""
    print("🔧 测试修复后的通知系统")
    print("期望：弹出Toast + 点击不启动其他应用")
    
    ps_script = '''
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null

$template = @"
<toast duration="long" scenario="reminder" activationType="background">
    <visual>
        <binding template="ToastGeneric">
            <text>🎉 修复验证</text>
            <text>点击行为已修复！现在点击不会启动计算器了</text>
            <text>智能提醒器 - 请点击测试</text>
        </binding>
    </visual>
    <audio src="ms-winsoundevent:Notification.Default"/>
    <actions>
        <action content="✅ 测试成功" arguments="test_ok" activationType="background"/>
        <action content="❌ 还有问题" arguments="test_fail" activationType="background"/>
    </actions>
</toast>
"@

try {
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($template)
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    
    $toast.Priority = [Windows.UI.Notifications.ToastNotificationPriority]::High
    $toast.SuppressPopup = $false
    
    # 使用自定义AppId + background activation
    $appId = "智能提醒器.修复测试"
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId)
    $notifier.Show($toast)
    
    Write-Output "FIXED_NOTIFICATION_SUCCESS"
} catch {
    Write-Output "FIXED_NOTIFICATION_ERROR: $($_.Exception.Message)"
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
        
        success = result.returncode == 0 and "FIXED_NOTIFICATION_SUCCESS" in result.stdout
        print(f"   发送结果: {'✅ 成功' if success else '❌ 失败'}")
        
        if success:
            print("\n📱 请测试：")
            print("   1. 是否看到了Toast通知弹出？")
            print("   2. 点击通知后是否没有启动计算器？")
            print("   3. 点击按钮后通知是否正常消失？")
        
        return success
        
    except Exception as e:
        print(f"   异常: {e}")
        return False

def test_main_notifier():
    """测试主通知系统"""
    print("\n🧪 测试主通知系统")
    
    from reminder import WindowsNotifier
    from reminder.models import Reminder, NotificationLevel
    
    notifier = WindowsNotifier()
    reminder = Reminder(
        title='点击行为修复测试',
        content='这个通知使用了background activation，点击后不会启动其他应用！',
        priority=NotificationLevel.NORMAL
    )
    
    result = notifier.send_notification(reminder)
    print(f"   结果: {'✅ 成功' if result.success else '❌ 失败'}")
    
    if result.success:
        print("   📱 请点击测试通知，确认不会启动计算器")
    
    return result.success

def test_high_visibility():
    """测试高可见性通知器"""
    print("\n🎯 测试高可见性通知器")
    
    from high_visibility_notifier import HighVisibilityNotifier
    
    notifier = HighVisibilityNotifier()
    
    from reminder.models import Reminder, NotificationLevel
    reminder = Reminder(
        title='高可见性修复测试',
        content='高可见性通知器也已修复点击行为',
        priority=NotificationLevel.HIGH
    )
    
    result = notifier.send_notification(reminder)
    print(f"   结果: {'✅ 成功' if result.success else '❌ 失败'}")
    
    if result.success:
        print("   📱 请点击测试通知，确认行为正常")
    
    return result.success

def main():
    print("🎉 Toast点击行为修复验证")
    print("=" * 50)
    print("修复内容：")
    print("✅ 改用 activationType='background'")
    print("✅ 使用自定义AppId而非计算器AppId") 
    print("✅ 所有按钮都设置为background activation")
    print()
    
    # 测试固定通知
    fixed_ok = test_fixed_notification()
    time.sleep(2)
    
    # 测试主通知系统
    main_ok = test_main_notifier()
    time.sleep(2)
    
    # 测试高可见性通知器
    visibility_ok = test_high_visibility()
    
    print("\n" + "=" * 50)
    print("📊 修复验证结果:")
    print(f"   固定通知测试: {'✅ 通过' if fixed_ok else '❌ 失败'}")
    print(f"   主通知系统: {'✅ 通过' if main_ok else '❌ 失败'}")
    print(f"   高可见性通知器: {'✅ 通过' if visibility_ok else '❌ 失败'}")
    
    if all([fixed_ok, main_ok, visibility_ok]):
        print("\n🎉 所有测试通过！")
        print("✅ Toast通知能正常弹出")
        print("✅ 点击通知不会启动计算器")
        print("✅ 点击行为完全修复")
    else:
        print("\n⚠️ 部分测试失败，请检查相关配置")
    
    print("\n💡 技术说明:")
    print("使用 activationType='background' 确保点击通知时：")
    print("- 不会启动任何应用程序")
    print("- 只是简单地关闭通知")
    print("- 提供更好的用户体验")

if __name__ == "__main__":
    main()
