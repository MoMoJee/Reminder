#!/usr/bin/env python3
"""
通知调试脚本 - 诊断为什么通知不显示
"""

import subprocess
import time
import sys
from reminder.improved_notifier import ImprovedWindowsNotifier
from reminder.models import Reminder, NotificationLevel
from logger import logger

def test_powershell_permissions():
    """测试PowerShell执行权限"""
    print("🔐 测试PowerShell执行权限...")
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", "Get-ExecutionPolicy"],
            capture_output=True,
            text=True,
            timeout=5
        )
        print(f"   执行策略: {result.stdout.strip()}")
        if result.returncode != 0:
            print(f"   ❌ PowerShell错误: {result.stderr}")
            return False
        return True
    except Exception as e:
        print(f"   ❌ PowerShell测试失败: {e}")
        return False

def test_windows_notifications_api():
    """测试Windows通知API是否可用"""
    print("\n📱 测试Windows通知API...")
    ps_script = '''
try {
    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
    Write-Output "API_AVAILABLE"
} catch {
    Write-Error $_.Exception.Message
    exit 1
}
'''
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=5
        )
        if "API_AVAILABLE" in result.stdout:
            print("   ✅ Windows通知API可用")
            return True
        else:
            print(f"   ❌ API不可用: {result.stderr}")
            return False
    except Exception as e:
        print(f"   ❌ API测试失败: {e}")
        return False

def test_notification_settings():
    """检查Windows通知设置"""
    print("\n⚙️ 检查Windows通知设置...")
    ps_script = '''
try {
    # 检查通知设置
    $path = "HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Notifications\\Settings"
    if (Test-Path $path) {
        $settings = Get-ItemProperty -Path $path -ErrorAction SilentlyContinue
        Write-Output "NOTIFICATIONS_ENABLED"
    }
    
    # 检查专注助手
    $focusPath = "HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\QuietHours"
    if (Test-Path $focusPath) {
        $profile = Get-ItemProperty -Path $focusPath -Name "Profile" -ErrorAction SilentlyContinue
        if ($profile) {
            Write-Output "FOCUS_ASSIST_PROFILE: $($profile.Profile)"
        }
    }
} catch {
    Write-Error $_.Exception.Message
}
'''
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=5
        )
        
        output = result.stdout
        if "NOTIFICATIONS_ENABLED" in output:
            print("   ✅ 通知功能已启用")
        else:
            print("   ⚠️ 通知设置可能被禁用")
            
        if "FOCUS_ASSIST_PROFILE" in output:
            profile = output.split("FOCUS_ASSIST_PROFILE: ")[1].strip()
            if profile in ["1", "2"]:
                print(f"   ⚠️ 专注助手已激活 (Profile: {profile})")
                return False
            else:
                print(f"   ✅ 专注助手未激活 (Profile: {profile})")
        
        return True
    except Exception as e:
        print(f"   ❌ 设置检查失败: {e}")
        return False

def test_detailed_toast_notification():
    """详细测试Toast通知"""
    print("\n🍞 详细测试Toast通知...")
    
    # 更详细的PowerShell脚本，包含更多调试信息
    ps_script = '''
try {
    Write-Output "正在加载Windows.UI.Notifications..."
    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
    [Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
    [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
    Write-Output "API加载成功"

    $template = @"
<toast duration="long">
    <visual>
        <binding template="ToastGeneric">
            <text>🔧 调试测试通知</text>
            <text>如果您看到这个通知，说明Toast功能正常工作！时间: $(Get-Date)</text>
        </binding>
    </visual>
    <audio silent="false"/>
    <actions>
        <action content="确定" arguments="ok"/>
    </actions>
</toast>
"@

    Write-Output "创建XML文档..."
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($template)
    Write-Output "XML解析成功"

    Write-Output "创建Toast通知..."
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    Write-Output "Toast对象创建成功"

    Write-Output "创建通知器..."
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("智能提醒器调试")
    Write-Output "通知器创建成功"

    Write-Output "显示通知..."
    $notifier.Show($toast)
    Write-Output "通知已发送"
    
    Write-Output "SUCCESS"
} catch {
    Write-Output "ERROR: $($_.Exception.Message)"
    Write-Output "详细错误: $($_.Exception)"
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
        
        print("PowerShell输出:")
        print(f"   标准输出: {result.stdout}")
        if result.stderr:
            print(f"   错误输出: {result.stderr}")
        print(f"   返回码: {result.returncode}")
        
        if result.returncode == 0 and "SUCCESS" in result.stdout:
            print("   ✅ Toast通知发送成功")
            return True
        else:
            print("   ❌ Toast通知发送失败")
            return False
            
    except Exception as e:
        print(f"   ❌ 测试异常: {e}")
        return False

def test_alternative_methods():
    """测试备选通知方法"""
    print("\n🔄 测试备选通知方法...")
    
    notifier = ImprovedWindowsNotifier()
    
    # 测试PowerShell气球通知
    print("   测试PowerShell气球通知...")
    try:
        success = notifier._send_powershell_balloon(
            "调试测试", 
            "如果您看到这个气球通知，说明PowerShell方法工作正常！",
            NotificationLevel.NORMAL
        )
        print(f"   气球通知结果: {'✅ 成功' if success else '❌ 失败'}")
    except Exception as e:
        print(f"   气球通知异常: {e}")
    
    # 测试控制台通知
    print("   测试控制台通知...")
    try:
        success = notifier._send_console_notification(
            "调试测试",
            "控制台通知测试",
            NotificationLevel.NORMAL
        )
        print(f"   控制台通知结果: {'✅ 成功' if success else '❌ 失败'}")
    except Exception as e:
        print(f"   控制台通知异常: {e}")

def main():
    print("🐛 智能提醒器通知调试工具")
    print("=" * 60)
    
    # 依次测试各个组件
    tests = [
        test_powershell_permissions,
        test_windows_notifications_api,
        test_notification_settings,
        test_detailed_toast_notification,
        test_alternative_methods
    ]
    
    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception as e:
            print(f"   ❌ 测试异常: {e}")
            results.append(False)
        
        time.sleep(1)  # 避免测试过快
    
    print("\n" + "=" * 60)
    print("📊 测试结果汇总:")
    test_names = [
        "PowerShell权限",
        "Windows通知API",
        "通知设置",
        "Toast通知",
        "备选方法"
    ]
    
    all_passed = True
    for i, (name, result) in enumerate(zip(test_names, results)):
        status = "✅ 通过" if result else "❌ 失败"
        print(f"   {i+1}. {name}: {status}")
        if not result:
            all_passed = False
    
    if all_passed:
        print("\n🎉 所有测试通过！通知应该正常工作。")
        print("\n💡 建议:")
        print("   - 请检查是否开启了专注助手或免打扰模式")
        print("   - 确保Windows通知权限已正确设置")
        print("   - 尝试重启应用或重新登录Windows")
    else:
        print("\n⚠️ 发现问题！请根据上述失败的测试项进行排查。")
        print("\n🔧 可能的解决方案:")
        print("   1. 以管理员身份运行PowerShell")
        print("   2. 检查Windows通知设置 (设置 > 系统 > 通知)")
        print("   3. 关闭专注助手 (Windows + U)")
        print("   4. 重启Windows通知服务")

if __name__ == "__main__":
    main()
