"""
智能提醒器 - Windows 11 增强版本
支持iCal RRULE重复规则、Windows 11原生通知、智能静默时段
"""

from .models import (
    Reminder, NotificationLevel, ReminderStatus, MissPolicy, QuietBehavior,
    RRuleComplexity, TimeZoneHandling, QuietHoursPeriod, RRuleInfo,
    PreAlert, SnoozeInfo, NotificationAction
)
from .database import ReminderDatabase
from .improved_notifier import ImprovedWindowsNotifier as WindowsNotifier
from .scheduler import SchedulerEngine
from .cli import ReminderCLI
from .timezone_utils import TimeZoneUtils
from .quiet_hours import QuietHoursManager

# 新增模块 - 如果导入失败则设为None
try:
    from .rrule_parser import RRuleParser, RRuleBuilder
except ImportError:
    RRuleParser = None
    RRuleBuilder = None

try:
    from .quiet_hours import QuietHoursManager
except ImportError:
    QuietHoursManager = None

try:
    from .notification_filter import NotificationLevelFilter, FilteredBehavior
except ImportError:
    NotificationLevelFilter = None
    FilteredBehavior = None

try:
    from .win11_notifier import Windows11Notifier
except ImportError:
    Windows11Notifier = None

try:
    from .webhook_notifier import WebhookNotifier
    from .webhook_sync_manager import WebhookSyncManager
except ImportError:
    WebhookNotifier = None
    WebhookSyncManager = None

__version__ = "2.0.0"
__author__ = "Assistant"
__description__ = "智能提醒器 - M2 增强版本 (Windows 11 + iCal RRULE)"

__all__ = [
    # 核心类
    'Reminder',
    'ReminderDatabase',
    'SchedulerEngine', 
    'ReminderCLI',
    'WindowsNotifier',
    'TimeZoneUtils',
    'QuietHoursManager',
    
    # 新增模块
    'RRuleParser',
    'RRuleBuilder', 
    'NotificationLevelFilter',
    'FilteredBehavior',
    'Windows11Notifier',
    'WebhookNotifier',
    'WebhookSyncManager',

    # 通知器
    'WindowsNotifier',
    'Windows11Notifier',

    # 工具类
    'TimeZoneUtils',

    # 枚举和数据类
    'NotificationLevel', 
    'ReminderStatus',
    'MissPolicy',
    'QuietBehavior',
    'RRuleComplexity',
    'TimeZoneHandling',

    # 数据模型
    'QuietHoursPeriod',
    'RRuleInfo',
    'PreAlert',
    'SnoozeInfo', 
    'NotificationAction',

    # 功能模块
    'RRuleParser',
    'RRuleBuilder', 
    'QuietHoursManager',
]
