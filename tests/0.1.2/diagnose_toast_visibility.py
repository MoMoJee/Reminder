#!/usr/bin/env python3
"""
通知可见性诊断工具
帮助诊断为什么Toast通知不显示的详细工具
"""

import subprocess
import sys
import time
import json

def check_notification_settings():
    """检查Windows通知设置"""
    print("🔍 检查Windows通知设置...")
    
    ps_script = '''
try {
    # 检查全局通知设置
    $globalPath = "HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Notifications\\Settings"
    if (Test-Path $globalPath) {
        $global = Get-ItemProperty -Path $globalPath -ErrorAction SilentlyContinue
        Write-Output "GLOBAL_NOTIFICATIONS: $($global.NOC_GLOBAL_SETTING_ALLOW_NOTIFICATION_SOUND)"
    }
    
    # 检查专注助手设置
    $focusPath = "HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\QuietHours"
    if (Test-Path $focusPath) {
        $focus = Get-ItemProperty -Path $focusPath -ErrorAction SilentlyContinue
        if ($focus.Profile) {
            Write-Output "FOCUS_ASSIST: $($focus.Profile)"
        }
    }
    
    # 检查是否在全屏模式
    Add-Type -TypeDefinition @"
        using System;
        using System.Runtime.InteropServices;
        public class Win32 {
            [DllImport("user32.dll")]
            public static extern IntPtr GetForegroundWindow();
            [DllImport("user32.dll")]
            public static extern bool GetWindowRect(IntPtr hWnd, out RECT lpRect);
            [DllImport("user32.dll")]
            public static extern int GetSystemMetrics(int nIndex);
        }
        public struct RECT {
            public int Left, Top, Right, Bottom;
        }
"@
    
    $hwnd = [Win32]::GetForegroundWindow()
    $rect = New-Object RECT
    [Win32]::GetWindowRect($hwnd, [ref]$rect) | Out-Null
    
    $screenWidth = [Win32]::GetSystemMetrics(0)  # SM_CXSCREEN
    $screenHeight = [Win32]::GetSystemMetrics(1) # SM_CYSCREEN
    
    if (($rect.Right - $rect.Left) -eq $screenWidth -and ($rect.Bottom - $rect.Top) -eq $screenHeight) {
        Write-Output "FULLSCREEN_MODE: True"
    } else {
        Write-Output "FULLSCREEN_MODE: False"
    }
    
} catch {
    Write-Output "ERROR: $($_.Exception.Message)"
}
'''
    
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        output = result.stdout
        print(f"   原始输出: {output}")
        
        # 解析输出
        if "FOCUS_ASSIST: 1" in output or "FOCUS_ASSIST: 2" in output:
            print("   ⚠️ 专注助手已启用 - 这可能阻止通知显示")
            return False
        elif "FOCUS_ASSIST: 0" in output:
            print("   ✅ 专注助手已关闭")
        
        if "FULLSCREEN_MODE: True" in output:
            print("   ⚠️ 检测到全屏模式 - 可能影响通知显示")
        else:
            print("   ✅ 非全屏模式")
            
        return True
        
    except Exception as e:
        print(f"   ❌ 检查失败: {e}")
        return False

def test_notification_with_debug():
    """测试通知并输出详细调试信息"""
    print("\n🧪 详细调试通知测试...")
    
    ps_script = '''
$ErrorActionPreference = "Continue"
$VerbosePreference = "Continue"

try {
    Write-Output "=== 开始通知调试 ==="
    
    # 加载必要的程序集
    Write-Output "加载Windows.UI.Notifications..."
    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
    [Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
    [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
    Write-Output "程序集加载完成"

    # 创建Toast模板
    $template = @"
<toast duration="long" scenario="reminder">
    <visual>
        <binding template="ToastGeneric">
            <text>🔧 调试通知</text>
            <text>时间: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
            
如果您看到这个通知，说明系统正常！</text>
        </binding>
    </visual>
    <audio src="ms-winsoundevent:Notification.Default" loop="false"/>
    <actions>
        <action content="我看到了！" arguments="seen"/>
        <action content="仍然没看到" arguments="not_seen"/>
    </actions>
</toast>
"@

    Write-Output "创建XML文档..."
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($template)
    Write-Output "XML创建成功"

    # 创建Toast通知
    Write-Output "创建Toast对象..."
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    
    # 设置通知属性
    Write-Output "设置通知属性..."
    $toast.Priority = [Windows.UI.Notifications.ToastNotificationPriority]::High
    $toast.SuppressPopup = $false
    
    # 添加事件处理
    $toast.add_Activated({
        param($sender, $args)
        Write-Output "TOAST_CLICKED: $($args.Arguments)"
    })
    
    $toast.add_Dismissed({
        param($sender, $args)
        Write-Output "TOAST_DISMISSED: $($args.Reason)"
    })
    
    $toast.add_Failed({
        param($sender, $args)
        Write-Output "TOAST_FAILED: $($args.ErrorCode)"
    })

    # 创建通知器
    Write-Output "创建通知器..."
    $appId = "智能提醒器.Debug.$(Get-Date -Format 'HHmmss')"
    Write-Output "使用AppId: $appId"
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId)
    Write-Output "通知器创建成功"

    # 显示通知
    Write-Output "显示通知..."
    $notifier.Show($toast)
    Write-Output "通知已发送到系统"
    
    # 等待一段时间观察结果
    Write-Output "等待5秒观察结果..."
    Start-Sleep -Seconds 5
    
    Write-Output "=== 调试完成 ==="
    Write-Output "SUCCESS"
    
} catch {
    Write-Output "EXCEPTION: $($_.Exception.Message)"
    Write-Output "STACK_TRACE: $($_.Exception.StackTrace)"
    Write-Output "INNER: $($_.Exception.InnerException)"
    exit 1
}
'''
    
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=20
        )
        
        print("PowerShell详细输出:")
        print(result.stdout)
        
        if result.stderr:
            print("PowerShell错误:")
            print(result.stderr)
            
        return result.returncode == 0 and "SUCCESS" in result.stdout
        
    except Exception as e:
        print(f"   ❌ 调试测试失败: {e}")
        return False

def check_toast_history():
    """检查Toast通知历史"""
    print("\n📜 检查Toast通知历史...")
    
    ps_script = '''
try {
    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
    
    # 获取通知历史
    $history = [Windows.UI.Notifications.ToastNotificationManager]::History
    $notifications = $history.GetHistory()
    
    Write-Output "NOTIFICATION_COUNT: $($notifications.Count)"
    
    foreach ($notification in $notifications | Select-Object -First 5) {
        Write-Output "NOTIFICATION: $($notification.Content.InnerText)"
    }
    
} catch {
    Write-Output "HISTORY_ERROR: $($_.Exception.Message)"
}
'''
    
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        print(f"   历史记录输出: {result.stdout}")
        return True
        
    except Exception as e:
        print(f"   ❌ 历史检查失败: {e}")
        return False

def main():
    print("🔍 Toast通知可见性完整诊断")
    print("=" * 60)
    
    # 检查系统设置
    settings_ok = check_notification_settings()
    
    # 详细调试测试
    debug_ok = test_notification_with_debug()
    
    # 检查历史
    history_ok = check_toast_history()
    
    print("\n" + "=" * 60)
    print("📊 诊断结果汇总:")
    print(f"   系统设置: {'✅ 正常' if settings_ok else '❌ 有问题'}")
    print(f"   调试测试: {'✅ 成功' if debug_ok else '❌ 失败'}")
    print(f"   历史记录: {'✅ 可访问' if history_ok else '❌ 无法访问'}")
    
    print("\n🎯 推荐操作:")
    print("1. 如果调试测试成功但您没看到通知:")
    print("   - 检查屏幕右下角（通知可能很快消失）")
    print("   - 检查Windows通知中心（Win+A）")
    print("   - 确保没有其他应用程序全屏运行")
    
    print("\n2. 如果专注助手已启用:")
    print("   - 按 Win+U 快速关闭专注助手")
    print("   - 或在设置中手动关闭")
    
    print("\n3. 如果问题持续:")
    print("   - 重启Windows通知服务")
    print("   - 重新登录Windows用户")
    print("   - 检查第三方安全软件设置")

if __name__ == "__main__":
    main()
