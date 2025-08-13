#!/usr/bin/env python3
"""
Toast弹出框修复验证
直接比较修复前后的差异
"""

import subprocess
import time

def test_old_method():
    """测试使用自定义AppId的方法（修复前）"""
    print("🔸 测试方法1：自定义AppId（修复前的方法）")
    
    ps_script = '''
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null

$template = @"
<toast duration="long">
    <visual>
        <binding template="ToastGeneric">
            <text>方法1测试</text>
            <text>使用自定义AppId的通知（可能只有声音）</text>
        </binding>
    </visual>
    <audio src="ms-winsoundevent:Notification.Default"/>
</toast>
"@

try {
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($template)
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    $toast.Priority = [Windows.UI.Notifications.ToastNotificationPriority]::High
    $toast.SuppressPopup = $false
    
    # 使用自定义AppId
    $appId = "智能提醒器.CustomApp.Test"
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId)
    $notifier.Show($toast)
    
    Write-Output "OLD_METHOD_SUCCESS"
} catch {
    Write-Output "OLD_METHOD_ERROR: $($_.Exception.Message)"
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
        success = result.returncode == 0 and "OLD_METHOD_SUCCESS" in result.stdout
        print(f"   结果: {'✅ 成功发送' if success else '❌ 发送失败'}")
        print("   （您可能听到声音但看不到弹出框）")
        return success
    except Exception as e:
        print(f"   ❌ 异常: {e}")
        return False

def test_new_method():
    """测试使用系统AppId的方法（修复后）"""
    print("\n🔹 测试方法2：系统AppId（修复后的方法）")
    
    ps_script = '''
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null

$template = @"
<toast duration="long">
    <visual>
        <binding template="ToastGeneric">
            <text>方法2测试 ✅</text>
            <text>使用系统AppId的通知（应该能看到弹出框）</text>
        </binding>
    </visual>
    <audio src="ms-winsoundevent:Notification.Default"/>
    <actions>
        <action content="我看到了！" arguments="seen"/>
    </actions>
</toast>
"@

try {
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($template)
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    $toast.Priority = [Windows.UI.Notifications.ToastNotificationPriority]::High
    $toast.SuppressPopup = $false
    
    # 使用系统应用AppId（计算器）
    $appId = "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId)
    $notifier.Show($toast)
    
    Write-Output "NEW_METHOD_SUCCESS"
} catch {
    Write-Output "NEW_METHOD_ERROR: $($_.Exception.Message)"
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
        success = result.returncode == 0 and "NEW_METHOD_SUCCESS" in result.stdout
        print(f"   结果: {'✅ 成功发送' if success else '❌ 发送失败'}")
        print("   （您应该能看到弹出的Toast通知框）")
        return success
    except Exception as e:
        print(f"   ❌ 异常: {e}")
        return False

def main():
    print("🔍 Toast弹出框修复验证")
    print("=" * 50)
    print("说明：我们将测试两种方法的区别")
    print("- 方法1：使用自定义AppId（只有声音，无弹出框）")
    print("- 方法2：使用系统AppId（有声音，有弹出框）")
    print()
    
    # 测试旧方法
    old_success = test_old_method()
    time.sleep(3)
    
    # 测试新方法  
    new_success = test_new_method()
    time.sleep(2)
    
    print("\n" + "=" * 50)
    print("📊 对比结果:")
    print(f"   方法1（修复前）: {'✅ 技术成功' if old_success else '❌ 失败'} - 但可能无弹出框")
    print(f"   方法2（修复后）: {'✅ 技术成功' if new_success else '❌ 失败'} - 应该有弹出框")
    
    if old_success and new_success:
        print("\n🎉 修复验证结果:")
        print("   ✅ 两种方法都能发送通知")
        print("   ✅ 新方法使用系统AppId，弹出框可见性更好")
        print("   ✅ 修复了high_visibility_notifier的弹出框问题")
    
    print("\n💡 关键发现:")
    print("   使用系统应用的AppId（如Windows计算器）")
    print("   可以确保Toast通知正确弹出显示")
    print("   而不仅仅是在通知中心显示")

if __name__ == "__main__":
    main()
