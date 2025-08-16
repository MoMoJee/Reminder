"""
新的静默时段管理器 - 基于过滤器的实现
通过动态调整通知过滤器等级来实现静默时段功能
"""

from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Tuple
from threading import Thread, Event
import time
import zoneinfo
import pytz

from .models import NotificationLevel, QuietHoursPeriod
from .notification_filter import NotificationLevelFilter
from logger import logger


class QuietHoursFilterManager:
    """基于过滤器的静默时段管理器
    
    核心思想：
    1. 根据静默时段配置，在边界时间自动调整过滤器等级
    2. 检测用户手动修改过滤器，避免冲突
    3. 提供临时禁用和恢复机制
    """
    
    def __init__(self, config: Dict[str, Any], notification_filter: NotificationLevelFilter, config_manager=None):
        self.config = config
        self.notification_filter = notification_filter
        self.config_manager = config_manager
        self.quiet_periods = []
        self.running = False
        self.monitor_thread = None
        self.check_event = Event()
        
        # 时区设置
        self.timezone = self._get_timezone()
        
        # 状态跟踪
        self.current_quiet_period: Optional[QuietHoursPeriod] = None
        self.original_filter_level: Optional[NotificationLevel] = None
        self.user_modified_filter = False  # 用户是否手动修改了过滤器
        self.temporarily_disabled = False  # 临时禁用静默时段
        self.disable_until: Optional[datetime] = None  # 禁用截止时间
        
        # 记录过滤器变更历史，用于检测用户手动修改
        self.filter_change_history = []
        self.last_auto_change_time = None
        
        self._load_quiet_periods()
        self._load_persistent_state()
        
        # 注册过滤器等级变更回调
        self.notification_filter.add_level_change_callback(self._on_filter_level_changed)
        
        logger.info(f"静默时段过滤器管理器初始化完成，加载了 {len(self.quiet_periods)} 个时段")

    def _get_timezone(self):
        """获取配置的时区"""
        try:
            quiet_config = self.config.get('quiet_hours', {})
            timezone_name = quiet_config.get('timezone')
            
            if timezone_name:
                try:
                    # 优先使用 zoneinfo (Python 3.9+)
                    import zoneinfo
                    return zoneinfo.ZoneInfo(timezone_name)
                except ImportError:
                    pass
                except Exception as e:
                    logger.warning(f"zoneinfo 创建时区失败: {e}")
                
                try:
                    # 回退到 pytz
                    import pytz
                    return pytz.timezone(timezone_name)
                except ImportError:
                    pass
                except Exception as e:
                    logger.warning(f"pytz 创建时区失败: {e}")
            
            # 使用系统默认时区
            try:
                import zoneinfo
                return zoneinfo.ZoneInfo('Asia/Shanghai')  # 默认中国时区
            except ImportError:
                try:
                    import pytz
                    return pytz.timezone('Asia/Shanghai')
                except ImportError:
                    pass
                
        except Exception as e:
            logger.error(f"获取时区失败: {e}，使用系统默认时区")
        
        return None

    def _get_current_time(self) -> datetime:
        """获取当前时间（带时区）"""
        if self.timezone:
            try:
                if hasattr(self.timezone, 'localize'):
                    # pytz 时区 - 获取本地时间，然后转换到目标时区
                    local_now = datetime.now()
                    # 先获取 UTC 时间
                    utc_now = datetime.utcnow().replace(tzinfo=pytz.UTC)
                    # 转换到目标时区
                    return utc_now.astimezone(self.timezone)
                else:
                    # zoneinfo 时区
                    import zoneinfo
                    # 获取 UTC 时间并转换到目标时区
                    utc_now = datetime.now(tz=zoneinfo.ZoneInfo('UTC'))
                    return utc_now.astimezone(self.timezone)
            except Exception as e:
                logger.warning(f"时区转换失败: {e}，使用本地时间")
        
        return datetime.now()

    def _now(self) -> datetime:
        """获取当前时间的便捷方法"""
        return self._get_current_time()
        
    def _now_time(self):
        """获取当前时间部分（不含日期）"""
        return self._now().time()
    
    def _now_weekday(self) -> int:
        """获取当前星期几 (0=周一, 6=周日)"""
        return self._now().weekday()

    def _parse_time_with_timezone(self, time_str: str):
        """解析时间字符串，支持时区"""
        try:
            # 解析基本时间格式 HH:MM
            time_obj = datetime.strptime(time_str, '%H:%M').time()
            return time_obj
        except ValueError:
            # 尝试其他格式
            try:
                time_obj = datetime.strptime(time_str, '%H:%M:%S').time()
                return time_obj
            except ValueError:
                logger.error(f"无法解析时间格式: {time_str}")
                return datetime.strptime('00:00', '%H:%M').time()
    
    def _load_quiet_periods(self):
        """从配置加载静默时段"""
        try:
            quiet_config = self.config.get('quiet_hours', {})
            if not quiet_config.get('enabled', True):
                logger.info("静默时段功能已禁用")
                return

            # 解析工作日静默时段
            weekdays_config = quiet_config.get('weekdays', {})
            if isinstance(weekdays_config, dict):
                for period_name, period_config in weekdays_config.items():
                    period = self._create_quiet_period(
                        period_name, period_config, [0, 1, 2, 3, 4]
                    )
                    if period:
                        self.quiet_periods.append(period)

            # 解析周末静默时段
            weekends_config = quiet_config.get('weekends', {})
            if isinstance(weekends_config, dict):
                for period_name, period_config in weekends_config.items():
                    period = self._create_quiet_period(
                        period_name, period_config, [5, 6]
                    )
                    if period:
                        self.quiet_periods.append(period)

            logger.info(f"静默时段过滤器管理器加载了 {len(self.quiet_periods)} 个时段")
            
        except Exception as e:
            logger.error(f"加载静默时段配置失败: {e}")

    def _create_quiet_period(self, name: str, config: Dict, days: list) -> Optional[QuietHoursPeriod]:
        """创建静默时段对象"""
        try:
            from .models import NotificationLevel, QuietBehavior
            
            # 使用新的时区感知时间解析
            start_time = self._parse_time_with_timezone(config.get('start', '00:00'))
            end_time = self._parse_time_with_timezone(config.get('end', '00:00'))
            
            # 解析等级阈值
            level_str = config.get('level_threshold', 'HIGH')
            level_threshold = getattr(NotificationLevel, level_str.upper(), NotificationLevel.HIGH)
            
            return QuietHoursPeriod(
                name=name,
                start_time=start_time,
                end_time=end_time,
                level_threshold=level_threshold,
                behavior=QuietBehavior.DEFER_TO_NEXT_ACTIVE,  # 这个字段现在不重要了
                days_of_week=days
            )
            
        except Exception as e:
            logger.error(f"创建静默时段失败: {name} - {e}")
            return None
    
    def _load_persistent_state(self):
        """加载持久化的状态"""
        try:
            # 从配置中读取持久化状态
            filter_config = self.config.get('notification_filter', {})
            self.user_modified_filter = filter_config.get('user_modified_filter', False)
            
            # 加载临时禁用状态
            self.temporarily_disabled = filter_config.get('temporarily_disabled', False)
            disable_until_str = filter_config.get('disable_until')
            
            if disable_until_str:
                try:
                    self.disable_until = datetime.fromisoformat(disable_until_str)
                    # 检查是否已经过期
                    if self._now() >= self.disable_until:
                        logger.info("临时禁用已过期，自动恢复")
                        self.temporarily_disabled = False
                        self.disable_until = None
                        self._save_temporary_disable_state()
                    else:
                        logger.info(f"恢复临时禁用状态，直到 {self.disable_until.strftime('%H:%M')}")
                except ValueError as e:
                    logger.error(f"解析禁用截止时间失败: {e}")
                    self.temporarily_disabled = False
                    self.disable_until = None
            
            if self.user_modified_filter:
                logger.info("检测到用户之前手动修改过过滤器，自动调整已禁用")
                
        except Exception as e:
            logger.error(f"加载持久化状态失败: {e}")
            self.user_modified_filter = False
            self.temporarily_disabled = False
            self.disable_until = None
    
    def _on_filter_level_changed(self, old_level: NotificationLevel, new_level: NotificationLevel, source: str):
        """过滤器等级变更回调"""
        # 如果变更不是来自静默时段系统，认为是用户手动修改
        if source != "quiet_hours" and not self.user_modified_filter:
            logger.info(f"检测到外部过滤器变更: {old_level.name} -> {new_level.name} (来源: {source})")
            
            # 检查是否是用户手动修改
            if source == "manual" or (source != "system" and source != "restore"):
                self.mark_user_filter_modification()

    def _save_persistent_state(self):
        """保存持久化的状态"""
        try:
            # 使用配置管理器保存状态
            if self.config_manager:
                success = self.config_manager.update_raw_config(
                    'notification_filter.user_modified_filter', 
                    self.user_modified_filter
                )
                if success:
                    logger.debug(f"持久化状态已保存: user_modified_filter = {self.user_modified_filter}")
                else:
                    logger.warning("保存持久化状态失败")
            else:
                # 如果没有配置管理器，直接更新内存中的配置
                if 'notification_filter' not in self.config:
                    self.config['notification_filter'] = {}
                self.config['notification_filter']['user_modified_filter'] = self.user_modified_filter
                logger.debug(f"持久化状态已更新到内存: user_modified_filter = {self.user_modified_filter}")
            
        except Exception as e:
            logger.error(f"保存持久化状态失败: {e}")
    
    def _save_temporary_disable_state(self):
        """保存临时禁用状态"""
        try:
            # 使用配置管理器保存临时禁用状态
            if self.config_manager:
                # 保存禁用状态和截止时间
                self.config_manager.update_raw_config(
                    'notification_filter.temporarily_disabled', 
                    self.temporarily_disabled
                )
                if self.disable_until:
                    self.config_manager.update_raw_config(
                        'notification_filter.disable_until', 
                        self.disable_until.isoformat()
                    )
                else:
                    self.config_manager.update_raw_config(
                        'notification_filter.disable_until', 
                        None
                    )
                logger.debug(f"临时禁用状态已保存: disabled={self.temporarily_disabled}, until={self.disable_until}")
            else:
                # 如果没有配置管理器，直接更新内存中的配置
                if 'notification_filter' not in self.config:
                    self.config['notification_filter'] = {}
                self.config['notification_filter']['temporarily_disabled'] = self.temporarily_disabled
                if self.disable_until:
                    self.config['notification_filter']['disable_until'] = self.disable_until.isoformat()
                else:
                    self.config['notification_filter']['disable_until'] = None
                    
        except Exception as e:
            logger.error(f"保存临时禁用状态失败: {e}")

    def start_monitoring(self):
        """开始监控静默时段变化"""
        if self.running:
            return
            
        self.running = True
        self.original_filter_level = self.notification_filter.config.min_level
        
        # 记录启动时的过滤器状态
        self._record_filter_change("system_start", self.original_filter_level)
        
        self.monitor_thread = Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        
        logger.info("静默时段过滤器监控已启动")
        logger.info(f"原始过滤器等级: {self.original_filter_level.name}")
    
    def stop_monitoring(self):
        """停止监控"""
        if not self.running:
            return
            
        self.running = False
        self.check_event.set()
        
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=5)
            
        # 恢复原始过滤器等级（仅在用户未手动修改时）
        if self.original_filter_level and not self.user_modified_filter:
            self._restore_original_filter()
            
        logger.info("静默时段过滤器监控已停止")
    
    def _monitor_loop(self):
        """监控循环"""
        while self.running:
            try:
                self._check_and_update_filter()
                
                # 等待下一次检查（每分钟检查一次，或被事件唤醒）
                self.check_event.wait(timeout=60)
                self.check_event.clear()
                
            except Exception as e:
                logger.error(f"静默时段监控循环异常: {e}")
                time.sleep(60)  # 出错后等待1分钟再继续
    
    def _check_and_update_filter(self):
        """检查当前时间并更新过滤器"""
        # 检查临时禁用状态
        if self._is_temporarily_disabled():
            return
        
        # 检测用户手动修改
        if self.detect_user_modification():
            logger.info("检测到用户手动修改过滤器，停止自动调整")
            return
        
        now = self._now()
        current_period = self._get_current_quiet_period(now)
        
        # 检查静默时段状态是否变化
        if current_period != self.current_quiet_period:
            self._handle_quiet_period_change(current_period)
            self.current_quiet_period = current_period
    
    def _get_current_quiet_period(self, check_time: datetime) -> Optional[QuietHoursPeriod]:
        """获取当前时间所在的静默时段"""
        for period in self.quiet_periods:
            if period.is_in_quiet_hours(check_time):
                return period
        return None
    
    def _handle_quiet_period_change(self, new_period: Optional[QuietHoursPeriod]):
        """处理静默时段状态变化"""
        if new_period is None:
            # 退出静默时段
            if self.current_quiet_period is not None:
                logger.info(f"退出静默时段: {self.current_quiet_period.name}")
                self._restore_original_filter()
        else:
            # 进入静默时段
            if self.current_quiet_period is None:
                logger.info(f"进入静默时段: {new_period.name}")
                self._apply_quiet_filter(new_period)
            elif new_period.name != self.current_quiet_period.name:
                logger.info(f"静默时段切换: {self.current_quiet_period.name} -> {new_period.name}")
                self._apply_quiet_filter(new_period)
    
    def _apply_quiet_filter(self, period: QuietHoursPeriod):
        """应用静默时段的过滤器设置"""
        if not self.user_modified_filter and not self._is_temporarily_disabled():
            # 保存当前过滤器等级（如果还没保存）
            if self.original_filter_level is None:
                self.original_filter_level = self.notification_filter.config.min_level
            
            # 设置静默时段的过滤器等级
            logger.info(f"应用静默时段过滤器: {period.name} -> 等级调整为 {period.level_threshold.name}")
            self.notification_filter.update_filter_level(period.level_threshold, source="quiet_hours")
            
            # 记录自动变更
            self._record_filter_change("quiet_period", period.level_threshold)
            
            # 这里不保存到配置文件，因为这是临时调整
    
    def _restore_original_filter(self):
        """恢复原始过滤器等级"""
        if self.original_filter_level is not None and not self.user_modified_filter:
            logger.info(f"恢复原始过滤器等级: {self.original_filter_level.name}")
            self.notification_filter.update_filter_level(self.original_filter_level, source="quiet_hours")
            
            # 记录恢复操作
            self._record_filter_change("restore", self.original_filter_level)
    
    def mark_user_filter_modification(self):
        """标记用户手动修改了过滤器"""
        self.user_modified_filter = True
        self.original_filter_level = None
        self._save_persistent_state()
        logger.info("检测到用户手动修改过滤器，静默时段将不再自动调整过滤器等级")
    
    def reset_user_modification(self):
        """重置用户手动修改标志，重新启用自动调整"""
        self.user_modified_filter = False
        self._save_persistent_state()
        logger.info("用户手动修改标志已重置，静默时段自动调整重新启用")
        
        # 立即检查当前状态并调整过滤器
        self.force_check()

    def temporarily_disable_quiet_hours(self, duration_minutes: int = 60):
        """临时禁用静默时段"""
        self.temporarily_disabled = True
        self.disable_until = self._now() + timedelta(minutes=duration_minutes)
        
        # 如果当前在静默时段，恢复原始过滤器
        if self.current_quiet_period and not self.user_modified_filter:
            self._restore_original_filter()
        
        # 保存临时禁用状态到配置文件
        self._save_temporary_disable_state()
        
        disable_until_str = self.disable_until.strftime('%H:%M') if self.disable_until else "未知"
        logger.info(f"静默时段已临时禁用 {duration_minutes} 分钟，直到 {disable_until_str}")
    
    def enable_quiet_hours(self):
        """重新启用静默时段"""
        self.temporarily_disabled = False
        self.disable_until = None
        
        # 清除临时禁用状态
        self._save_temporary_disable_state()
        
        # 立即检查当前状态
        self.force_check()
        
        logger.info("静默时段已重新启用")
    
    def _is_temporarily_disabled(self) -> bool:
        """检查是否临时禁用"""
        if not self.temporarily_disabled:
            return False
        
        if self.disable_until and self._now() >= self.disable_until:
            # 自动重新启用
            self.enable_quiet_hours()
            return False
        
        return True

    def _record_filter_change(self, source: str, level: NotificationLevel):
        """记录过滤器变更历史"""
        change_record = {
            'timestamp': self._now(),
            'source': source,  # 'system_start', 'quiet_period', 'restore', 'user'
            'level': level,
            'level_name': level.name
        }
        
        self.filter_change_history.append(change_record)
        
        # 只保留最近的10条记录
        if len(self.filter_change_history) > 10:
            self.filter_change_history = self.filter_change_history[-10:]
        
        if source in ['quiet_period', 'restore', 'system_start']:
            self.last_auto_change_time = self._now()
    
    def detect_user_modification(self) -> bool:
        """检测用户是否手动修改了过滤器"""
        if self.user_modified_filter:
            return True
        
        # 检查当前过滤器等级是否与预期一致
        current_level = self.notification_filter.config.min_level
        
        # 如果没有自动变更记录，无法判断
        if not self.filter_change_history:
            return False
        
        # 获取最后一次自动变更的等级
        last_auto_change = None
        for record in reversed(self.filter_change_history):
            if record['source'] in ['quiet_period', 'restore', 'system_start']:
                last_auto_change = record
                break
        
        if last_auto_change is None:
            return False
        
        # 如果当前等级与最后一次自动变更的等级不同，可能是用户修改
        expected_level = last_auto_change['level']
        if current_level != expected_level:
            # 确认是用户修改（而不是其他系统变更）
            if self.last_auto_change_time:
                # 如果变更发生在最后一次自动变更之后，认为是用户修改
                # 这里通过检查时间差来判断
                time_since_auto = self._now() - self.last_auto_change_time
                if time_since_auto.total_seconds() > 5:  # 5秒后的变更认为是用户修改
                    logger.info(f"检测到用户手动修改过滤器: {expected_level.name} -> {current_level.name}")
                    self.mark_user_filter_modification()
                    return True
        
        return False
    
    def force_check(self):
        """强制立即检查静默时段状态"""
        if self.running:
            self.check_event.set()
        else:
            # 如果没有在运行监控，直接执行一次检查
            self._check_and_update_filter()
    
    def get_status(self) -> Dict[str, Any]:
        """获取当前状态信息"""
        now = self._now()
        current_period = self._get_current_quiet_period(now)
        
        # 时区信息
        timezone_name = getattr(self.timezone, 'zone', None) if hasattr(self.timezone, 'zone') else str(self.timezone) if self.timezone else 'Local'
        if timezone_name == 'None':
            timezone_name = 'Local'
        
        status = {
            'enabled': self.running,
            'current_time': now.strftime('%H:%M:%S'),
            'current_time_full': now.strftime('%Y-%m-%d %H:%M:%S'),
            'timezone': timezone_name,
            'in_quiet_hours': current_period is not None,
            'current_period': current_period.name if current_period else None,
            'user_modified_filter': self.user_modified_filter,
            'temporarily_disabled': self._is_temporarily_disabled(),
            'disable_until': self.disable_until.strftime('%H:%M') if self.disable_until else None,
            'original_filter_level': self.original_filter_level.name if self.original_filter_level else None,
            'current_filter_level': self.notification_filter.config.min_level.name,
            'quiet_periods_count': len(self.quiet_periods),
            'filter_changes': len(self.filter_change_history)
        }
        
        return status
    
    def get_next_quiet_period(self) -> Optional[Tuple[QuietHoursPeriod, datetime]]:
        """获取下一个静默时段及其开始时间"""
        now = self._now()
        
        # 检查今天剩余的静默时段
        for period in self.quiet_periods:
            if now.weekday() in period.days_of_week:
                # 构造今天的开始时间
                today_start = datetime.combine(now.date(), period.start_time)
                if today_start > now:
                    return period, today_start
        
        # 检查明天的静默时段
        tomorrow = now + timedelta(days=1)
        for period in self.quiet_periods:
            if tomorrow.weekday() in period.days_of_week:
                tomorrow_start = datetime.combine(tomorrow.date(), period.start_time)
                return period, tomorrow_start
        
        return None
    
    def test_quiet_hours(self, test_time: str) -> Dict[str, Any]:
        """测试指定时间的静默时段状态"""
        try:
            # 解析测试时间
            test_datetime = datetime.strptime(test_time, '%H:%M')
            now_dt = self._now()
            test_datetime = test_datetime.replace(
                year=now_dt.year,
                month=now_dt.month,
                day=now_dt.day
            )
            
            # 检查是否在静默时段
            current_period = self._get_current_quiet_period(test_datetime)
            
            result = {
                'test_time': test_time,
                'test_datetime': test_datetime.strftime('%Y-%m-%d %H:%M:%S'),
                'in_quiet_hours': current_period is not None,
                'period_name': current_period.name if current_period else None,
                'filter_level': current_period.level_threshold.name if current_period else None,
                'day_of_week': test_datetime.strftime('%A'),
                'weekday_index': test_datetime.weekday()
            }
            
            return result
            
        except ValueError as e:
            return {
                'error': f"时间格式错误: {e}",
                'expected_format': 'HH:MM (如: 14:30)'
            }
