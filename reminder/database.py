import sqlite3
import json
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Dict, Any
from contextlib import contextmanager

from .models import (
    Reminder, ReminderStatus, NotificationLevel, MissPolicy, QuietBehavior,
    TimeZoneHandling, RRuleComplexity, PreAlert, SnoozeInfo, NotificationAction,
    RRuleInfo, QuietHoursPeriod
)
from .timezone_utils import TimeZoneUtils

from logger import logger

class ReminderDatabase:
    """提醒数据库管理 - M2增强版"""

    def __init__(self, db_path: str = "reminders.sqlite"):
        self.db_path = db_path
        self.db_version = 2  # 数据库版本
        self._init_database()

    def _init_database(self):
        """初始化数据库表"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # 检查数据库版本并进行迁移
            self._migrate_database(cursor)

            # 创建或更新提醒表 - M2版本
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS reminders_v2 (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    content TEXT DEFAULT '',
                    tags TEXT DEFAULT '[]',  -- JSON array
                    priority INTEGER DEFAULT 3,

                    -- 时间配置
                    trigger_at TEXT,  -- ISO format datetime
                    duration_seconds INTEGER,  -- timedelta in seconds
                    countdown_start TEXT,  -- ISO format datetime

                    -- RRULE 支持
                    rrule TEXT,  -- iCal RRULE字符串
                    rrule_info TEXT,  -- JSON - RRuleInfo对象

                    -- 时区处理
                    timezone_handling TEXT DEFAULT 'LOCAL',  -- TimeZoneHandling枚举
                    specific_timezone TEXT,  -- 特定时区字符串

                    -- 提前提醒 (JSON array of PreAlert objects)
                    pre_alerts TEXT DEFAULT '[]',

                    -- 行为配置
                    miss_policy TEXT DEFAULT 'LATEST_ONLY',
                    quiet_hours_behavior TEXT DEFAULT 'DEFER_TO_NEXT_ACTIVE',
                    max_retries INTEGER DEFAULT 3,

                    -- 延后信息 (JSON - SnoozeInfo对象)
                    snooze_info TEXT,

                    -- 通知配置
                    notification_actions TEXT DEFAULT '[]',  -- JSON array of NotificationAction
                    custom_icon TEXT,
                    custom_sound TEXT,
                    persistent_notification BOOLEAN DEFAULT 0,

                    -- 静默时段配置
                    custom_quiet_periods TEXT DEFAULT '[]',  -- JSON array of QuietHoursPeriod
                    ignore_global_quiet_hours BOOLEAN DEFAULT 0,

                    -- 状态
                    status TEXT DEFAULT 'active',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    last_triggered TEXT,
                    next_trigger TEXT,

                    -- 统计信息
                    trigger_count INTEGER DEFAULT 0,
                    miss_count INTEGER DEFAULT 0,
                    snooze_count INTEGER DEFAULT 0
                )
            ''')

            # 创建通知日志表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS notification_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    reminder_id TEXT NOT NULL,
                    success BOOLEAN NOT NULL,
                    error_message TEXT DEFAULT '',
                    retry_count INTEGER DEFAULT 0,
                    timestamp TEXT NOT NULL,
                    FOREIGN KEY (reminder_id) REFERENCES reminders_v2 (id)
                )
            ''')

            # 创建队列状态表 (用于持久化队列中的提醒)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS queue_states (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    reminder_id TEXT NOT NULL,
                    queue_type TEXT NOT NULL,  -- 队列类型: 'snooze', 'filtered', 'retry'
                    scheduled_time TEXT NOT NULL,  -- 预定触发时间
                    retry_count INTEGER DEFAULT 0,
                    queue_data TEXT,  -- 队列相关的额外数据 (JSON)
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (reminder_id) REFERENCES reminders_v2 (id)
                )
            ''')
            
            # 创建队列状态表的索引
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_queue_states_reminder_id ON queue_states(reminder_id)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_queue_states_type_time ON queue_states(queue_type, scheduled_time)
            ''')

            # 创建索引
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_next_trigger_v2 ON reminders_v2 (next_trigger, status)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_status_v2 ON reminders_v2 (status)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_rrule_v2 ON reminders_v2 (rrule)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_logs_reminder ON notification_logs (reminder_id)')

            # 存储数据库版本
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS db_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            ''')
            cursor.execute('INSERT OR REPLACE INTO db_metadata (key, value) VALUES (?, ?)', 
                         ('version', str(self.db_version)))

            conn.commit()
            logger.info(f"数据库初始化完成: {self.db_path} (版本 {self.db_version})")

    def _migrate_database(self, cursor):
        """数据库迁移逻辑"""
        try:
            # 检查是否存在旧版本表
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reminders'")
            old_table_exists = cursor.fetchone() is not None

            # 检查新版本表
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reminders_v2'")
            new_table_exists = cursor.fetchone() is not None

            if old_table_exists and not new_table_exists:
                logger.info("检测到旧版数据库，开始迁移到V2...")

                # 从旧表迁移数据
                cursor.execute('SELECT * FROM reminders')
                old_reminders = cursor.fetchall()

                # 创建新表（临时，因为主方法会再次创建）
                self._create_v2_table_structure(cursor)

                # 迁移数据
                migrated_count = 0
                for old_row in old_reminders:
                    if self._migrate_reminder_row(cursor, old_row):
                        migrated_count += 1

                logger.info(f"成功迁移 {migrated_count} 个提醒到新版本")

                # 重命名旧表作为备份
                cursor.execute('ALTER TABLE reminders RENAME TO reminders_v1_backup')

        except Exception as e:
            logger.error(f"数据库迁移失败: {e}")
            # 迁移失败时不影响程序启动

    def _create_v2_table_structure(self, cursor):
        """创建V2表结构（用于迁移）"""
        # 这里暂时只创建基本结构，完整结构在主初始化方法中创建
        pass

    def _migrate_reminder_row(self, cursor, old_row) -> bool:
        """迁移单个提醒行"""
        try:
            # 将旧版数据映射到新版结构
            # 注意：这里需要处理字段名的变化

            # 解析旧版pre_alerts（秒数数组）到新版PreAlert对象
            old_pre_alerts = json.loads(old_row[10])  # pre_alerts字段位置
            new_pre_alerts = []
            for seconds in old_pre_alerts:
                if isinstance(seconds, (int, float)):
                    pre_alert = PreAlert(
                        offset=timedelta(seconds=int(seconds)),
                        level=NotificationLevel.NORMAL,
                        triggered=False
                    )
                    new_pre_alerts.append(self._pre_alert_to_dict(pre_alert))

            # 准备新版数据
            new_data = {
                'id': old_row[0],
                'title': old_row[1], 
                'content': old_row[2],
                'tags': old_row[3],
                'priority': old_row[4],
                'trigger_at': old_row[5],
                'duration_seconds': old_row[6],
                'countdown_start': old_row[7],
                'rrule': None,  # 旧版没有RRULE
                'rrule_info': None,
                'timezone_handling': 'LOCAL',  # 默认本地时区
                'specific_timezone': None,
                'pre_alerts': json.dumps(new_pre_alerts),
                'miss_policy': old_row[11].upper(),  # 转换为大写
                'quiet_hours_behavior': old_row[12].upper().replace('DEFER', 'DEFER_TO_NEXT_ACTIVE'),
                'max_retries': old_row[13],
                'snooze_info': None,
                'notification_actions': json.dumps([]),  # 空的默认动作
                'custom_icon': None,
                'custom_sound': None,
                'persistent_notification': 0,
                'custom_quiet_periods': json.dumps([]),
                'ignore_global_quiet_hours': 0,
                'status': old_row[14],
                'created_at': old_row[15],
                'updated_at': old_row[16],
                'last_triggered': old_row[17],
                'next_trigger': old_row[18],
                'trigger_count': 0,
                'miss_count': 0,
                'snooze_count': 0
            }

            # 插入到新表
            columns = ', '.join(new_data.keys())
            placeholders = ', '.join(['?'] * len(new_data))
            cursor.execute(
                f'INSERT INTO reminders_v2 ({columns}) VALUES ({placeholders})', 
                list(new_data.values())
            )

            return True

        except Exception as e:
            logger.error(f"迁移提醒失败: {e}")
            return False

    @contextmanager
    def _get_connection(self):
        """获取数据库连接上下文管理器"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # 使结果可以通过列名访问
        try:
            yield conn
        except Exception as e:
            conn.rollback()
            logger.error(f"数据库操作失败: {e}")
            raise
        finally:
            conn.close()

    def save_reminder(self, reminder: Reminder) -> bool:
        """保存或更新提醒"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()

                # 检查是否已存在
                cursor.execute('SELECT id FROM reminders_v2 WHERE id = ?', (reminder.id,))
                exists = cursor.fetchone() is not None

                # 准备数据
                data = {
                    'id': reminder.id,
                    'title': reminder.title,
                    'content': reminder.content,
                    'tags': json.dumps(reminder.tags),
                    'priority': reminder.priority.value,
                    'trigger_at': reminder.trigger_at.isoformat() if reminder.trigger_at else None,
                    'duration_seconds': int(reminder.duration.total_seconds()) if reminder.duration else None,
                    'countdown_start': reminder.countdown_start.isoformat() if reminder.countdown_start else None,
                    'rrule': reminder.rrule,
                    'rrule_info': json.dumps(self._rrule_info_to_dict(reminder.rrule_info)) if reminder.rrule_info else None,
                    'timezone_handling': reminder.timezone_handling.value,
                    'specific_timezone': reminder.specific_timezone,
                    'pre_alerts': json.dumps([self._pre_alert_to_dict(pa) for pa in reminder.pre_alerts]),
                    'miss_policy': reminder.miss_policy.value,
                    'quiet_hours_behavior': reminder.quiet_hours_behavior.value,
                    'max_retries': reminder.max_retries,
                    'snooze_info': json.dumps(self._snooze_info_to_dict(reminder.snooze_info)) if reminder.snooze_info else None,
                    'notification_actions': json.dumps([self._notification_action_to_dict(na) for na in reminder.notification_actions]),
                    'custom_icon': reminder.custom_icon,
                    'custom_sound': reminder.custom_sound,
                    'persistent_notification': reminder.persistent_notification,
                    'custom_quiet_periods': json.dumps([self._quiet_period_to_dict(qp) for qp in reminder.custom_quiet_periods]),
                    'ignore_global_quiet_hours': reminder.ignore_global_quiet_hours,
                    'status': reminder.status.value,
                    'created_at': reminder.created_at.isoformat(),
                    'updated_at': reminder.updated_at.isoformat(),
                    'last_triggered': reminder.last_triggered.isoformat() if reminder.last_triggered else None,
                    'next_trigger': reminder.next_trigger.isoformat() if reminder.next_trigger else None,
                    'trigger_count': reminder.trigger_count,
                    'miss_count': reminder.miss_count,
                    'snooze_count': reminder.snooze_count
                }

                if exists:
                    # 更新
                    set_clause = ', '.join([f"{k} = ?" for k in data.keys() if k != 'id'])
                    values = [v for k, v in data.items() if k != 'id'] + [reminder.id]
                    cursor.execute(f'UPDATE reminders_v2 SET {set_clause} WHERE id = ?', values)
                    logger.debug(f"更新提醒: {reminder.id}")
                else:
                    # 插入
                    columns = ', '.join(data.keys())
                    placeholders = ', '.join(['?'] * len(data))
                    cursor.execute(f'INSERT INTO reminders_v2 ({columns}) VALUES ({placeholders})', list(data.values()))
                    logger.debug(f"创建提醒: {reminder.id}")

                conn.commit()
                return True

        except Exception as e:
            logger.error(f"保存提醒失败: {reminder.id} - {e}")
            return False

    def get_reminder(self, reminder_id: str) -> Optional[Reminder]:
        """根据ID获取提醒"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM reminders_v2 WHERE id = ?', (reminder_id,))
                row = cursor.fetchone()

                if row:
                    return self._row_to_reminder(row)
                return None

        except Exception as e:
            logger.error(f"获取提醒失败: {reminder_id} - {e}")
            return None

    def get_all_reminders(self, status: Optional[ReminderStatus] = None) -> List[Reminder]:
        """获取所有提醒"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()

                if status:
                    cursor.execute('SELECT * FROM reminders_v2 WHERE status = ? ORDER BY next_trigger', (status.value,))
                else:
                    cursor.execute('SELECT * FROM reminders_v2 ORDER BY next_trigger')

                rows = cursor.fetchall()
                return [self._row_to_reminder(row) for row in rows]

        except Exception as e:
            logger.error(f"获取提醒列表失败: {e}")
            return []

    def get_due_reminders(self, current_time: Optional[datetime] = None) -> List[Reminder]:
        """获取到期的提醒"""
        if current_time is None:
            current_time = TimeZoneUtils.now_utc()

        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM reminders_v2 
                    WHERE status = ? AND next_trigger <= ? AND next_trigger IS NOT NULL
                    ORDER BY next_trigger
                ''', (ReminderStatus.ACTIVE.value, current_time.isoformat()))

                rows = cursor.fetchall()
                return [self._row_to_reminder(row) for row in rows]

        except Exception as e:
            logger.error(f"获取到期提醒失败: {e}")
            return []

    def delete_reminder(self, reminder_id: str) -> bool:
        """删除提醒"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # 先检查提醒是否存在
                cursor.execute('SELECT id FROM reminders_v2 WHERE id = ?', (reminder_id,))
                if not cursor.fetchone():
                    logger.warning(f"尝试删除不存在的提醒: {reminder_id}")
                    return False
                
                # 删除相关记录
                cursor.execute('DELETE FROM reminders_v2 WHERE id = ?', (reminder_id,))
                reminder_deleted = cursor.rowcount > 0
                
                cursor.execute('DELETE FROM notification_logs WHERE reminder_id = ?', (reminder_id,))
                logs_deleted = cursor.rowcount
                
                cursor.execute('DELETE FROM queue_states WHERE reminder_id = ?', (reminder_id,))
                queue_deleted = cursor.rowcount
                
                conn.commit()

                if reminder_deleted:
                    logger.info(f"删除提醒: {reminder_id} (同时删除 {logs_deleted} 条日志, {queue_deleted} 条队列状态)")
                    return True
                else:
                    logger.error(f"删除提醒失败，未影响任何行: {reminder_id}")
                    return False

        except Exception as e:
            logger.error(f"删除提醒异常: {reminder_id} - {e}")
            return False

    def _row_to_reminder(self, row: sqlite3.Row) -> Reminder:
        """将数据库行转换为Reminder对象"""
        # 解析时间字段
        def parse_datetime(dt_str: Optional[str]) -> Optional[datetime]:
            if dt_str:
                dt = datetime.fromisoformat(dt_str)
                # 确保时间有时区信息
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt
            return None

        def parse_required_datetime(dt_str: Optional[str]) -> datetime:
            """解析必需的datetime字段，如果为空则使用当前时间"""
            if dt_str:
                dt = datetime.fromisoformat(dt_str)
                # 确保时间有时区信息
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt
            return TimeZoneUtils.now_utc()

        def parse_timedelta(seconds: Optional[int]) -> Optional[timedelta]:
            return timedelta(seconds=seconds) if seconds is not None else None

        # 解析复杂对象
        try:
            pre_alerts = []
            if row['pre_alerts']:
                pre_alerts_data = json.loads(row['pre_alerts'])
                for pa_dict in pre_alerts_data:
                    pre_alerts.append(self._dict_to_pre_alert(pa_dict))
        except (json.JSONDecodeError, KeyError, TypeError):
            pre_alerts = []

        try:
            notification_actions = []
            if row['notification_actions']:
                actions_data = json.loads(row['notification_actions'])
                for na_dict in actions_data:
                    notification_actions.append(self._dict_to_notification_action(na_dict))
        except (json.JSONDecodeError, KeyError, TypeError):
            notification_actions = []

        try:
            custom_quiet_periods = []
            if row['custom_quiet_periods']:
                periods_data = json.loads(row['custom_quiet_periods'])
                for qp_dict in periods_data:
                    custom_quiet_periods.append(self._dict_to_quiet_period(qp_dict))
        except (json.JSONDecodeError, KeyError, TypeError):
            custom_quiet_periods = []

        # 解析其他可选字段
        rrule_info = None
        if row['rrule_info']:
            try:
                rrule_info = self._dict_to_rrule_info(json.loads(row['rrule_info']))
            except (json.JSONDecodeError, KeyError, TypeError):
                pass

        snooze_info = None
        if row['snooze_info']:
            try:
                snooze_info = self._dict_to_snooze_info(json.loads(row['snooze_info']))
            except (json.JSONDecodeError, KeyError, TypeError):
                pass

        reminder = Reminder(
            id=row['id'],
            title=row['title'],
            content=row['content'],
            tags=json.loads(row['tags']),
            priority=NotificationLevel(row['priority']),
            trigger_at=parse_datetime(row['trigger_at']),
            duration=parse_timedelta(row['duration_seconds']),
            countdown_start=parse_datetime(row['countdown_start']),
            rrule=row['rrule'],
            rrule_info=rrule_info,
            timezone_handling=TimeZoneHandling(row['timezone_handling']),
            specific_timezone=row['specific_timezone'],
            pre_alerts=pre_alerts,
            miss_policy=MissPolicy(row['miss_policy']),
            quiet_hours_behavior=QuietBehavior(row['quiet_hours_behavior']),
            max_retries=row['max_retries'],
            snooze_info=snooze_info,
            notification_actions=notification_actions,
            custom_icon=row['custom_icon'],
            custom_sound=row['custom_sound'],
            persistent_notification=bool(row['persistent_notification']),
            custom_quiet_periods=custom_quiet_periods,
            ignore_global_quiet_hours=bool(row['ignore_global_quiet_hours']),
            status=ReminderStatus(row['status']),
            created_at=parse_required_datetime(row['created_at']),
            updated_at=parse_required_datetime(row['updated_at']),
            last_triggered=parse_datetime(row['last_triggered']),
            next_trigger=parse_datetime(row['next_trigger']),
            trigger_count=row['trigger_count'],
            miss_count=row['miss_count'],
            snooze_count=row['snooze_count']
        )

        return reminder

    # 数据转换辅助方法
    def _pre_alert_to_dict(self, pre_alert: PreAlert) -> dict:
        """将PreAlert转换为字典"""
        return {
            'offset_seconds': int(pre_alert.offset.total_seconds()),
            'level': pre_alert.level.name,
            'message_template': pre_alert.message_template,
            'triggered': pre_alert.triggered,
            'triggered_at': pre_alert.triggered_at.isoformat() if pre_alert.triggered_at else None
        }

    def _dict_to_pre_alert(self, data: dict) -> PreAlert:
        """将字典转换为PreAlert"""
        return PreAlert(
            offset=timedelta(seconds=data.get('offset_seconds', 0)),
            level=NotificationLevel[data.get('level', 'NORMAL')],
            message_template=data.get('message_template'),
            triggered=data.get('triggered', False),
            triggered_at=datetime.fromisoformat(data['triggered_at']) if data.get('triggered_at') else None
        )

    def _notification_action_to_dict(self, action: NotificationAction) -> dict:
        """将NotificationAction转换为字典"""
        return {
            'action_id': action.action_id,
            'label': action.label,
            'action_type': action.action_type,
            'parameters': action.parameters
        }

    def _dict_to_notification_action(self, data: dict) -> NotificationAction:
        """将字典转换为NotificationAction"""
        return NotificationAction(
            action_id=data.get('action_id', ''),
            label=data.get('label', ''),
            action_type=data.get('action_type', 'view_details'),
            parameters=data.get('parameters', {})
        )

    def _quiet_period_to_dict(self, period: QuietHoursPeriod) -> dict:
        """将QuietHoursPeriod转换为字典"""
        return {
            'name': period.name,
            'start_time': period.start_time.isoformat(),
            'end_time': period.end_time.isoformat(),
            'level_threshold': period.level_threshold.name,
            'behavior': period.behavior.value,
            'days_of_week': period.days_of_week
        }

    def _dict_to_quiet_period(self, data: dict) -> QuietHoursPeriod:
        """将字典转换为QuietHoursPeriod"""
        from datetime import time as datetime_time
        return QuietHoursPeriod(
            name=data.get('name', ''),
            start_time=datetime_time.fromisoformat(data.get('start_time', '00:00:00')),
            end_time=datetime_time.fromisoformat(data.get('end_time', '00:00:00')),
            level_threshold=NotificationLevel[data.get('level_threshold', 'HIGH')],
            behavior=QuietBehavior(data.get('behavior', 'DEFER_TO_NEXT_ACTIVE')),
            days_of_week=data.get('days_of_week')
        )

    def _rrule_info_to_dict(self, rrule_info: RRuleInfo) -> dict:
        """将RRuleInfo转换为字典"""
        return {
            'rule_string': rrule_info.rule_string,
            'complexity': rrule_info.complexity.name,
            'estimated_occurrences': rrule_info.estimated_occurrences,
            'next_occurrences_cache': [dt.isoformat() for dt in rrule_info.next_occurrences_cache],
            'cache_expires_at': rrule_info.cache_expires_at.isoformat() if rrule_info.cache_expires_at else None,
            'parse_errors': rrule_info.parse_errors
        }

    def _dict_to_rrule_info(self, data: dict) -> RRuleInfo:
        """将字典转换为RRuleInfo"""
        return RRuleInfo(
            rule_string=data.get('rule_string', ''),
            complexity=RRuleComplexity[data.get('complexity', 'SIMPLE')],
            estimated_occurrences=data.get('estimated_occurrences'),
            next_occurrences_cache=[datetime.fromisoformat(dt) for dt in data.get('next_occurrences_cache', [])],
            cache_expires_at=datetime.fromisoformat(data['cache_expires_at']) if data.get('cache_expires_at') else None,
            parse_errors=data.get('parse_errors', [])
        )

    def _snooze_info_to_dict(self, snooze_info: SnoozeInfo) -> dict:
        """将SnoozeInfo转换为字典"""
        return {
            'snoozed_at': snooze_info.snoozed_at.isoformat(),
            'snooze_until': snooze_info.snooze_until.isoformat(),
            'snooze_count': snooze_info.snooze_count,
            'original_trigger': snooze_info.original_trigger.isoformat() if snooze_info.original_trigger else None
        }

    def _dict_to_snooze_info(self, data: dict) -> SnoozeInfo:
        """将字典转换为SnoozeInfo"""
        snoozed_at_str = data.get('snoozed_at')
        snooze_until_str = data.get('snooze_until')
        original_trigger_str = data.get('original_trigger')
        
        if not snoozed_at_str or not snooze_until_str:
            raise ValueError("SnoozeInfo必须包含snoozed_at和snooze_until字段")
            
        return SnoozeInfo(
            snoozed_at=datetime.fromisoformat(snoozed_at_str),
            snooze_until=datetime.fromisoformat(snooze_until_str),
            snooze_count=data.get('snooze_count', 0),
            original_trigger=datetime.fromisoformat(original_trigger_str) if original_trigger_str else None
        )

    def log_notification(self, reminder_id: str, success: bool, error_message: str = "", retry_count: int = 0):
        """记录通知日志"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO notification_logs (reminder_id, success, error_message, retry_count, timestamp)
                    VALUES (?, ?, ?, ?, ?)
                ''', (reminder_id, success, error_message, retry_count, datetime.now(timezone.utc).isoformat()))
                conn.commit()

        except Exception as e:
            logger.error(f"记录通知日志失败: {e}")

    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()

                stats = {}

                # 按状态统计
                cursor.execute('SELECT status, COUNT(*) FROM reminders_v2 GROUP BY status')
                stats['by_status'] = dict(cursor.fetchall())

                # 按优先级统计
                cursor.execute('SELECT priority, COUNT(*) FROM reminders_v2 GROUP BY priority')
                priority_stats = {}
                for priority_val, count in cursor.fetchall():
                    priority_name = NotificationLevel(priority_val).name
                    priority_stats[priority_name] = count
                stats['by_priority'] = priority_stats

                # RRULE使用统计
                cursor.execute('SELECT COUNT(*) FROM reminders_v2 WHERE rrule IS NOT NULL')
                stats['rrule_reminders_count'] = cursor.fetchone()[0]

                # 延后统计
                cursor.execute('SELECT AVG(snooze_count), MAX(snooze_count) FROM reminders_v2 WHERE snooze_count > 0')
                snooze_stats = cursor.fetchone()
                if snooze_stats[0] is not None:
                    stats['avg_snooze_count'] = round(snooze_stats[0], 2)
                    stats['max_snooze_count'] = snooze_stats[1]
                else:
                    stats['avg_snooze_count'] = 0
                    stats['max_snooze_count'] = 0

                # 通知成功率
                cursor.execute('SELECT success, COUNT(*) FROM notification_logs GROUP BY success')
                notification_stats = dict(cursor.fetchall())
                total_notifications = sum(notification_stats.values())
                if total_notifications > 0:
                    success_rate = notification_stats.get(True, 0) / total_notifications * 100
                    stats['notification_success_rate'] = round(success_rate, 2)
                else:
                    stats['notification_success_rate'] = 0.0

                return stats

        except Exception as e:
            logger.error(f"获取统计信息失败: {e}")
            return {}

    def get_recurring_reminders(self) -> List[Reminder]:
        """获取所有重复提醒"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM reminders_v2 WHERE rrule IS NOT NULL ORDER BY next_trigger')
                rows = cursor.fetchall()
                return [self._row_to_reminder(row) for row in rows]
        except Exception as e:
            logger.error(f"获取重复提醒失败: {e}")
            return []

    # 队列状态管理方法
    def add_to_queue(self, reminder_id: str, queue_type: str, scheduled_time: datetime, 
                     retry_count: int = 0, queue_data: Optional[Dict] = None) -> bool:
        """添加提醒到队列"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # 删除现有的队列记录（避免重复）
                cursor.execute('''
                    DELETE FROM queue_states 
                    WHERE reminder_id = ? AND queue_type = ?
                ''', (reminder_id, queue_type))
                
                # 添加新的队列记录
                now = datetime.now(timezone.utc).isoformat()
                cursor.execute('''
                    INSERT INTO queue_states 
                    (reminder_id, queue_type, scheduled_time, retry_count, queue_data, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (
                    reminder_id, queue_type, scheduled_time.isoformat(),
                    retry_count, json.dumps(queue_data) if queue_data else None,
                    now, now
                ))
                
                logger.debug(f"提醒 {reminder_id} 已添加到 {queue_type} 队列")
                return True
                
        except Exception as e:
            logger.error(f"添加到队列失败: {e}")
            return False
    
    def remove_from_queue(self, reminder_id: str, queue_type: Optional[str] = None) -> bool:
        """从队列中移除提醒"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                if queue_type:
                    cursor.execute('''
                        DELETE FROM queue_states 
                        WHERE reminder_id = ? AND queue_type = ?
                    ''', (reminder_id, queue_type))
                else:
                    cursor.execute('''
                        DELETE FROM queue_states WHERE reminder_id = ?
                    ''', (reminder_id,))
                
                logger.debug(f"提醒 {reminder_id} 已从队列中移除")
                return True
                
        except Exception as e:
            logger.error(f"从队列移除失败: {e}")
            return False
    
    def get_queue_items(self, queue_type: Optional[str] = None) -> List[Dict]:
        """获取队列中的项目"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                if queue_type:
                    cursor.execute('''
                        SELECT reminder_id, queue_type, scheduled_time, retry_count, queue_data
                        FROM queue_states 
                        WHERE queue_type = ?
                        ORDER BY scheduled_time
                    ''', (queue_type,))
                else:
                    cursor.execute('''
                        SELECT reminder_id, queue_type, scheduled_time, retry_count, queue_data
                        FROM queue_states 
                        ORDER BY queue_type, scheduled_time
                    ''')
                
                items = []
                for row in cursor.fetchall():
                    item = {
                        'reminder_id': row[0],
                        'queue_type': row[1],
                        'scheduled_time': datetime.fromisoformat(row[2]),
                        'retry_count': row[3],
                        'queue_data': json.loads(row[4]) if row[4] else {}
                    }
                    items.append(item)
                
                return items
                
        except Exception as e:
            logger.error(f"获取队列项目失败: {e}")
            return []
    
    def cleanup_expired_queue_items(self, max_age_hours: int = 24):
        """清理过期的队列项目"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cutoff_time = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
                cursor.execute('''
                    DELETE FROM queue_states 
                    WHERE created_at < ?
                ''', (cutoff_time.isoformat(),))
                
                deleted_count = cursor.rowcount
                if deleted_count > 0:
                    logger.info(f"清理了 {deleted_count} 个过期队列项目")
                
        except Exception as e:
            logger.error(f"清理过期队列项目失败: {e}")
