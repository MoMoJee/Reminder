import asyncio
import json
import subprocess
import time
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from pathlib import Path

try:
    import winrt.windows.ui.notifications as notifications
    import winrt.windows.data.xml.dom as dom
    WINRT_AVAILABLE = True
except ImportError:
    WINRT_AVAILABLE = False

from .models import Reminder, NotificationLevel, NotificationResult
from logger import logger

class Windows11Notifier:
    """Windows 11 原生通知器"""

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.app_id = "智能提醒器.ReminderApp"
        self.winrt_available = WINRT_AVAILABLE

        # 通知管理器
        self.toast_notifier = None
        if self.winrt_available:
            try:
                self.toast_notifier = notifications.ToastNotificationManager.create_toast_notifier(self.app_id)
                logger.info("Windows 11 WinRT 通知初始化成功")
            except Exception as e:
                logger.warning(f"WinRT 通知初始化失败，将使用PowerShell备选方案: {e}")
                self.winrt_available = False

        # 通知模板配置
        self.notification_templates = self._load_templates()

        # 活跃通知追踪
        self.active_notifications: Dict[str, Any] = {}

    def _load_templates(self) -> Dict[str, str]:
        """加载通知模板"""
        return {
            "basic": """
<toast duration="short">
    <visual>
        <binding template="ToastGeneric">
            <text id="1">{title}</text>
            <text id="2">{content}</text>
        </binding>
    </visual>
    <actions>
        <action content="延后5分钟" arguments="snooze:5" activationType="background"/>
        <action content="完成" arguments="complete" activationType="background"/>
        <action content="查看详情" arguments="view" activationType="foreground"/>
    </actions>
    <audio src="ms-winsoundevent:Notification.Reminder" loop="false"/>
</toast>
            """.strip(),

            "critical": """
<toast duration="long" scenario="alarm">
    <visual>
        <binding template="ToastGeneric">
            <text id="1">🚨 {title}</text>
            <text id="2">{content}</text>
            <text id="3">重要提醒 - 立即处理</text>
        </binding>
    </visual>
    <actions>
        <action content="延后10分钟" arguments="snooze:10" activationType="background"/>
        <action content="延后30分钟" arguments="snooze:30" activationType="background"/>
        <action content="完成" arguments="complete" activationType="background"/>
    </actions>
    <audio src="ms-winsoundevent:Notification.IM" loop="true"/>
</toast>
            """.strip(),

            "grouped": """
<toast duration="short">
    <visual>
        <binding template="ToastGeneric">
            <text id="1">{group_title}</text>
            <text id="2">{summary}</text>
            <group>
                {items}
            </group>
        </binding>
    </visual>
    <actions>
        <action content="查看全部" arguments="view_all" activationType="foreground"/>
        <action content="全部完成" arguments="complete_all" activationType="background"/>
    </actions>
    <audio src="ms-winsoundevent:Notification.Default" loop="false"/>
</toast>
            """.strip()
        }

    def send_notification(self, reminder: Reminder) -> NotificationResult:
        """发送通知"""
        try:
            logger.info(f"发送通知: {reminder.title} (优先级: {reminder.priority.name})")

            # 检查专注助手状态
            if self._is_focus_assist_active() and not reminder.can_break_quiet_hours(NotificationLevel.HIGH):
                logger.info(f"专注助手活跃，跳过通知: {reminder.id}")
                return NotificationResult(success=False, error_message="专注助手活跃")

            # 选择通知模板
            template_name = "critical" if reminder.priority == NotificationLevel.CRITICAL else "basic"

            # 使用WinRT API发送
            if self.winrt_available:
                success = self._send_winrt_notification(reminder, template_name)
            else:
                success = self._send_powershell_notification(reminder)

            if success:
                # 记录活跃通知
                self.active_notifications[reminder.id] = {
                    'reminder_id': reminder.id,
                    'sent_at': datetime.now(timezone.utc),
                    'template': template_name
                }

                logger.info(f"通知发送成功: {reminder.id}")
                return NotificationResult(success=True)
            else:
                logger.error(f"通知发送失败: {reminder.id}")
                return NotificationResult(success=False, error_message="发送失败")

        except Exception as e:
            logger.exception(f"通知发送异常: {reminder.id} - {e}")
            return NotificationResult(success=False, error_message=str(e))

    def _send_winrt_notification(self, reminder: Reminder, template_name: str) -> bool:
        """使用WinRT API发送通知"""
        try:
            # 获取模板并填充数据
            template_xml = self.notification_templates[template_name].format(
                title=reminder.title,
                content=reminder.content or "点击查看详情",
            )

            # 创建XML文档
            xml_doc = dom.XmlDocument()
            xml_doc.load_xml(template_xml)

            # 创建通知
            toast = notifications.ToastNotification(xml_doc)

            # 设置标签和分组
            if reminder.notification_group:
                toast.group = reminder.notification_group
            toast.tag = reminder.id

            # 发送通知
            self.toast_notifier.show(toast)

            return True

        except Exception as e:
            logger.error(f"WinRT通知发送失败: {e}")
            return False

    def _send_powershell_notification(self, reminder: Reminder) -> bool:
        """使用PowerShell备选方案发送通知"""
        try:
            # 构建PowerShell命令
            ps_script = f"""
            $title = "{reminder.title}"
            $message = "{reminder.content or '点击查看详情'}"

            [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
            [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null

            $template = @"
            <toast>
                <visual>
                    <binding template="ToastGeneric">
                        <text>$title</text>
                        <text>$message</text>
                    </binding>
                </visual>
            </toast>
"@

            $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
            $xml.LoadXml($template)
            $toast = New-Object Windows.UI.Notifications.ToastNotification $xml
            [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("{self.app_id}").Show($toast)
            """

            # 执行PowerShell命令
            result = subprocess.run(
                ["powershell", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=10
            )

            return result.returncode == 0

        except Exception as e:
            logger.error(f"PowerShell通知发送失败: {e}")
            return False

    def send_batch_summary(self, reminders: List[Reminder], group_title: str = "错过的提醒") -> NotificationResult:
        """发送批量汇总通知"""
        try:
            if not reminders:
                return NotificationResult(success=False, error_message="无提醒需要汇总")

            # 构建汇总信息
            summary = f"您有 {len(reminders)} 个错过的提醒"
            items_xml = ""

            for reminder in reminders[:5]:  # 最多显示5个
                items_xml += f"""
                <subgroup>
                    <text hint-style="base">{reminder.title}</text>
                    <text hint-style="captionSubtle">{reminder.priority.name}</text>
                </subgroup>
                """

            if len(reminders) > 5:
                items_xml += f"""
                <subgroup>
                    <text hint-style="captionSubtle">还有 {len(reminders) - 5} 个提醒...</text>
                </subgroup>
                """

            # 使用分组模板
            template_xml = self.notification_templates["grouped"].format(
                group_title=group_title,
                summary=summary,
                items=items_xml
            )

            if self.winrt_available:
                xml_doc = dom.XmlDocument()
                xml_doc.load_xml(template_xml)
                toast = notifications.ToastNotification(xml_doc)
                toast.group = "missed_reminders"
                toast.tag = f"batch_{int(time.time())}"
                self.toast_notifier.show(toast)
                return NotificationResult(success=True)
            else:
                # PowerShell备选方案简化版
                ps_script = f"""
                $title = "{group_title}"
                $message = "{summary}"
                [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
                [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
                $template = '<toast><visual><binding template="ToastGeneric"><text>$title</text><text>$message</text></binding></visual></toast>'
                $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
                $xml.LoadXml($template)
                $toast = New-Object Windows.UI.Notifications.ToastNotification $xml
                [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("{self.app_id}").Show($toast)
                """

                result = subprocess.run(["powershell", "-Command", ps_script], capture_output=True, timeout=10)
                return NotificationResult(success=result.returncode == 0)

        except Exception as e:
            logger.exception(f"批量汇总通知发送失败: {e}")
            return NotificationResult(success=False, error_message=str(e))

    def dismiss_notification(self, reminder_id: str) -> bool:
        """撤销通知"""
        try:
            if self.winrt_available and self.toast_notifier:
                # 使用标签撤销通知
                history = notifications.ToastNotificationManager.history
                history.remove_group_tag(reminder_id, "reminders", self.app_id)

            # 从活跃通知中移除
            if reminder_id in self.active_notifications:
                del self.active_notifications[reminder_id]

            logger.debug(f"通知已撤销: {reminder_id}")
            return True

        except Exception as e:
            logger.error(f"撤销通知失败: {reminder_id} - {e}")
            return False

    def _is_focus_assist_active(self) -> bool:
        """检测专注助手是否活跃"""
        try:
            # 使用注册表检查专注助手状态
            import winreg

            key_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\QuietHours"
            try:
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path)
                profile_value = winreg.QueryValueEx(key, "Profile")[0]
                winreg.CloseKey(key)

                # Profile值: 0=关闭, 1=仅优先级, 2=仅闹钟, 3=关闭
                return profile_value in [1, 2]

            except (FileNotFoundError, OSError):
                return False

        except Exception as e:
            logger.debug(f"检测专注助手状态失败: {e}")
            return False

    def get_notification_capabilities(self) -> Dict[str, bool]:
        """获取通知能力信息"""
        return {
            "winrt_available": self.winrt_available,
            "quick_actions": self.winrt_available,
            "grouping": self.winrt_available,
            "persistent": self.winrt_available,
            "focus_assist_detection": True,
            "custom_sounds": self.winrt_available
        }

    def test_notification(self) -> bool:
        """测试通知功能"""
        from .models import Reminder, NotificationLevel

        test_reminder = Reminder(
            title="通知测试",
            content="这是一个测试通知，验证Windows 11通知功能是否正常工作。",
            priority=NotificationLevel.NORMAL
        )

        result = self.send_notification(test_reminder)
        return result.success
