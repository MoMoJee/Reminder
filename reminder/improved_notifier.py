"""
改进的Windows通知器
专门解决win10toast库的问题和WPARAM错误
"""

import logging
import subprocess
import sys
import os
import time
import tempfile
from typing import Optional
from datetime import datetime

from .models import Reminder, NotificationResult, NotificationLevel
from logger import logger

class ImprovedWindowsNotifier:
    """
    改进的Windows通知器
    避免win10toast的pkg_resources警告和WPARAM错误
    """

    def __init__(self):
        self.notification_method = self._detect_best_method()
        logger.info(f"通知器初始化完成，使用方法: {self.notification_method}")

    def _detect_best_method(self) -> str:
        """检测最佳通知方法"""
        # 1. 检查是否可以使用Windows 10/11的原生Toast通知
        if self._check_native_toast_support():
            return "native_toast"
        
        # 2. 检查PowerShell可用性
        if self._check_powershell_support():
            return "powershell"
            
        # 3. 最后的备选方案
        return "console"

    def _check_native_toast_support(self) -> bool:
        """检查是否支持原生Toast通知"""
        try:
            # 检查Windows版本
            import platform
            windows_version = platform.version()
            major_version = int(windows_version.split('.')[0])
            
            # Windows 10 build 1903+ 支持toast通知
            if major_version >= 10:
                return True
        except:
            pass
        return False

    def _check_powershell_support(self) -> bool:
        """检查PowerShell支持"""
        try:
            result = subprocess.run(
                ["powershell.exe", "-Command", "Write-Output 'test'"],
                capture_output=True,
                timeout=5,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            return result.returncode == 0
        except:
            return False

    def send_notification(self, reminder: Reminder) -> NotificationResult:
        """发送通知"""
        try:
            title = reminder.title or "提醒"
            message = reminder.content or "您有一个提醒"
            
            success = False
            method_used = self.notification_method
            
            if self.notification_method == "native_toast":
                success = self._send_native_toast(title, message, reminder.priority)
            elif self.notification_method == "powershell":
                success = self._send_powershell_balloon(title, message, reminder.priority)
            else:
                success = self._send_console_notification(title, message, reminder.priority)
            
            # 如果主方法失败，尝试备选方案
            if not success and self.notification_method != "console":
                logger.warning(f"{method_used} 通知失败，尝试控制台通知")
                success = self._send_console_notification(title, message, reminder.priority)
                method_used = "console"

            if success:
                logger.info(f"{method_used} 通知发送成功: {reminder.id}")
                return NotificationResult(success=True)
            else:
                error_msg = f"所有通知方法都失败了"
                logger.error(f"通知发送失败: {reminder.id}")
                return NotificationResult(success=False, error_message=error_msg)

        except Exception as e:
            error_msg = f"通知发送异常: {str(e)}"
            logger.error(f"通知异常: {reminder.id} - {error_msg}")
            return NotificationResult(success=False, error_message=error_msg)

    def _send_native_toast(self, title: str, message: str, priority: NotificationLevel) -> bool:
        """使用Windows原生Toast通知（Windows 10+）"""
        try:
            # 创建临时的PowerShell脚本，使用Windows.UI.Notifications
            ps_script = f'''
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null

$template = @"
<toast>
    <visual>
        <binding template="ToastGeneric">
            <text>{title[:100]}</text>
            <text>{message[:300]}</text>
        </binding>
    </visual>
    <audio silent="false"/>
</toast>
"@

try {{
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($template)
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("智能提醒器")
    $notifier.Show($toast)
    Write-Output "SUCCESS"
}} catch {{
    Write-Error $_.Exception.Message
    exit 1
}}
'''

            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=8,
                creationflags=subprocess.CREATE_NO_WINDOW
            )

            return result.returncode == 0 and "SUCCESS" in result.stdout

        except Exception as e:
            logger.error(f"原生Toast通知失败: {e}")
            return False

    def _send_powershell_balloon(self, title: str, message: str, priority: NotificationLevel) -> bool:
        """使用PowerShell气球通知"""
        try:
            # 清理字符串，避免PowerShell注入
            safe_title = str(title).replace('"', '""')[:50]
            safe_message = str(message).replace('"', '""')[:200]
            
            # 根据优先级设置图标
            icon_map = {
                NotificationLevel.CRITICAL: "Error",
                NotificationLevel.HIGH: "Warning", 
                NotificationLevel.NORMAL: "Info",
                NotificationLevel.LOW: "Info",
                NotificationLevel.DEBUG: "Info"
            }
            icon = icon_map.get(priority, "Info")

            ps_script = f'''
try {{
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    
    $notify = New-Object System.Windows.Forms.NotifyIcon
    $notify.Icon = [System.Drawing.SystemIcons]::{icon}
    $notify.BalloonTipTitle = "{safe_title}"
    $notify.BalloonTipText = "{safe_message}" 
    $notify.BalloonTipIcon = [System.Windows.Forms.ToolTipIcon]::{icon}
    $notify.Visible = $true
    
    $notify.ShowBalloonTip(3000)
    Start-Sleep -Milliseconds 1000
    $notify.Dispose()
    
    Write-Output "SUCCESS"
}} catch {{
    Write-Error $_.Exception.Message
    exit 1
}}
'''

            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=6,
                creationflags=subprocess.CREATE_NO_WINDOW
            )

            return result.returncode == 0 and "SUCCESS" in result.stdout

        except Exception as e:
            logger.error(f"PowerShell气球通知失败: {e}")
            return False

    def _send_console_notification(self, title: str, message: str, priority: NotificationLevel) -> bool:
        """控制台通知（备选方案）"""
        try:
            # 根据优先级设置颜色和符号
            priority_symbols = {
                NotificationLevel.CRITICAL: "🚨",
                NotificationLevel.HIGH: "⚠️",
                NotificationLevel.NORMAL: "💡",
                NotificationLevel.LOW: "ℹ️",
                NotificationLevel.DEBUG: "🔧"
            }
            
            symbol = priority_symbols.get(priority, "📢")
            timestamp = datetime.now().strftime("%H:%M:%S")
            
            # 在控制台显示通知
            print(f"\n{symbol} 【提醒通知】 {timestamp}")
            print(f"标题: {title}")
            print(f"内容: {message}")
            print("-" * 50)
            
            # 可选：播放系统声音
            try:
                import winsound
                if priority in [NotificationLevel.CRITICAL, NotificationLevel.HIGH]:
                    winsound.MessageBeep(winsound.MB_ICONHAND)  # 错误音
                else:
                    winsound.MessageBeep(winsound.MB_OK)  # 信息音
            except:
                pass  # 如果播放声音失败，忽略错误
                
            return True

        except Exception as e:
            logger.error(f"控制台通知失败: {e}")
            return False

    def test_notification(self) -> bool:
        """测试通知功能"""
        test_reminder = Reminder(
            title="测试通知",
            content="这是一个测试通知，验证通知系统是否正常工作",
            priority=NotificationLevel.NORMAL
        )
        result = self.send_notification(test_reminder)
        return result.success

    def get_status(self) -> dict:
        """获取通知器状态"""
        return {
            "method": self.notification_method,
            "native_toast_support": self._check_native_toast_support(),
            "powershell_support": self._check_powershell_support(),
            "available": True
        }
