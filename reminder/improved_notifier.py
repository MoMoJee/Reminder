"""
改进的Windows通知器
专门解决win10toast库的问题和WPARAM错误
"""

import subprocess
import time
from typing import Optional, Dict, Any
from datetime import datetime

from .models import Reminder, NotificationResult, NotificationLevel
from logger import logger

class ImprovedWindowsNotifier:
    """
    改进的Windows通知器
    避免win10toast的pkg_resources警告和WPARAM错误
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = self._load_config(config)
        self.notification_method = self._detect_best_method()
        logger.info(f"通知器初始化完成，使用方法: {self.notification_method}")

    def _load_config(self, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """加载通知配置"""
        if config:
            return config
        
        # 从配置文件加载
        try:
            from .config_manager import get_config_manager
            config_manager = get_config_manager()
            notif_config = config_manager.notifications
            
            return {
                'win11_integration': notif_config.win11_integration,
                'windows_toast_enabled': notif_config.windows_toast_enabled,
                'powershell_fallback': notif_config.powershell_fallback,
                'persistent_critical': notif_config.persistent_critical,
                'duration_by_priority': notif_config.duration_by_priority,
                'win11_features': notif_config.win11_features
            }
        except Exception as e:
            logger.warning(f"加载通知配置失败，使用默认配置: {e}")
            return {
                'win11_integration': True,
                'windows_toast_enabled': False,
                'powershell_fallback': True,
                'persistent_critical': True,
                'duration_by_priority': {
                    'CRITICAL': 30,
                    'HIGH': 20,
                    'NORMAL': 10,
                    'LOW': 8,
                    'DEBUG': 5
                },
                'win11_features': {
                    'quick_actions': True,
                    'adaptive_layout': True,
                    'focus_assist_aware': True,
                    'notification_sounds': True
                }
            }

    def _detect_best_method(self) -> str:
        """检测最佳通知方法"""
        # 检查配置是否禁用了某些方法
        if not self.config.get('windows_toast_enabled', False):
            # 如果明确禁用了Toast，跳过检查
            if self.config.get('powershell_fallback', True) and self._check_powershell_support():
                return "powershell"
            return "console"
        
        # 1. 检查是否可以使用Windows 10/11的原生Toast通知
        if self.config.get('win11_integration', True) and self._check_native_toast_support():
            return "native_toast"
        
        # 2. 检查PowerShell可用性
        if self.config.get('powershell_fallback', True) and self._check_powershell_support():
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

    def _is_silent_notification(self, reminder: Reminder) -> bool:
        """检测是否为静默通知"""
        # 检查多个静默通知的标识
        return (
            (reminder.id and "_silent" in reminder.id) or  # ID包含_silent后缀
            (reminder.title and "🔇" in reminder.title) or  # 标题包含静默图标
            (reminder.content and "[静默通知]" in reminder.content) or  # 内容包含静默标识
            ("静默通知" in reminder.tags)  # 标签包含静默标识
            # 注意：不再检查 custom_sound is None，因为这是默认值
        )

    def send_notification(self, reminder: Reminder) -> NotificationResult:
        """发送通知"""
        try:
            title = reminder.title or "提醒"
            message = reminder.content or "您有一个提醒"
            
            # 检测是否为静默通知
            is_silent = self._is_silent_notification(reminder)
            
            # 添加时间戳到标题，提高可见性
            timestamp = datetime.now().strftime("%H:%M")
            enhanced_title = f"🔔 {title} ({timestamp})"
            
            # 添加提示信息到消息
            enhanced_message = f"{message}\n\n💡 提示：如果您看到这个通知，请点击确认收到"
            
            success = False
            method_used = self.notification_method
            
            # 根据优先级选择增强策略，但静默通知不播放声音
            if not is_silent and reminder.priority in [NotificationLevel.CRITICAL, NotificationLevel.HIGH]:
                # 高优先级：先播放声音
                self._play_notification_sound(reminder.priority)
                time.sleep(0.5)
            
            if self.notification_method == "native_toast":
                success = self._send_native_toast(enhanced_title, enhanced_message, reminder.priority, is_silent)
            elif self.notification_method == "powershell":
                success = self._send_powershell_balloon(enhanced_title, enhanced_message, reminder.priority, is_silent)
            else:
                success = self._send_console_notification(enhanced_title, enhanced_message, reminder.priority, is_silent)
            
            # 如果主方法失败，尝试备选方案
            if not success and self.notification_method != "console":
                logger.warning(f"{method_used} 通知失败，尝试控制台通知")
                success = self._send_console_notification(enhanced_title, enhanced_message, reminder.priority, is_silent)
                method_used = "console"
                
                # 如果是高优先级且非静默，额外尝试系统对话框
                if not is_silent and reminder.priority in [NotificationLevel.CRITICAL, NotificationLevel.HIGH]:
                    try:
                        self._send_fallback_dialog(title, message)
                    except:
                        pass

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

    def _send_native_toast(self, title: str, message: str, priority: NotificationLevel, is_silent: bool = False) -> bool:
        """使用Windows原生Toast通知（Windows 10+）"""
        try:
            # 清理和转义字符串
            safe_title = str(title).replace('"', '""')[:100]
            safe_message = str(message).replace('"', '""')[:300]
            
            # 根据优先级设置Toast属性
            duration = "long" if priority in [NotificationLevel.CRITICAL, NotificationLevel.HIGH] else "short"
            scenario = "alarm" if priority == NotificationLevel.CRITICAL else "default"
            
            # 🆕 静默通知不播放声音
            if is_silent:
                audio_src = "silent"  # 静默模式
            else:
                audio_src = "ms-winsoundevent:Notification.Looping.Alarm" if priority == NotificationLevel.CRITICAL else "ms-winsoundevent:Notification.Default"
            
            # 🆕 根据静默模式生成音频标签
            if is_silent:
                audio_tag = '<audio silent="true"/>'  # 静默模式：明确禁用声音
            else:
                audio_tag = f'<audio src="{audio_src}" loop="false"/>'  # 正常模式：播放声音
            
            # 创建增强的PowerShell脚本
            ps_script = f'''
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null

$template = @"
<toast duration="{duration}" scenario="{scenario}" activationType="background">
    <visual>
        <binding template="ToastGeneric">
            <text hint-maxLines="1">{safe_title}</text>
            <text hint-maxLines="4" hint-wrap="true">{safe_message}</text>
        </binding>
    </visual>
    {audio_tag}
    <actions>
        <action content="确定" arguments="ok" activationType="background"/>
        <action content="关闭" arguments="dismiss" activationType="background"/>
    </actions>
</toast>
"@

try {{
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($template)
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    
    # 设置通知属性以确保可见性
    $toast.Priority = [Windows.UI.Notifications.ToastNotificationPriority]::High
    $toast.SuppressPopup = $false
    
    # 使用简单的自定义AppId，配合background activation避免启动应用
    $appId = "智能提醒器.ReminderApp"
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId)
    $notifier.Show($toast)
    
    Write-Output "SUCCESS"
}} catch {{
    Write-Output "ERROR: $($_.Exception.Message)"
    exit 1
}}
'''

            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW
            )

            success = result.returncode == 0 and "SUCCESS" in result.stdout
            
            if not success:
                logger.debug(f"Toast通知详细信息 - 返回码: {result.returncode}")
                logger.debug(f"Toast通知输出: {result.stdout}")
                logger.debug(f"Toast通知错误: {result.stderr}")

            return success

        except Exception as e:
            logger.error(f"原生Toast通知失败: {e}")
            return False

    def _send_powershell_balloon(self, title: str, message: str, priority: NotificationLevel, is_silent: bool = False) -> bool:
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

    def _send_console_notification(self, title: str, message: str, priority: NotificationLevel, is_silent: bool = False) -> bool:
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
            
            # 🆕 静默模式下不播放系统声音
            if not is_silent:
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

    def _play_notification_sound(self, priority: NotificationLevel):
        """播放通知声音"""
        try:
            import winsound
            
            if priority == NotificationLevel.CRITICAL:
                # 播放错误音
                winsound.MessageBeep(winsound.MB_ICONHAND)
            elif priority == NotificationLevel.HIGH:
                # 播放警告音
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            else:
                # 播放信息音
                winsound.MessageBeep(winsound.MB_OK)
                
        except Exception as e:
            logger.debug(f"声音播放失败: {e}")

    def _send_fallback_dialog(self, title: str, message: str):
        """发送后备对话框"""
        try:
            safe_title = str(title).replace('"', '""')[:100]
            safe_message = str(message).replace('"', '""')[:300]
            
            ps_script = f'''
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.MessageBox]::Show(
    "{safe_message}",
    "📢 {safe_title}",
    [System.Windows.Forms.MessageBoxButtons]::OK,
    [System.Windows.Forms.MessageBoxIcon]::Information
)
'''
            subprocess.run(
                ["powershell.exe", "-NoProfile", "-Command", ps_script],
                capture_output=True,
                timeout=30,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
        except Exception as e:
            logger.debug(f"后备对话框失败: {e}")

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
