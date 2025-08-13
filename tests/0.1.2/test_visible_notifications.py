#!/usr/bin/env python3
"""
强制显示Toast通知测试
尝试不同的方法确保通知可见
"""

import subprocess
import time

def test_visible_toast():
    """测试可见的Toast通知"""
    print("🍞 测试强制可见Toast通知...")
    
    # 改进的PowerShell脚本，确保通知弹出
    ps_script = '''
try {
    # 加载必要的程序集
    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
    [Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
    [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null

    # 使用更完整的Toast模板
    $template = @"
<toast duration="long" scenario="alarm">
    <visual>
        <binding template="ToastGeneric">
            <text>🚨 重要提醒测试</text>
            <text>这是一个测试通知 - 时间: $(Get-Date -Format 'HH:mm:ss')</text>
            <text>如果您看到这个通知，说明系统正常工作！</text>
        </binding>
    </visual>
    <audio src="ms-winsoundevent:Notification.Default"/>
    <actions>
        <action content="确定" arguments="ok"/>
        <action content="稍后提醒" arguments="snooze"/>
    </actions>
</toast>
"@

    # 创建XML文档
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($template)

    # 创建Toast通知
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    
    # 设置通知属性
    $toast.Priority = [Windows.UI.Notifications.ToastNotificationPriority]::High
    $toast.SuppressPopup = $false
    
    # 使用应用程序名称创建通知器
    $appId = "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"  # 使用计算器的AppId
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId)
    
    # 显示通知
    $notifier.Show($toast)
    
    Write-Output "TOAST_SENT"
    
    # 等待一段时间
    Start-Sleep -Seconds 2
    
    Write-Output "SUCCESS"
} catch {
    Write-Output "ERROR: $($_.Exception.Message)"
    Write-Output "Stack: $($_.Exception.StackTrace)"
    exit 1
}
'''
    
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=15
        )
        
        print(f"返回码: {result.returncode}")
        print(f"输出: {result.stdout}")
        if result.stderr:
            print(f"错误: {result.stderr}")
            
        return result.returncode == 0 and "SUCCESS" in result.stdout
        
    except Exception as e:
        print(f"异常: {e}")
        return False

def test_system_notification():
    """使用系统内置的通知测试"""
    print("\n📢 测试系统内置通知...")
    
    ps_script = '''
try {
    # 使用msg命令（如果可用）
    $msgResult = msg $env:USERNAME "这是一个系统消息测试"
    Write-Output "MSG_SENT"
} catch {
    Write-Output "MSG_FAILED: $($_.Exception.Message)"
}

try {
    # 使用Windows Forms MessageBox
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.MessageBox]::Show("这是一个测试消息框`n`n点击确定关闭", "智能提醒器测试", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Information)
    Write-Output "MSGBOX_SENT"
} catch {
    Write-Output "MSGBOX_FAILED: $($_.Exception.Message)"
}
'''
    
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=30  # 给用户足够时间点击消息框
        )
        
        print(f"输出: {result.stdout}")
        return "MSGBOX_SENT" in result.stdout
        
    except Exception as e:
        print(f"异常: {e}")
        return False

def test_notification_center():
    """检查通知是否在通知中心"""
    print("\n🔔 检查通知中心...")
    
    ps_script = '''
try {
    # 尝试打开通知中心
    $shell = New-Object -ComObject Shell.Application
    $shell.ToggleDesktop()
    Start-Sleep -Milliseconds 500
    
    # 模拟Win+A快捷键打开通知中心
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.SendKeys]::SendWait("^{ESC}")  # 先按Ctrl+Esc
    Start-Sleep -Milliseconds 500
    [System.Windows.Forms.SendKeys]::SendWait("{LWIN}a")  # 然后Win+A
    
    Write-Output "NOTIFICATION_CENTER_OPENED"
} catch {
    Write-Output "FAILED: $($_.Exception.Message)"
}
'''
    
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        print("已尝试打开通知中心，请检查是否有未读通知")
        return True
        
    except Exception as e:
        print(f"异常: {e}")
        return False

def main():
    print("🔍 强制显示通知测试")
    print("=" * 50)
    
    # 首先测试可见Toast
    test_visible_toast()
    time.sleep(3)
    
    print("\n" + "=" * 50)
    print("请注意观察屏幕右下角是否有通知弹出！")
    print("如果没有看到弹出通知，请按任意键继续测试其他方法...")
    input()
    
    # 测试系统通知
    test_system_notification()
    
    # 检查通知中心
    test_notification_center()
    
    print("\n" + "=" * 50)
    print("📝 总结:")
    print("1. 如果看到了MessageBox，说明PowerShell和系统功能正常")
    print("2. 如果Toast通知没有弹出，可能的原因:")
    print("   - Windows通知设置中禁用了应用通知")
    print("   - 专注助手(勿扰模式)已开启")
    print("   - 第三方安全软件阻止了通知")
    print("   - 应用程序缺少适当的通知权限")
    print("\n🔧 建议操作:")
    print("1. 检查 设置 > 系统 > 通知 > 来自应用和其他发送者的通知")
    print("2. 检查 设置 > 系统 > 专注助手 (确保关闭)")
    print("3. 临时关闭防病毒软件测试")
    print("4. 以管理员身份运行程序")

if __name__ == "__main__":
    main()
