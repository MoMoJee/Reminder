import heapq
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple
from queue import Queue, Empty

from .models import Reminder, ReminderStatus, NotificationResult
from .database import ReminderDatabase
from .improved_notifier import ImprovedWindowsNotifier as WindowsNotifier
from .timezone_utils import TimeZoneUtils

from logger import logger

class SchedulerEngine:
    """调度引擎核心"""

    def __init__(self, database: ReminderDatabase, notifier: WindowsNotifier):
        self.db = database
        self.notifier = notifier
        self.running = False
        self.thread = None

        # 使用优先队列存储触发时间和提醒ID
        # 元素格式: (trigger_timestamp, reminder_id)
        self.trigger_queue = []
        self.queue_lock = threading.RLock()

        # 控制队列，用于接收外部命令
        self.control_queue = Queue()

        # 睡眠控制
        self.wake_event = threading.Event()

        logger.info("调度引擎初始化完成")

    def start(self):
        """启动调度引擎"""
        if self.running:
            logger.warning("调度引擎已在运行")
            return

        self.running = True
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

        with self.queue_lock:
            # 处理所有到期的提醒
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

        if processed_count > 0:
            logger.info(f"处理了 {processed_count} 个到期提醒")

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
            # 发送通知
            result = self.notifier.send_notification(reminder)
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

        except Exception as e:
            logger.error(f"重新加载提醒失败: {e}")

    def _calculate_sleep_duration(self) -> float:
        """计算下次唤醒的睡眠时长"""
        with self.queue_lock:
            if not self.trigger_queue:
                # 没有待处理的提醒，使用较长的睡眠时间
                return 60.0  # 60秒

            # 获取下一个触发时间
            next_trigger_timestamp = self.trigger_queue[0][0]
            current_timestamp = datetime.now(timezone.utc).timestamp()

            sleep_duration = next_trigger_timestamp - current_timestamp

            # 确保睡眠时间在合理范围内
            sleep_duration = max(0.1, min(sleep_duration, 3600))  # 0.1秒到1小时之间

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
