import heapq
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple
from queue import Queue, Empty

from .models import Reminder, ReminderStatus, NotificationResult, NotificationLevel
from .database import ReminderDatabase
from .improved_notifier import ImprovedWindowsNotifier as WindowsNotifier
from .notification_filter import NotificationLevelFilter
from .quiet_hours_filter import QuietHoursFilterManager
from .timezone_utils import TimeZoneUtils
from .database_watcher import DatabaseChangeNotifier

from logger import logger

class SchedulerEngine:
    """调度引擎核心"""

    def __init__(self, database: ReminderDatabase, notifier: WindowsNotifier, config_path: str = "config.yaml", config_manager=None):
        self.db = database
        self.notifier = notifier
        self.running = False
        self.thread = None

        # 加载配置
        self.config_path = config_path
        self.config = self._load_config()
        self.config_manager = config_manager

        # 初始化通知过滤器
        self.notification_filter = NotificationLevelFilter(config_path, database)

        # 初始化基于过滤器的静默时段管理器
        self.quiet_hours_manager = QuietHoursFilterManager(self.config, self.notification_filter, config_manager)

        # 使用优先队列存储触发时间和提醒ID
        # 元素格式: (trigger_timestamp, reminder_id)
        self.trigger_queue = []
        self.queue_lock = threading.RLock()

        # 控制队列，用于接收外部命令
        self.control_queue = Queue()

        # 睡眠控制
        self.wake_event = threading.Event()

        # 数据库变化监听器
        self.db_change_notifier = DatabaseChangeNotifier()

        logger.info("调度引擎初始化完成")

    def _load_config(self):
        """加载配置文件"""
        try:
            import yaml
            with open(self.config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f) or {}
        except Exception as e:
            logger.warning(f"加载配置文件失败: {e}")
            return {}

    def start(self):
        """启动调度引擎"""
        if self.running:
            logger.warning("调度引擎已在运行")
            return

        self.running = True
        
        # 启动数据库变化监听
        self.db_change_notifier.setup_watcher(self.db.db_path)
        
        # 启动静默时段监控
        self.quiet_hours_manager.start_monitoring()
        
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.thread.start()

        # 加载所有活跃提醒
        self._reload_reminders()

        logger.info("调度引擎启动")

    def stop(self):
        """停止调度引擎"""
        if not self.running:
            return

        self.running = False
        self.wake_event.set()  # 唤醒主循环

        # 停止静默时段监控
        self.quiet_hours_manager.stop_monitoring()

        # 停止数据库监听
        self.db_change_notifier.stop_watcher()

        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=5)

        logger.info("调度引擎停止")

    def add_reminder(self, reminder: Reminder):
        """添加提醒到调度队列"""
        if reminder.status == ReminderStatus.ACTIVE and reminder.next_trigger:
            with self.queue_lock:
                # 添加到优先队列
                trigger_timestamp = reminder.next_trigger.timestamp()
                heapq.heappush(self.trigger_queue, (trigger_timestamp, reminder.id))
                logger.debug(f"添加提醒到调度队列: {reminder.id} -> {reminder.next_trigger}")

            # 唤醒调度循环
            self.wake_event.set()

    def remove_reminder(self, reminder_id: str):
        """从调度队列移除提醒"""
        # 注意: 这里我们不直接从堆中移除，而是在处理时检查状态
        # 这样可以避免重建堆的性能开销
        logger.debug(f"标记移除提醒: {reminder_id}")
        self.wake_event.set()

    def trigger_now(self, reminder_id: str) -> bool:
        """立即触发指定提醒"""
        try:
            reminder = self.db.get_reminder(reminder_id)
            if not reminder:
                logger.error(f"未找到提醒: {reminder_id}")
                return False

            if reminder.status != ReminderStatus.ACTIVE:
                logger.error(f"提醒状态不活跃: {reminder_id} - {reminder.status}")
                return False

            # 执行通知
            result = self._execute_reminder(reminder)

            # 记录日志
            self.db.log_notification(
                reminder_id=reminder.id,
                success=result.success,
                error_message=result.error_message,
                retry_count=result.retry_count
            )

            if result.success:
                logger.info(f"手动触发提醒成功: {reminder_id}")

                # 更新最后触发时间并标记完成
                reminder.last_triggered = TimeZoneUtils.now_utc()
                reminder.complete()
                self.db.save_reminder(reminder)

                return True
            else:
                logger.error(f"手动触发提醒失败: {reminder_id} - {result.error_message}")
                return False

        except Exception as e:
            logger.error(f"手动触发提醒异常: {reminder_id} - {e}")
            return False

    def _run_loop(self):
        """主调度循环"""
        logger.info("调度循环开始")

        while self.running:
            try:
                # 检查数据库变化
                if self.db_change_notifier.has_reload_request():
                    logger.info("检测到数据库变化，重新加载提醒")
                    self._reload_reminders()
                    self.db_change_notifier.clear_reload_requests()

                # 处理到期的提醒
                self._process_due_reminders()

                # 处理控制命令
                self._process_control_commands()

                # 计算下次唤醒时间
                sleep_duration = self._calculate_sleep_duration()

                # 等待唤醒或超时
                if sleep_duration > 0:
                    self.wake_event.wait(timeout=sleep_duration)
                    self.wake_event.clear()

            except Exception as e:
                logger.error(f"调度循环异常: {e}")
                time.sleep(1)  # 发生异常时短暂休息

        logger.info("调度循环结束")

    def _process_due_reminders(self):
        """处理到期的提醒"""
        current_time = TimeZoneUtils.now_utc()
        current_timestamp = current_time.timestamp()

        processed_count = 0

        # 1. 处理队列中到期的主要提醒
        with self.queue_lock:
            while self.trigger_queue and self.trigger_queue[0][0] <= current_timestamp:
                trigger_timestamp, reminder_id = heapq.heappop(self.trigger_queue)

                # 获取提醒详情
                reminder = self.db.get_reminder(reminder_id)
                if not reminder:
                    logger.warning(f"提醒已不存在: {reminder_id}")
                    continue

                # 检查状态是否仍然活跃
                if reminder.status != ReminderStatus.ACTIVE:
                    logger.debug(f"跳过非活跃提醒: {reminder_id} - {reminder.status}")
                    continue

                # 检查触发时间是否匹配（防止过期任务）
                if not reminder.next_trigger or abs(reminder.next_trigger.timestamp() - trigger_timestamp) > 1:
                    logger.debug(f"跳过过期任务: {reminder_id}")
                    continue

                # 执行提醒
                self._process_single_reminder(reminder)
                processed_count += 1

        # 2. 检查所有活跃提醒的提前提醒
        pre_alert_count = self._process_pre_alerts(current_time)

        if processed_count > 0 or pre_alert_count > 0:
            logger.info(f"处理了 {processed_count} 个主要提醒，{pre_alert_count} 个提前提醒")

    def _process_single_reminder(self, reminder: Reminder):
        """处理单个提醒"""
        try:
            # 执行通知
            result = self._execute_reminder(reminder)

            # 记录日志
            self.db.log_notification(
                reminder_id=reminder.id,
                success=result.success,
                error_message=result.error_message,
                retry_count=result.retry_count
            )

            if result.success:
                logger.info(f"提醒触发成功: {reminder.id}")

                # 更新最后触发时间并标记完成
                reminder.last_triggered = TimeZoneUtils.now_utc()
                reminder.complete()
                self.db.save_reminder(reminder)

            else:
                logger.error(f"提醒触发失败: {reminder.id} - {result.error_message}")

                # 失败的提醒保持活跃状态，可以手动重试
                # 在M2阶段可以添加自动重试逻辑

        except Exception as e:
            logger.error(f"处理提醒时发生异常: {reminder.id} - {e}")

    def _execute_reminder(self, reminder: Reminder) -> NotificationResult:
        """执行提醒通知"""
        try:
            # 🆕 应用通知过滤器（静默时段现在通过过滤器自动处理）
            filter_result = self.notification_filter.process_notification(reminder)
            
            if not filter_result['allow']:
                # 通知被过滤
                action = filter_result['action']
                logger.info(f"通知被过滤: {reminder.id} - 动作: {action}")
                
                if action == 'ignore':
                    return NotificationResult(success=True, error_message="通知被过滤 (忽略)")
                elif action == 'queue':
                    return NotificationResult(success=True, error_message="通知被过滤 (已排队)")
                elif action == 'log_only':
                    return NotificationResult(success=True, error_message="通知被过滤 (仅记录)")
                else:
                    return NotificationResult(success=False, error_message=f"未知过滤动作: {action}")
            
            # 确定要发送的提醒对象
            reminder_to_send = filter_result.get('modified_reminder')
            if reminder_to_send is None:
                reminder_to_send = reminder  # 使用原始提醒对象
            
            # 记录过滤动作（如果有修改）
            if filter_result['action'] == 'silent':
                logger.info(f"发送静默通知: {reminder.id}")
            
            # 发送通知
            result = self.notifier.send_notification(reminder_to_send)
            return result

        except Exception as e:
            error_msg = f"执行提醒时发生异常: {str(e)}"
            logger.error(f"执行提醒异常: {reminder.id} - {error_msg}")
            return NotificationResult(success=False, error_message=error_msg)

    def _process_control_commands(self):
        """处理控制命令"""
        try:
            # 非阻塞地处理所有待处理的命令
            while True:
                try:
                    command = self.control_queue.get_nowait()
                    self._handle_control_command(command)
                except Empty:
                    break
        except Exception as e:
            logger.error(f"处理控制命令异常: {e}")

    def _handle_control_command(self, command: dict):
        """处理单个控制命令"""
        cmd_type = command.get('type')

        if cmd_type == 'reload':
            self._reload_reminders()
        elif cmd_type == 'add':
            reminder = command.get('')
            if reminder:
                self.add_reminder(reminder)
        elif cmd_type == 'remove':
            reminder_id = command.get('reminder_id')
            if reminder_id:
                self.remove_reminder(reminder_id)
        else:
            logger.warning(f"未知的控制命令类型: {cmd_type}")

    def _reload_reminders(self):
        """重新加载所有活跃提醒"""
        try:
            # 清空现有队列
            with self.queue_lock:
                self.trigger_queue.clear()

            # 从数据库加载活跃提醒
            reminders = self.db.get_all_reminders(ReminderStatus.ACTIVE)
            loaded_count = 0

            for reminder in reminders:
                if reminder.next_trigger:
                    self.add_reminder(reminder)
                    loaded_count += 1

            logger.info(f"重新加载了 {loaded_count} 个活跃提醒")
            
            # 检查队列中是否有可以自动恢复的通知
            self._check_and_restore_queued_notifications()

        except Exception as e:
            logger.error(f"重新加载提醒失败: {e}")
    
    def _check_and_restore_queued_notifications(self):
        """检查并自动恢复队列中符合当前过滤级别的通知"""
        try:
            # 获取队列中的过滤通知
            queued_items = self.db.get_queue_items('filtered')
            if not queued_items:
                return
            
            logger.info(f"检查队列中的 {len(queued_items)} 个过滤通知...")
            
            auto_restored_count = 0
            for item in queued_items:
                try:
                    # 获取原始提醒
                    reminder = self.db.get_reminder(item['reminder_id'])
                    if not reminder:
                        # 提醒不存在，清理队列项目
                        self.db.remove_from_queue(item['reminder_id'], 'filtered')
                        continue
                    
                    # 从队列数据中获取原始优先级
                    queue_data = item.get('queue_data', {})
                    original_level_str = queue_data.get('original_level', 'DEBUG')
                    
                    try:
                        original_level = NotificationLevel[original_level_str]
                    except (KeyError, AttributeError):
                        original_level = NotificationLevel.DEBUG
                    
                    # 检查是否现在可以通过过滤器
                    if self.notification_filter.should_allow_notification_by_level(original_level):
                        logger.info(f"自动恢复队列通知: {reminder.id} (级别: {original_level.name})")
                        
                        # 从队列中移除
                        self.db.remove_from_queue(reminder.id, 'filtered')
                        
                        # 重新激活提醒（如果已完成）
                        if reminder.status.value == 'completed':
                            reminder.status = ReminderStatus.ACTIVE
                            reminder.next_trigger = TimeZoneUtils.now_utc()  # 立即触发
                            self.db.save_reminder(reminder)
                            
                            # 添加到调度队列
                            self.add_reminder(reminder)
                            
                            logger.info(f"重新激活并调度提醒: {reminder.id}")
                        
                        # 从内存过滤队列中移除
                        self.notification_filter.filtered_queue = [
                            f for f in self.notification_filter.filtered_queue 
                            if f.reminder_id != reminder.id
                        ]
                        
                        auto_restored_count += 1
                        
                except Exception as e:
                    logger.error(f"自动恢复通知失败 {item['reminder_id']}: {e}")
            
            if auto_restored_count > 0:
                logger.info(f"自动恢复了 {auto_restored_count} 个队列通知")
            else:
                logger.debug("没有可自动恢复的队列通知")
                
        except Exception as e:
            logger.error(f"检查队列通知失败: {e}")

    def _calculate_sleep_duration(self) -> float:
        """计算下次唤醒的睡眠时长"""
        with self.queue_lock:
            # 为了支持PreAlert，我们需要更频繁地检查
            # 最长睡眠时间设为10秒，确保提前提醒能及时处理
            max_sleep = 10.0
            
            if not self.trigger_queue:
                # 没有待处理的提醒，使用中等睡眠时间
                return max_sleep

            # 获取下一个触发时间
            next_trigger_timestamp = self.trigger_queue[0][0]
            current_timestamp = datetime.now(timezone.utc).timestamp()

            sleep_duration = next_trigger_timestamp - current_timestamp

            # 确保睡眠时间在合理范围内，并且不超过最大值
            sleep_duration = max(0.1, min(sleep_duration, max_sleep))

            return sleep_duration

    def get_next_triggers(self, count: int = 5) -> List[Tuple[datetime, str]]:
        """获取接下来几个触发时间"""
        with self.queue_lock:
            triggers = []
            temp_queue = self.trigger_queue.copy()

            for _ in range(min(count, len(temp_queue))):
                if temp_queue:
                    timestamp, reminder_id = heapq.heappop(temp_queue)
                    trigger_time = datetime.fromtimestamp(timestamp, tz=timezone.utc)
                    triggers.append((trigger_time, reminder_id))

            return triggers

    def get_status(self) -> dict:
        """获取调度引擎状态"""
        with self.queue_lock:
            return {
                'running': self.running,
                'queued_reminders': len(self.trigger_queue),
                'next_triggers': self.get_next_triggers(3)
            }

    def _process_pre_alerts(self, current_time: datetime) -> int:
        """处理所有活跃提醒的提前提醒"""
        processed_count = 0
        
        try:
            # 获取所有活跃提醒
            active_reminders = self.db.get_all_reminders(ReminderStatus.ACTIVE)
            logger.debug(f"检查 {len(active_reminders)} 个活跃提醒的提前提醒")
            
            for reminder in active_reminders:
                # 检查是否有应触发的提前提醒
                due_alerts = reminder.trigger_pre_alerts(current_time)
                
                if due_alerts:
                    logger.info(f"发现 {len(due_alerts)} 个待触发的提前提醒: {reminder.id}")
                
                for alert in due_alerts:
                    logger.info(f"触发提前提醒: {reminder.id} - {alert.message_template or reminder.title}")
                    
                    # 创建临时提醒对象用于发送提前通知
                    pre_alert_reminder = self._create_pre_alert_reminder(reminder, alert)
                    
                    # 发送提前提醒通知
                    result = self._execute_reminder(pre_alert_reminder)
                    
                    # 记录提前提醒日志
                    self.db.log_notification(
                        reminder_id=f"{reminder.id}_pre_alert_{int(alert.offset.total_seconds())}s",
                        success=result.success,
                        error_message=result.error_message,
                        retry_count=result.retry_count
                    )
                    
                    processed_count += 1
                
                # 如果有触发的提前提醒，保存状态更新
                if due_alerts:
                    self.db.save_reminder(reminder)
                    
        except Exception as e:
            logger.error(f"处理提前提醒时发生异常: {e}")
            
        return processed_count

    def _create_pre_alert_reminder(self, original_reminder: Reminder, pre_alert) -> Reminder:
        """创建用于发送提前提醒的临时Reminder对象"""
        # 使用原提醒的基础信息，但应用提前提醒的特定设置
        message = pre_alert.message_template or f"提前提醒: {original_reminder.title}"
        
        # 创建临时提醒对象
        temp_reminder = Reminder(
            id=f"{original_reminder.id}_pre_alert",
            title=f"⏰ {original_reminder.title}",
            content=message,
            priority=pre_alert.level,  # 使用提前提醒指定的优先级
            tags=original_reminder.tags + ["提前提醒"],
            custom_icon=original_reminder.custom_icon,
            custom_sound=original_reminder.custom_sound
        )
        
        return temp_reminder

    def update_notification_filter_level(self, new_min_level: NotificationLevel) -> int:
        """更新通知过滤等级"""
        # 通知静默时段管理器用户手动修改了过滤器
        self.quiet_hours_manager.mark_user_filter_modification()
        
        return self.notification_filter.update_filter_level(new_min_level)
    
    def set_notification_filter_behavior(self, behavior_str: str):
        """设置通知过滤行为"""
        from .notification_filter import FilteredBehavior
        behavior = FilteredBehavior(behavior_str.lower())
        self.notification_filter.set_filtered_behavior(behavior)
    
    def get_notification_filter_status(self) -> dict:
        """获取通知过滤器状态"""
        return self.notification_filter.get_queue_status()
    
    def cleanup_filtered_notifications(self) -> int:
        """清理过期的过滤通知"""
        return self.notification_filter.cleanup_expired_queue()
