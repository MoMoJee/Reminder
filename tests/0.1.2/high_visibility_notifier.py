#!/usr/bin/env python3
"""
增强可见性通知器
专门解决Toast通知不易察觉的问题
"""

import subprocess
import time
import logging
from datetime import datetime
from typing import Optional

from reminder.models import Reminder, NotificationResult, NotificationLevel
from logger import logger

class HighVisibilityNotifier:
    """
    高可见性通知器
    确保用户能够看到重要提醒
    """

    def __init__(self):
        self.app_id = "智能提醒器.HighVisibility"
        logger.info("高可见性通知器初始化完成")

    def send_notification(self, reminder: Reminder) -> NotificationResult:
        """发送高可见性通知"""
        try:
            title = reminder.title or "提醒"
            message = reminder.content or "您有一个提醒"
            priority = reminder.priority
            
            # 根据优先级选择通知策略
            if priority == NotificationLevel.CRITICAL:
                success = self._send_critical_notification(title, message)
            elif priority == NotificationLevel.HIGH:
                success = self._send_high_priority_notification(title, message)
            else:
                success = self._send_enhanced_toast(title, message, priority)
            
            if success:
                logger.info(f"高可见性通知发送成功: {reminder.id}")
                return NotificationResult(success=True)
            else:
                logger.error(f"高可见性通知发送失败: {reminder.id}")
                return NotificationResult(success=False, error_message="通知发送失败")
                
        except Exception as e:
            error_msg = f"通知发送异常: {str(e)}"
            logger.error(f"通知异常: {reminder.id} - {error_msg}")
            return NotificationResult(success=False, error_message=error_msg)

    def _send_critical_notification(self, title: str, message: str) -> bool:
        """发送紧急通知（多种方式组合）"""
        try:
            logger.info("发送紧急通知（多种方式组合）")
            
            # 1. 先播放系统声音
            self._play_system_sound("critical")
            
            # 2. 发送持久Toast通知
            toast_success = self._send_persistent_toast(title, message, "alarm")
            
            # 3. 同时发送系统对话框（作为备选）
            dialog_success = self._send_system_dialog(title, message, "critical")
            
            # 4. 控制台通知
            console_success = self._send_console_alert(title, message)
            
            return toast_success or dialog_success or console_success
            
        except Exception as e:
            logger.error(f"紧急通知发送失败: {e}")
            return False

    def _send_high_priority_notification(self, title: str, message: str) -> bool:
        """发送高优先级通知"""
        try:
            logger.info("发送高优先级通知")
            
            # 1. 播放提示音
            self._play_system_sound("high")
            
            # 2. 发送增强Toast
            toast_success = self._send_persistent_toast(title, message, "reminder")
            
            # 3. 如果Toast失败，使用气球通知
            if not toast_success:
                return self._send_balloon_notification(title, message)
            
            return toast_success
            
        except Exception as e:
            logger.error(f"高优先级通知发送失败: {e}")
            return False

    def _send_enhanced_toast(self, title: str, message: str, priority: NotificationLevel) -> bool:
        """发送增强的Toast通知"""
        try:
            # 清理字符串
            safe_title = str(title).replace('"', '""')[:100]
            safe_message = str(message).replace('"', '""')[:300]
            
            # 根据优先级设置属性
            duration = "long"
            scenario = "reminder"
            audio_loop = "false"
            
            ps_script = f'''
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null

$template = @"
<toast duration="{duration}" scenario="{scenario}" activationType="background">
    <visual>
        <binding template="ToastGeneric">
            <text hint-maxLines="2" hint-wrap="true">🔔 {safe_title}</text>
            <text hint-maxLines="4" hint-wrap="true">{safe_message}</text>
            <text hint-style="captionSubtle">智能提醒器 | 时间: $(Get-Date -Format 'HH:mm:ss')</text>
        </binding>
    </visual>
    <audio src="ms-winsoundevent:Notification.Default" loop="{audio_loop}"/>
    <actions>
        <action content="✅ 确定" arguments="ok" activationType="background"/>
        <action content="🔕 稍后提醒" arguments="snooze" activationType="background"/>
    </actions>
</toast>
"@

try {{
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($template)
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    
    # 设置高优先级
    $toast.Priority = [Windows.UI.Notifications.ToastNotificationPriority]::High
    $toast.SuppressPopup = $false
    
    # 设置唯一标识
    $toast.Tag = "reminder_$(Get-Date -Format 'HHmmss')"
    $toast.Group = "智能提醒器"
    
    # 使用自定义AppId配合background activation
    $appId = "智能提醒器.HighVisibility"
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId)
    $notifier.Show($toast)
    
    Write-Output "TOAST_SUCCESS"
}} catch {{
    Write-Output "TOAST_ERROR: $($_.Exception.Message)"
    exit 1
}}
'''

            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=10
            )

            return result.returncode == 0 and "TOAST_SUCCESS" in result.stdout

        except Exception as e:
            logger.error(f"增强Toast通知失败: {e}")
            return False

    def _send_persistent_toast(self, title: str, message: str, scenario: str = "reminder") -> bool:
        """发送持久化Toast通知"""
        try:
            safe_title = str(title).replace('"', '""')[:100]
            safe_message = str(message).replace('"', '""')[:300]
            
            # 使用alarm scenario以获得最高可见性
            ps_script = f'''
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null

$template = @"
<toast duration="long" scenario="{scenario}" activationType="background">
    <visual>
        <binding template="ToastGeneric">
            <text>🚨 {safe_title}</text>
            <text>{safe_message}</text>
            <text>智能提醒器 - 重要通知</text>
        </binding>
    </visual>
    <audio src="ms-winsoundevent:Notification.Default" loop="false"/>
    <actions>
        <action content="我知道了" arguments="acknowledged" activationType="background"/>
        <action content="稍后提醒" arguments="snooze" activationType="background"/>
    </actions>
</toast>
"@

try {{
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($template)
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    
    $toast.Priority = [Windows.UI.Notifications.ToastNotificationPriority]::High
    $toast.SuppressPopup = $false
    
    # 使用自定义AppId配合background activation
    $appId = "智能提醒器.Persistent"
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId)
    $notifier.Show($toast)
    
    Write-Output "PERSISTENT_SUCCESS"
}} catch {{
    Write-Output "PERSISTENT_ERROR: $($_.Exception.Message)"
    exit 1
}}
'''

            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=10
            )

            return result.returncode == 0 and "PERSISTENT_SUCCESS" in result.stdout

        except Exception as e:
            logger.error(f"持久Toast通知失败: {e}")
            return False

    def _send_system_dialog(self, title: str, message: str, icon_type: str = "information") -> bool:
        """发送系统对话框"""
        try:
            safe_title = str(title).replace('"', '""')[:100]
            safe_message = str(message).replace('"', '""')[:300]
            
            icon_map = {
                "critical": "Error",
                "high": "Warning",
                "normal": "Information"
            }
            icon = icon_map.get(icon_type, "Information")
            
            ps_script = f'''
Add-Type -AssemblyName System.Windows.Forms
$result = [System.Windows.Forms.MessageBox]::Show(
    "{safe_message}`n`n点击确定继续...",
    "📢 {safe_title}",
    [System.Windows.Forms.MessageBoxButtons]::OK,
    [System.Windows.Forms.MessageBoxIcon]::{icon},
    [System.Windows.Forms.MessageBoxDefaultButton]::Button1,
    [System.Windows.Forms.MessageBoxOptions]::DefaultDesktopOnly
)
Write-Output "DIALOG_SUCCESS"
'''

            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=30  # 给用户足够时间点击
            )

            return result.returncode == 0 and "DIALOG_SUCCESS" in result.stdout

        except Exception as e:
            logger.error(f"系统对话框失败: {e}")
            return False

    def _send_balloon_notification(self, title: str, message: str) -> bool:
        """发送气球通知"""
        try:
            safe_title = str(title).replace('"', '""')[:50]
            safe_message = str(message).replace('"', '""')[:200]
            
            ps_script = f'''
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$notify = New-Object System.Windows.Forms.NotifyIcon
$notify.Icon = [System.Drawing.SystemIcons]::Information
$notify.BalloonTipTitle = "{safe_title}"
$notify.BalloonTipText = "{safe_message}"
$notify.BalloonTipIcon = [System.Windows.Forms.ToolTipIcon]::Info
$notify.Visible = $true

$notify.ShowBalloonTip(10000)
Start-Sleep -Seconds 3
$notify.Dispose()

Write-Output "BALLOON_SUCCESS"
'''

            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=15
            )

            return result.returncode == 0 and "BALLOON_SUCCESS" in result.stdout

        except Exception as e:
            logger.error(f"气球通知失败: {e}")
            return False

    def _send_console_alert(self, title: str, message: str) -> bool:
        """发送控制台警报"""
        try:
            timestamp = datetime.now().strftime("%H:%M:%S")
            
            print("\n" + "=" * 60)
            print(f"🚨 【重要提醒】 {timestamp}")
            print(f"标题: {title}")
            print(f"内容: {message}")
            print("=" * 60)
            
            # 播放系统声音
            try:
                import winsound
                winsound.MessageBeep(winsound.MB_ICONHAND)
                time.sleep(0.5)
                winsound.MessageBeep(winsound.MB_ICONHAND)
            except:
                pass
                
            return True

        except Exception as e:
            logger.error(f"控制台警报失败: {e}")
            return False

    def _play_system_sound(self, level: str):
        """播放系统声音"""
        try:
            import winsound
            
            if level == "critical":
                # 播放错误音
                winsound.MessageBeep(winsound.MB_ICONHAND)
                time.sleep(0.2)
                winsound.MessageBeep(winsound.MB_ICONHAND)
            elif level == "high":
                # 播放警告音
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            else:
                # 播放信息音
                winsound.MessageBeep(winsound.MB_OK)
                
        except Exception as e:
            logger.debug(f"系统声音播放失败: {e}")

    def test_notification(self) -> bool:
        """测试通知功能"""
        test_reminder = Reminder(
            title="高可见性测试",
            content="这是一个高可见性通知测试，请确认您是否看到了这个通知！",
            priority=NotificationLevel.HIGH
        )
        result = self.send_notification(test_reminder)
        return result.success

    def get_status(self) -> dict:
        """获取通知器状态"""
        return {
            "type": "high_visibility",
            "available": True,
            "features": ["toast", "dialog", "balloon", "console", "sound"]
        }

if __name__ == "__main__":
    # 独立测试
    notifier = HighVisibilityNotifier()
    print("测试高可见性通知器...")
    
    # 测试普通通知
    test_reminder = Reminder(
        title="测试通知",
        content="这是一个普通优先级的测试通知",
        priority=NotificationLevel.NORMAL
    )
    result = notifier.send_notification(test_reminder)
    print(f"普通通知结果: {result.success}")
    
    time.sleep(3)
    
    # 测试高优先级通知
    test_reminder_high = Reminder(
        title="重要提醒",
        content="这是一个高优先级的测试通知",
        priority=NotificationLevel.HIGH
    )
    result = notifier.send_notification(test_reminder_high)
    print(f"高优先级通知结果: {result.success}")
