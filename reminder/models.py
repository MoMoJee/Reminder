from dataclasses import dataclass, field
from datetime import datetime, timedelta, time as datetime_time
from enum import Enum, IntEnum
from typing import Optional, List, Dict, Any
import uuid

# 导入logger和时区工具
from logger import logger
from .timezone_utils import TimeZoneUtils

class NotificationLevel(IntEnum):
    """通知等级，数字越小优先级越高"""
    CRITICAL = 1
    HIGH = 2
    NORMAL = 3
    LOW = 4
    DEBUG = 5

class ReminderStatus(Enum):
    """提醒状态"""
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    EXPIRED = "expired"
    DELETED = "deleted"
    SNOOZED = "snoozed"  # 新增：已延后状态

class MissPolicy(Enum):
    """错过提醒的处理策略"""
    IGNORE = "ignore"                    # 完全忽略错过的提醒
    IMMEDIATE = "immediate"              # 启动时立即补发所有错过的
    LATEST_ONLY = "latest_only"          # 只补发每个提醒的最新错过实例
    BATCH_SUMMARY = "batch_summary"      # 合并为一个汇总通知
    DEFER_NEXT = "defer_next"           # 错过的合并到下一次正常触发

class QuietBehavior(Enum):
    """静默时段行为"""
    DEFER_TO_NEXT_ACTIVE = "defer_to_next_active"  # 延后到下一个活跃时段
    FORCE_IF_CRITICAL = "force_if_critical"        # 仅CRITICAL级别强制显示
    IGNORE = "ignore"                              # 完全忽略

class RRuleFrequency(Enum):
    """RRULE频率类型"""
    DAILY = "DAILY"
    WEEKLY = "WEEKLY" 
    MONTHLY = "MONTHLY"
    YEARLY = "YEARLY"

class RRuleComplexity(IntEnum):
    """RRULE 复杂度评级"""
    SIMPLE = 1      # 基础重复：每天、每周
    MODERATE = 3    # 中等复杂：每月特定日期、工作日
    COMPLEX = 5     # 复杂：多条件组合
    VERY_COMPLEX = 8  # 非常复杂：多个BYXXX规则
    EXTREME = 10    # 极端复杂：可能导致性能问题

class TimeZoneHandling(Enum):
    """时区处理方式"""
    LOCAL = "local"                    # 本地时区
    UTC = "utc"                       # UTC时间
    SPECIFIC = "specific"             # 指定时区
    FLOATING = "floating"             # 浮动时间（不考虑时区）

class SystemEventType(Enum):
    """系统事件类型"""
    SLEEP = "sleep"
    WAKE = "wake"
    TIMEZONE_CHANGE = "timezone_change"
    DST_TRANSITION = "dst_transition"
    FOCUS_ASSIST_ON = "focus_assist_on"
    FOCUS_ASSIST_OFF = "focus_assist_off"
    BATTERY_SAVER_ON = "battery_saver_on"
    BATTERY_SAVER_OFF = "battery_saver_off"

@dataclass
class QuietHoursPeriod:
    """静默时段配置"""
    name: str
    start_time: datetime_time
    end_time: datetime_time  
    level_threshold: NotificationLevel = NotificationLevel.HIGH
    behavior: QuietBehavior = QuietBehavior.DEFER_TO_NEXT_ACTIVE
    days_of_week: Optional[List[int]] = None  # 0=周一, 6=周日, None=所有天

    def is_in_quiet_hours(self, check_time: datetime) -> bool:
        """检查指定时间是否在静默时段内"""
        # 检查星期几
        if self.days_of_week is not None:
            if check_time.weekday() not in self.days_of_week:
                return False

        current_time = check_time.time()

        # 处理跨午夜的时间段
        if self.start_time <= self.end_time:
            # 同一天内：09:00-17:00
            return self.start_time <= current_time <= self.end_time
        else:
            # 跨午夜：22:00-07:00
            return current_time >= self.start_time or current_time <= self.end_time

@dataclass
class RRuleInfo:
    """RRULE 信息和元数据"""
    rule_string: str                           # 原始RRULE字符串
    complexity: RRuleComplexity               # 复杂度评级
    estimated_occurrences: Optional[int] = None  # 预估重复次数
    next_occurrences_cache: List[datetime] = field(default_factory=list)  # 缓存的未来触发时间
    cache_expires_at: Optional[datetime] = None   # 缓存过期时间
    parse_errors: List[str] = field(default_factory=list)  # 解析错误信息

    def is_cache_valid(self) -> bool:
        """检查缓存是否有效"""
        return (self.cache_expires_at is not None and 
                TimeZoneUtils.now_utc() < self.cache_expires_at and
                len(self.next_occurrences_cache) > 0)

@dataclass
class PreAlert:
    """提前提醒配置"""
    offset: timedelta                 # 提前时间
    level: NotificationLevel         # 提醒等级（可与主提醒不同）
    message_template: Optional[str] = None  # 消息模板，None使用默认
    triggered: bool = False          # 是否已触发
    triggered_at: Optional[datetime] = None  # 触发时间

    def get_trigger_time(self, main_trigger: datetime) -> datetime:
        """获取提前提醒的触发时间"""
        return main_trigger - self.offset

@dataclass
class SnoozeInfo:
    """延后信息"""
    snoozed_at: datetime             # 延后时间
    snooze_until: datetime           # 延后到什么时候
    snooze_count: int = 0           # 延后次数
    original_trigger: Optional[datetime] = None  # 原始触发时间

    def is_snooze_expired(self, current_time: Optional[datetime] = None) -> bool:
        """检查延后是否已过期"""
        if current_time is None:
            current_time = TimeZoneUtils.now_utc()
        return current_time >= self.snooze_until

@dataclass
class NotificationAction:
    """通知快速操作"""
    action_id: str                   # 操作ID
    label: str                      # 显示文本
    action_type: str                # 操作类型：snooze, complete, view_details
    parameters: Dict[str, Any] = field(default_factory=dict)  # 操作参数

@dataclass
class Reminder:
    """提醒数据模型 - M2 增强版"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    title: str = ""
    content: str = ""
    tags: List[str] = field(default_factory=list)
    priority: NotificationLevel = NotificationLevel.NORMAL

    # 时间配置
    trigger_at: Optional[datetime] = None         # 固定时间触发
    duration: Optional[timedelta] = None          # 倒计时时长
    countdown_start: Optional[datetime] = None    # 倒计时开始时间

    # RRULE 重复规则支持
    rrule: Optional[str] = None                   # iCal RRULE字符串
    rrule_info: Optional[RRuleInfo] = None        # RRULE元数据和缓存

    # 时区处理
    timezone_handling: TimeZoneHandling = TimeZoneHandling.LOCAL
    specific_timezone: Optional[str] = None       # 当timezone_handling=SPECIFIC时使用

    # 提前提醒 - M2版本完整实现
    pre_alerts: List[PreAlert] = field(default_factory=list)

    # 行为配置
    miss_policy: MissPolicy = MissPolicy.LATEST_ONLY
    quiet_hours_behavior: QuietBehavior = QuietBehavior.DEFER_TO_NEXT_ACTIVE
    max_retries: int = 3

    # 延后状态
    snooze_info: Optional[SnoozeInfo] = None

    # 通知配置
    notification_actions: List[NotificationAction] = field(default_factory=list)
    custom_icon: Optional[str] = None             # 自定义图标路径
    custom_sound: Optional[str] = None            # 自定义声音文件
    persistent_notification: bool = False          # 是否持久化到通知中心

    # 静默时段自定义设置
    custom_quiet_periods: List[QuietHoursPeriod] = field(default_factory=list)
    ignore_global_quiet_hours: bool = False      # 是否忽略全局静默设置

    # 状态
    status: ReminderStatus = ReminderStatus.ACTIVE
    created_at: datetime = field(default_factory=TimeZoneUtils.now_utc)
    updated_at: datetime = field(default_factory=TimeZoneUtils.now_utc)
    last_triggered: Optional[datetime] = None
    next_trigger: Optional[datetime] = None

    # 🆕 通知上下文和显示增强
    notification_context: Optional[Dict[str, Any]] = field(default_factory=dict)  # 通知上下文信息
    original_trigger_time: Optional[datetime] = None       # 原始设定时间（用于显示）
    display_metadata: Optional[Dict[str, Any]] = field(default_factory=dict)     # 显示元数据

    # 🆕 Webhook 同步支持
    metadata: Optional[Dict[str, Any]] = field(default_factory=dict)  # 扩展元数据，包含远程同步信息
    duration_seconds: Optional[int] = None        # 持续时间（秒），用于API兼容性

    # 统计信息
    trigger_count: int = 0                        # 总触发次数
    miss_count: int = 0                          # 错过次数
    snooze_count: int = 0                        # 延后次数

    def __post_init__(self):
        """计算实际触发时间并初始化默认值"""
        # 🆕 初始化新字段的默认值
        if self.notification_context is None:
            self.notification_context = {}
        if self.display_metadata is None:
            self.display_metadata = {}
        if self.metadata is None:
            self.metadata = {}
        
        # 🆕 计算 duration_seconds 用于API兼容性
        if self.duration and self.duration_seconds is None:
            self.duration_seconds = int(self.duration.total_seconds())
        
        # 🆕 保存原始触发时间用于显示
        if self.original_trigger_time is None:
            if self.trigger_at:
                self.original_trigger_time = self.trigger_at
            elif self.duration and self.countdown_start:
                self.original_trigger_time = self.countdown_start + self.duration
            elif self.duration:
                # 倒计时从现在开始
                self.original_trigger_time = TimeZoneUtils.now_utc() + self.duration

        # 统一时区处理
        self._normalize_timezone()
        self._calculate_next_trigger()

        # 初始化默认通知操作
        if not self.notification_actions:
            self._init_default_actions()

    def _normalize_timezone(self):
        """统一时区处理，将所有时间转换为UTC"""
        # 处理trigger_at时间
        if self.trigger_at:
            self.trigger_at = TimeZoneUtils.ensure_utc(self.trigger_at)

        # 处理countdown_start时间
        if self.countdown_start:
            self.countdown_start = TimeZoneUtils.ensure_utc(self.countdown_start)

        # 确保created_at和updated_at有时区信息
        if self.created_at:
            self.created_at = TimeZoneUtils.ensure_utc(self.created_at)
        if self.updated_at:
            self.updated_at = TimeZoneUtils.ensure_utc(self.updated_at)

    def _ensure_utc_timezone(self, dt: datetime) -> datetime:
        """确保datetime对象有正确的UTC时区信息（已弃用，使用TimeZoneUtils.ensure_utc）"""
        return TimeZoneUtils.ensure_utc(dt)

    def _calculate_next_trigger(self):
        """计算下一次触发时间（统一使用UTC时间）"""
        if self.rrule:
            # 使用RRULE计算下次触发时间
            self._calculate_rrule_next_trigger()
        elif self.trigger_at:
            # 固定时间触发
            self.next_trigger = self.trigger_at
        elif self.duration and self.countdown_start:
            # 倒计时（有开始时间）
            self.next_trigger = self.countdown_start + self.duration
        elif self.duration:
            # 倒计时（从现在开始）
            self.countdown_start = TimeZoneUtils.now_utc()
            self.next_trigger = self.countdown_start + self.duration

    def _calculate_rrule_next_trigger(self):
        """使用RRULE计算下次触发时间"""
        # 这个方法的具体实现将在rrule_parser中完成
        if self.rrule_info and self.rrule_info.is_cache_valid():
            # 使用缓存的结果
            cached_triggers = self.rrule_info.next_occurrences_cache
            current_time = TimeZoneUtils.now_utc()

            for trigger_time in cached_triggers:
                if trigger_time > current_time:
                    self.next_trigger = trigger_time
                    break
        # 如果没有缓存或缓存过期，需要重新解析RRULE（将在rrule_parser中实现）

    def _init_default_actions(self):
        """初始化默认通知操作"""
        self.notification_actions = [
            NotificationAction("snooze_5", "延后5分钟", "snooze", {"minutes": 5}),
            NotificationAction("snooze_15", "延后15分钟", "snooze", {"minutes": 15}),
            NotificationAction("complete", "标记完成", "complete", {}),
            NotificationAction("view", "查看详情", "view_details", {}),
        ]

    def is_recurring(self) -> bool:
        """检查是否为重复提醒"""
        return self.rrule is not None

    def can_break_quiet_hours(self, threshold_level: NotificationLevel) -> bool:
        """检查是否可以打破静默时段"""
        return self.priority <= threshold_level

    def get_notification_group(self) -> str:
        """获取通知分组标识"""
        if self.tags:
            return f"tag:{self.tags[0]}"
        return f"priority:{self.priority.name}"

    def is_due(self, current_time: Optional[datetime] = None) -> bool:
        """检查是否到期"""
        if current_time is None:
            current_time = TimeZoneUtils.now_utc()

        # 检查延后状态
        if self.status == ReminderStatus.SNOOZED:
            if self.snooze_info and self.snooze_info.is_snooze_expired(current_time):
                # 延后期结束，恢复活跃状态
                self.status = ReminderStatus.ACTIVE
                self.snooze_info = None
                self.updated_at = current_time
            else:
                return False

        return (self.next_trigger is not None and 
                self.status == ReminderStatus.ACTIVE and
                current_time >= self.next_trigger)

    def snooze(self, snooze_duration: timedelta):
        """延后提醒"""
        current_time = TimeZoneUtils.now_utc()
        self.snooze_info = SnoozeInfo(
            snoozed_at=current_time,
            snooze_until=current_time + snooze_duration,
            snooze_count=self.snooze_count + 1,
            original_trigger=self.next_trigger
        )
        self.status = ReminderStatus.SNOOZED
        self.snooze_count += 1
        self.updated_at = current_time

    def trigger_pre_alerts(self, current_time: Optional[datetime] = None) -> List[PreAlert]:
        """获取应该触发的提前提醒"""
        if current_time is None:
            current_time = TimeZoneUtils.now_utc()

        if not self.next_trigger:
            return []

        due_alerts = []
        for alert in self.pre_alerts:
            if not alert.triggered:
                alert_trigger_time = alert.get_trigger_time(self.next_trigger)
                if current_time >= alert_trigger_time:
                    alert.triggered = True
                    alert.triggered_at = current_time
                    due_alerts.append(alert)

        return due_alerts

    def reset_countdown(self):
        """重置倒计时"""
        if self.duration:
            self.countdown_start = TimeZoneUtils.now_utc()
            self.next_trigger = self.countdown_start + self.duration
            self.updated_at = TimeZoneUtils.now_utc()

        # 重置提前提醒状态
        for alert in self.pre_alerts:
            alert.triggered = False
            alert.triggered_at = None

    def pause(self):
        """暂停提醒"""
        self.status = ReminderStatus.PAUSED
        self.updated_at = TimeZoneUtils.now_utc()

    def resume(self):
        """恢复提醒"""
        if self.status in [ReminderStatus.PAUSED, ReminderStatus.SNOOZED]:
            self.status = ReminderStatus.ACTIVE
            self.snooze_info = None  # 清除延后信息
            self.updated_at = TimeZoneUtils.now_utc()

            # 如果是重复提醒，重新计算下次触发时间
            if self.rrule:
                self._calculate_next_trigger()

    def complete(self):
        """标记为完成"""
        if self.rrule:
            # 重复提醒：计算下次触发时间
            self.trigger_count += 1
            self.last_triggered = TimeZoneUtils.now_utc()
            self._calculate_next_trigger()

            # 重置提前提醒状态
            for alert in self.pre_alerts:
                alert.triggered = False
                alert.triggered_at = None
        else:
            # 非重复提醒：标记为完成
            self.status = ReminderStatus.COMPLETED
            self.trigger_count += 1
            self.last_triggered = TimeZoneUtils.now_utc()

        self.updated_at = TimeZoneUtils.now_utc()

    def mark_missed(self):
        """标记为错过"""
        self.miss_count += 1
        self.updated_at = TimeZoneUtils.now_utc()

        # 根据错过策略处理
        if self.miss_policy == MissPolicy.IGNORE:
            if self.rrule:
                # 重复提醒：计算下次触发时间
                self._calculate_next_trigger()
            else:
                self.status = ReminderStatus.EXPIRED

        elif self.miss_policy == MissPolicy.DEFER_NEXT and self.rrule:
            # 延后到下次正常触发时间
            self._calculate_next_trigger()

    def get_display_time(self, format_str: str = "%Y-%m-%d %H:%M") -> str:
        """获取格式化的显示时间"""
        if self.next_trigger:
            return self.next_trigger.strftime(format_str)
        elif self.countdown_start and self.duration:
            remaining = (self.countdown_start + self.duration) - TimeZoneUtils.now_utc()
            if remaining.total_seconds() > 0:
                hours, remainder = divmod(int(remaining.total_seconds()), 3600)
                minutes, _ = divmod(remainder, 60)
                return f"剩余 {hours}:{minutes:02d}"
            else:
                return "已过期"
        else:
            return "未设置"

    # 🆕 通知上下文管理方法
    def set_notification_context(self, key: str, value: Any):
        """设置通知上下文"""
        if self.notification_context is None:
            self.notification_context = {}
        self.notification_context[key] = value
        self.updated_at = TimeZoneUtils.now_utc()

    def get_notification_context(self, key: str, default: Any = None) -> Any:
        """获取通知上下文"""
        if self.notification_context is None:
            return default
        return self.notification_context.get(key, default)

    def is_from_queue(self) -> bool:
        """检查是否来自队列恢复"""
        return self.get_notification_context('from_queue', False)

    def is_delayed_notification(self) -> bool:
        """检查是否为延迟通知"""
        # 对于重复提醒，不应该基于original_trigger_time来判断延迟
        # 因为original_trigger_time是开始时间，而不是具体的触发时间
        if self.rrule:
            # 重复提醒的延迟应该通过其他机制判断（例如调度器的实际触发时间）
            # 这里暂时返回False，避免误判
            return False
            
        if not self.original_trigger_time or not self.next_trigger:
            return False
        
        # 确保两个时间都是UTC或都是本地时间
        orig_time = self.original_trigger_time
        next_time = self.next_trigger
        
        # 如果一个有时区一个没有，统一转换为无时区的UTC时间
        if orig_time.tzinfo != next_time.tzinfo:
            if orig_time.tzinfo is not None:
                orig_time = orig_time.replace(tzinfo=None)
            if next_time.tzinfo is not None:
                next_time = next_time.replace(tzinfo=None)
        
        # 如果当前触发时间比原始时间晚超过1分钟，认为是延迟
        delay_threshold = timedelta(minutes=1)
        return (next_time - orig_time) > delay_threshold

    def get_delay_info(self) -> Optional[str]:
        """获取延迟信息"""
        if not self.is_delayed_notification():
            return None
        
        if not self.next_trigger or not self.original_trigger_time:
            return None
        
        # 确保时区一致
        orig_time = self.original_trigger_time
        next_time = self.next_trigger
        
        if orig_time.tzinfo != next_time.tzinfo:
            if orig_time.tzinfo is not None:
                orig_time = orig_time.replace(tzinfo=None)
            if next_time.tzinfo is not None:
                next_time = next_time.replace(tzinfo=None)
            
        delay = next_time - orig_time
        if delay.days > 0:
            return f"延迟 {delay.days} 天"
        else:
            hours = int(delay.total_seconds() // 3600)
            minutes = int((delay.total_seconds() % 3600) // 60)
            if hours > 0:
                return f"延迟 {hours}小时{minutes}分钟"
            else:
                return f"延迟 {minutes} 分钟"

    def get_display_trigger_time(self) -> Optional[datetime]:
        """获取用于显示的触发时间（优先使用原始时间）"""
        return self.original_trigger_time or self.next_trigger

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'id': self.id,
            'title': self.title,
            'content': self.content,
            'tags': self.tags,
            'priority': self.priority.name,
            'status': self.status.value,
            'next_trigger': self.next_trigger.isoformat() if self.next_trigger else None,
            'rrule': self.rrule,
            'trigger_count': self.trigger_count,
            'miss_count': self.miss_count,
            'snooze_count': self.snooze_count,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
        }

@dataclass
class NotificationResult:
    """通知结果"""
    success: bool
    error_message: str = ""
    retry_count: int = 0
    timestamp: datetime = field(default_factory=TimeZoneUtils.now_utc)
