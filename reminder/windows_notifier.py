import logging
import subprocess
import sys
import os
from typing import Optional
from datetime import datetime

# 尝试导入Windows Toast通知库，但添加更好的错误处理
HAS_WIN10TOAST = False
TOAST_IMPORT_ERROR = None
ToastNotifier = None

try:
    # 临时屏蔽 pkg_resources 警告
    import warnings
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=UserWarning, module="win10toast")
        from win10toast import ToastNotifier
    HAS_WIN10TOAST = True
except ImportError as e:
    TOAST_IMPORT_ERROR = str(e)
    logging.warning(f"win10toast 库未安装，将使用PowerShell备选方案: {e}")
except Exception as e:
    TOAST_IMPORT_ERROR = str(e)
    logging.warning(f"win10toast 导入异常，将使用PowerShell备选方案: {e}")

from .models import Reminder, NotificationResult, NotificationLevel

from logger import logger

class WindowsNotifier:
    """Windows 通知器"""

    def __init__(self):
        self.toast_notifier = None
        self.use_powershell_fallback = True  # 默认使用PowerShell，更稳定
        
        if HAS_WIN10TOAST:
            try:
                # 只有在明确要求时才使用win10toast
                enable_toast = os.environ.get('REMINDER_USE_WIN10TOAST', 'false').lower() == 'true'
                if enable_toast:
                    self.toast_notifier = ToastNotifier()
                    self.use_powershell_fallback = False
                    logger.info("Windows Toast 通知初始化成功")
                else:
                    logger.info("使用PowerShell通知方案（推荐）")
            except Exception as e:
                logger.warning(f"Toast 通知初始化失败，使用PowerShell方案: {e}")
                self.toast_notifier = None
                self.use_powershell_fallback = True
        else:
            logger.info(f"win10toast不可用，使用PowerShell方案: {TOAST_IMPORT_ERROR or '未安装'}")

    def send_notification(self, reminder: Reminder) -> NotificationResult:
        """发送通知"""
        try:
            # 构建通知内容
            title = reminder.title or "提醒"
            message = reminder.content or "您有一个提醒"

            # 根据优先级设置图标和持续时间
            duration = self._get_duration_by_priority(reminder.priority)
            icon_path = self._get_icon_by_priority(reminder.priority)

            # 尝试使用 Toast 通知
            if self.toast_notifier:
                success = self._send_toast_notification(title, message, duration, icon_path)
                if success:
                    logger.info(f"Toast 通知发送成功: {reminder.id}")
                    return NotificationResult(success=True)

            # 备选方案：使用 PowerShell
            success = self._send_powershell_notification(title, message, reminder.priority)
            if success:
                logger.info(f"PowerShell 通知发送成功: {reminder.id}")
                return NotificationResult(success=True)
            else:
                error_msg = "所有通知方法都失败了"
                logger.error(f"通知发送失败: {reminder.id} - {error_msg}")
                return NotificationResult(success=False, error_message=error_msg)

        except Exception as e:
            error_msg = f"发送通知时发生异常: {str(e)}"
            logger.error(f"通知发送异常: {reminder.id} - {error_msg}")
            return NotificationResult(success=False, error_message=error_msg)

    def _send_toast_notification(self, title: str, message: str, 
                               duration: int, icon_path: Optional[str] = None) -> bool:
        """发送 Toast 通知"""
        try:
            self.toast_notifier.show_toast(
                title=title,
                msg=message,
                duration=duration,
                icon_path=icon_path,
                threaded=True  # 非阻塞
            )
            return True
        except Exception as e:
            logger.error(f"Toast 通知发送失败: {e}")
            return False

    def _send_powershell_notification(self, title: str, message: str, 
                                    priority: NotificationLevel) -> bool:
        """使用 PowerShell 发送通知"""
        try:
            # 构建 PowerShell 命令
            # 使用 Windows 内置的通知功能
            ps_script = f'''
Add-Type -AssemblyName System.Windows.Forms
$notify = New-Object System.Windows.Forms.NotifyIcon
$notify.Icon = [System.Drawing.SystemIcons]::Information
$notify.BalloonTipTitle = "{title}"
$notify.BalloonTipText = "{message}"
$notify.BalloonTipIcon = "Info"
$notify.Visible = $true
$notify.ShowBalloonTip(10000)
Start-Sleep -Seconds 1
$notify.Dispose()
'''

            # 执行 PowerShell 脚本
            result = subprocess.run(
                ["powershell", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=15,
                creationflags=subprocess.CREATE_NO_WINDOW  # 隐藏窗口
            )

            if result.returncode == 0:
                return True
            else:
                logger.error(f"PowerShell 通知失败: {result.stderr}")
                return False

        except subprocess.TimeoutExpired:
            logger.error("PowerShell 通知超时")
            return False
        except Exception as e:
            logger.error(f"PowerShell 通知异常: {e}")
            return False

    def _get_duration_by_priority(self, priority: NotificationLevel) -> int:
        """根据优先级获取通知持续时间（秒）"""
        duration_map = {
            NotificationLevel.CRITICAL: 30,
            NotificationLevel.HIGH: 20,
            NotificationLevel.NORMAL: 10,
            NotificationLevel.LOW: 8,
            NotificationLevel.DEBUG: 5
        }
        return duration_map.get(priority, 10)

    def _get_icon_by_priority(self, priority: NotificationLevel) -> Optional[str]:
        """根据优先级获取图标路径"""
        # 暂时返回None，后续可以添加自定义图标
        return None

    def test_notification(self) -> bool:
        """测试通知功能"""
        test_reminder = Reminder(
            title="测试通知",
            content="这是一个测试通知，用于验证通知系统是否正常工作",
            priority=NotificationLevel.NORMAL
        )
        result = self.send_notification(test_reminder)
        return result.success
