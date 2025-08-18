"""
通知等级过滤器
控制哪些等级的通知被允许发送，以及被过滤通知的处理方式
"""

try:
    import yaml
except ImportError:
    # 如果 yaml 不可用，使用替代方案
    import json
    yaml = None

from datetime import datetime
from typing import List, Optional, Dict, Any
from enum import Enum
from dataclasses import dataclass

from .models import Reminder, NotificationLevel, ReminderStatus
from .database import ReminderDatabase
from .timezone_utils import TimeZoneUtils
from logger import logger

class FilteredBehavior(Enum):
    """被过滤通知的处理行为"""
    IGNORE = "ignore"           # 完全忽略，不记录
    SILENT = "silent"          # 静默通知（无声音，简单弹窗）
    QUEUE = "queue"            # 排队等待，在过滤等级改变后重新通知
    LOG_ONLY = "log_only"      # 只记录日志，不发送通知

@dataclass
class FilteredNotification:
    """被过滤的通知记录"""
    reminder_id: str
    original_level: NotificationLevel
    filtered_at: datetime
    filter_reason: str
    content_summary: str
    
@dataclass
class NotificationFilterConfig:
    """通知过滤配置"""
    enabled: bool = True
    min_level: NotificationLevel = NotificationLevel.LOW
    filtered_behavior: FilteredBehavior = FilteredBehavior.SILENT
    queue_max_age_hours: int = 24  # 队列中过滤通知的最大保留时间

class NotificationLevelFilter:
    """通知等级过滤器"""
    
    def __init__(self, config_path: str = "config.yaml", database: Optional[ReminderDatabase] = None):
        self.config_path = config_path
        self.database = database
        self.config = self._load_config()
        
        # 被过滤的通知队列
        self.filtered_queue: List[FilteredNotification] = []
        
        # 恢复模式：在恢复期间暂时允许所有通知通过
        self._restore_mode = False
        self._restored_ids = set()  # 记录刚恢复的通知ID，避免重复过滤
        
        # 回调函数列表，当过滤器等级被修改时调用
        self._level_change_callbacks = []
        
        logger.info(f"通知过滤器初始化: 最低等级={self.config.min_level.name}, 行为={self.config.filtered_behavior.value}")
    
    def add_level_change_callback(self, callback):
        """添加过滤器等级变更回调函数"""
        self._level_change_callbacks.append(callback)
    
    def remove_level_change_callback(self, callback):
        """移除过滤器等级变更回调函数"""
        if callback in self._level_change_callbacks:
            self._level_change_callbacks.remove(callback)
    
    def _notify_level_change(self, old_level: NotificationLevel, new_level: NotificationLevel, source: str = "unknown"):
        """通知所有回调函数过滤器等级已变更"""
        for callback in self._level_change_callbacks:
            try:
                callback(old_level, new_level, source)
            except Exception as e:
                logger.error(f"过滤器等级变更回调失败: {e}")

    def reload_config(self):
        """重新加载配置"""
        try:
            old_config = self.config
            self.config = self._load_config()
            
            if (old_config.min_level != self.config.min_level or 
                old_config.filtered_behavior != self.config.filtered_behavior):
                logger.info(f"过滤器配置已更新: 最低等级={self.config.min_level.name}, 行为={self.config.filtered_behavior.value}")
                
                # 如果过滤级别降低了，检查队列中是否有可以恢复的通知
                logger.info(f"比较过滤级别: 旧={old_config.min_level.name}({old_config.min_level.value}), 新={self.config.min_level.name}({self.config.min_level.value})")
                if old_config.min_level.value < self.config.min_level.value:
                    logger.info("过滤级别降低，尝试恢复队列通知...")
                    self._restore_queued_notifications()
                else:
                    logger.info("过滤级别未降低，跳过恢复")
                
        except Exception as e:
            logger.error(f"重新加载过滤器配置失败: {e}")
    
    def _restore_queued_notifications(self):
        """恢复队列中现在可以发送的通知"""
        if not self.database:
            return
            
        try:
            # 获取所有过滤队列中的项目
            queued_items = self.database.get_queue_items('filtered')
            restored_count = 0
            
            for item in queued_items:
                try:
                    # 获取原始提醒
                    reminder = self.database.get_reminder(item['reminder_id'])
                    if not reminder:
                        # 提醒不存在，清理队列项目
                        self.database.remove_from_queue(item['reminder_id'], 'filtered')
                        continue
                    
                    # 从队列数据中获取原始优先级
                    queue_data = item.get('queue_data', {})
                    original_level_str = queue_data.get('original_level', 'DEBUG')
                    
                    try:
                        original_level = NotificationLevel[original_level_str]
                    except (KeyError, AttributeError):
                        original_level = NotificationLevel.DEBUG
                    
                    # 检查原始优先级是否现在可以通过过滤器
                    if original_level <= self.config.min_level:
                        logger.info(f"恢复队列通知: {reminder.id} (原始级别: {original_level.name})")
                        
                        # 从队列中移除
                        self.database.remove_from_queue(reminder.id, 'filtered')
                        
                        # 重新触发通知（如果调度器可用）
                        # 对于已完成的提醒，我们需要重新激活它们
                        if reminder.status.value == 'completed':
                            # 重新激活提醒
                            reminder.status = ReminderStatus.ACTIVE
                            reminder.next_trigger = TimeZoneUtils.now_utc()  # 立即触发
                            self.database.save_reminder(reminder)
                            logger.info(f"重新激活已完成的提醒: {reminder.id}")
                        
                        # 从内存队列中移除对应项目
                        self.filtered_queue = [
                            f for f in self.filtered_queue 
                            if f.reminder_id != reminder.id
                        ]
                        
                        restored_count += 1
                        
                except Exception as e:
                    logger.error(f"恢复通知失败 {item['reminder_id']}: {e}")
            
            if restored_count > 0:
                logger.info(f"共恢复了 {restored_count} 个队列通知")
                
        except Exception as e:
            logger.error(f"恢复队列通知失败: {e}")
    
    def _load_config(self) -> NotificationFilterConfig:
        """加载过滤配置"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                if yaml:
                    config_data = yaml.safe_load(f)
                else:
                    # 如果没有 yaml，使用 json 作为后备
                    config_data = json.load(f)
            
            filter_config = config_data.get('notifications', {}).get('level_filter', {})
            
            return NotificationFilterConfig(
                enabled=filter_config.get('enabled', True),
                min_level=NotificationLevel[filter_config.get('min_level', 'LOW')],
                filtered_behavior=FilteredBehavior(filter_config.get('filtered_behavior', 'silent')),
                queue_max_age_hours=filter_config.get('queue_max_age_hours', 24)
            )
            
        except Exception as e:
            logger.warning(f"加载过滤配置失败，使用默认配置: {e}")
            return NotificationFilterConfig()
    
    def should_allow_notification(self, reminder: Reminder) -> bool:
        """检查通知是否应该被允许"""
        if not self.config.enabled:
            return True
            
        # 检查通知等级是否满足最低要求
        return reminder.priority <= self.config.min_level
    
    def should_allow_notification_by_level(self, level: NotificationLevel) -> bool:
        """根据通知级别检查是否应该被允许"""
        if not self.config.enabled:
            return True
            
        # 检查通知等级是否满足最低要求
        return level <= self.config.min_level
    
    def process_notification(self, reminder: Reminder) -> Dict[str, Any]:
        """
        处理通知请求
        
        Returns:
            Dict包含:
            - allow: bool - 是否允许正常通知
            - action: str - 处理动作
            - modified_reminder: Optional[Reminder] - 修改后的提醒对象（用于静默通知）
        """
        # 恢复模式：如果是刚恢复的通知，允许通过
        if self._restore_mode or reminder.id in self._restored_ids:
            if reminder.id in self._restored_ids:
                self._restored_ids.remove(reminder.id)  # 移除已处理的ID
                logger.info(f"恢复通知直接通过: {reminder.id}")
            return {
                'allow': True,
                'action': 'restored',
                'modified_reminder': reminder
            }
        
        if not self.config.enabled:
            return {
                'allow': True,
                'action': 'normal',
                'modified_reminder': reminder  # 返回原始提醒对象
            }
        
        if self.should_allow_notification(reminder):
            # 允许正常通知
            return {
                'allow': True,
                'action': 'normal',
                'modified_reminder': reminder  # 返回原始提醒对象
            }
        
        # 通知被过滤，根据配置处理
        logger.info(f"通知被过滤: {reminder.id} (等级: {reminder.priority.name} < 要求: {self.config.min_level.name})")
        
        if self.config.filtered_behavior == FilteredBehavior.IGNORE:
            return self._handle_ignore(reminder)
        elif self.config.filtered_behavior == FilteredBehavior.SILENT:
            return self._handle_silent(reminder)
        elif self.config.filtered_behavior == FilteredBehavior.QUEUE:
            return self._handle_queue(reminder)
        elif self.config.filtered_behavior == FilteredBehavior.LOG_ONLY:
            return self._handle_log_only(reminder)
        else:
            # 默认行为：忽略
            return self._handle_ignore(reminder)
    
    def _handle_ignore(self, reminder: Reminder) -> Dict[str, Any]:
        """处理忽略行为"""
        return {
            'allow': False,
            'action': 'ignore',
            'modified_reminder': None
        }
    
    def _handle_silent(self, reminder: Reminder) -> Dict[str, Any]:
        """处理静默通知行为"""
        # 创建静默版本的提醒
        silent_reminder = Reminder(
            id=f"{reminder.id}_silent",
            title=f"🔇 {reminder.title}",
            content=f"[静默通知] {reminder.content}",
            priority=NotificationLevel.LOW,  # 降低到最低等级
            tags=reminder.tags + ["静默通知"],
            custom_sound=None,  # 移除声音
            persistent_notification=False,  # 不持久化
            trigger_at=reminder.trigger_at,  # 保持原始触发时间
            status=reminder.status,  # 保持原始状态
            created_at=reminder.created_at,
            updated_at=TimeZoneUtils.now_utc()
        )
        
        return {
            'allow': True,
            'action': 'silent',
            'modified_reminder': silent_reminder
        }
    
    def _handle_queue(self, reminder: Reminder) -> Dict[str, Any]:
        """处理排队等待行为"""
        # 添加到过滤队列
        filtered_notification = FilteredNotification(
            reminder_id=reminder.id,
            original_level=reminder.priority,
            filtered_at=TimeZoneUtils.now_utc(),
            filter_reason=f"等级 {reminder.priority.name} 低于要求 {self.config.min_level.name}",
            content_summary=f"{reminder.title[:50]}..."
        )
        
        self.filtered_queue.append(filtered_notification)
        
        # 保存到数据库队列状态表
        if self.database:
            try:
                # 使用数据库的队列管理功能
                queue_data = {
                    'original_level': reminder.priority.name,
                    'filter_reason': filtered_notification.filter_reason,
                    'content_summary': filtered_notification.content_summary,
                    'filtered_at': filtered_notification.filtered_at.isoformat()
                }
                
                # 将过滤的通知添加到队列状态表
                success = self.database.add_to_queue(
                    reminder_id=reminder.id,
                    queue_type='filtered',
                    scheduled_time=reminder.trigger_at or TimeZoneUtils.now_utc(),
                    retry_count=0,
                    queue_data=queue_data
                )
                
                if success:
                    logger.debug(f"过滤通知已保存到数据库队列: {reminder.id}")
                else:
                    logger.warning(f"保存过滤通知到数据库失败: {reminder.id}")
                
                # 记录到通知日志
                self.database.log_notification(
                    reminder_id=f"{reminder.id}_filtered",
                    success=True,
                    error_message=f"通知已排队: {filtered_notification.filter_reason}",
                    retry_count=0
                )
            except Exception as e:
                logger.warning(f"记录过滤通知失败: {e}")
        
        logger.info(f"通知已加入过滤队列: {reminder.id}")
        
        return {
            'allow': False,
            'action': 'queue',
            'modified_reminder': None
        }
    
    def _handle_log_only(self, reminder: Reminder) -> Dict[str, Any]:
        """处理只记录日志行为"""
        logger.info(f"过滤通知 (仅记录): {reminder.id} - {reminder.title}")
        
        # 记录到数据库（如果可用）
        if self.database:
            try:
                self.database.log_notification(
                    reminder_id=f"{reminder.id}_logged",
                    success=True,
                    error_message=f"通知已记录但未发送: 等级过低",
                    retry_count=0
                )
            except Exception as e:
                logger.warning(f"记录过滤通知失败: {e}")
        
        return {
            'allow': False,
            'action': 'log_only',
            'modified_reminder': None
        }
    
    def update_filter_level(self, new_min_level: NotificationLevel, source: str = "manual") -> int:
        """
        更新过滤等级，并处理排队的通知
        
        Args:
            new_min_level: 新的最低等级
            source: 变更来源 ("manual", "quiet_hours", "system")
        
        Returns:
            int: 重新发送的通知数量
        """
        old_level = self.config.min_level
        self.config.min_level = new_min_level
        
        # 保存配置到文件
        self._save_config()
        
        logger.info(f"更新通知过滤等级: {old_level.name} -> {new_min_level.name} (来源: {source})")
        
        # 通知所有回调函数
        self._notify_level_change(old_level, new_min_level, source)
        
        # 如果新等级更宽松，处理排队的通知
        if new_min_level > old_level and self.config.filtered_behavior == FilteredBehavior.QUEUE:
            return self._process_queued_notifications()
        
        return 0
    
    def _process_queued_notifications(self) -> int:
        """处理排队的通知"""
        current_time = TimeZoneUtils.now_utc()
        processed_count = 0
        remaining_queue = []
        
        for filtered_notification in self.filtered_queue:
            # 检查是否过期
            age_hours = (current_time - filtered_notification.filtered_at).total_seconds() / 3600
            if age_hours > self.config.queue_max_age_hours:
                logger.debug(f"排队通知已过期: {filtered_notification.reminder_id}")
                continue
            
            # 检查是否现在可以发送
            if filtered_notification.original_level <= self.config.min_level:
                # 尝试重新发送
                if self.database:
                    try:
                        reminder = self.database.get_reminder(filtered_notification.reminder_id)
                        if reminder and reminder.status == ReminderStatus.ACTIVE:
                            # 这里需要调用通知器重新发送
                            # 实际实现中，这应该通过回调或事件系统处理
                            logger.info(f"重新发送排队通知: {filtered_notification.reminder_id}")
                            processed_count += 1
                            continue
                    except Exception as e:
                        logger.error(f"重新发送排队通知失败: {filtered_notification.reminder_id} - {e}")
            
            # 保留在队列中
            remaining_queue.append(filtered_notification)
        
        self.filtered_queue = remaining_queue
        
        if processed_count > 0:
            logger.info(f"重新发送了 {processed_count} 个排队通知")
        
        return processed_count
    
    def get_queue_status(self) -> Dict[str, Any]:
        """获取过滤队列状态"""
        current_time = TimeZoneUtils.now_utc()
        
        # 统计队列信息
        total_count = len(self.filtered_queue)
        level_counts = {}
        expired_count = 0
        
        for notification in self.filtered_queue:
            level_name = notification.original_level.name
            level_counts[level_name] = level_counts.get(level_name, 0) + 1
            
            age_hours = (current_time - notification.filtered_at).total_seconds() / 3600
            if age_hours > self.config.queue_max_age_hours:
                expired_count += 1
        
        return {
            'enabled': self.config.enabled,
            'current_min_level': self.config.min_level.name,
            'filtered_behavior': self.config.filtered_behavior.value,
            'queue_total': total_count,
            'queue_by_level': level_counts,
            'queue_expired': expired_count,
            'queue_max_age_hours': self.config.queue_max_age_hours
        }
    
    def restore_filtered_notifications(self) -> int:
        """手动恢复所有过滤队列中的通知"""
        if not self.database:
            logger.warning("数据库不可用，无法恢复队列通知")
            return 0
            
        try:
            queued_items = self.database.get_queue_items('filtered')
            restored_count = 0
            restored_ids = []
            
            for item in queued_items:
                try:
                    # 获取原始提醒
                    reminder = self.database.get_reminder(item['reminder_id'])
                    if not reminder:
                        # 提醒不存在，清理队列项目
                        self.database.remove_from_queue(item['reminder_id'], 'filtered')
                        continue
                    
                    # 强制恢复通知（不检查过滤级别）
                    logger.info(f"手动恢复队列通知: {reminder.id}")
                    
                    # 从队列中移除
                    self.database.remove_from_queue(reminder.id, 'filtered')
                    
                    # 重新激活提醒（如果已完成）
                    if reminder.status.value == 'completed':
                        reminder.status = ReminderStatus.ACTIVE
                        reminder.next_trigger = TimeZoneUtils.now_utc()  # 立即触发
                        self.database.save_reminder(reminder)
                        logger.info(f"重新激活已完成的提醒: {reminder.id}")
                        
                        # 标记为恢复的通知，避免被重新过滤
                        restored_ids.append(reminder.id)
                    
                    # 从内存队列中移除
                    self.filtered_queue = [
                        f for f in self.filtered_queue 
                        if f.reminder_id != reminder.id
                    ]
                    
                    restored_count += 1
                    
                except Exception as e:
                    logger.error(f"手动恢复通知失败 {item['reminder_id']}: {e}")
            
            # 将恢复的通知ID添加到特殊集合中
            self._restored_ids.update(restored_ids)
            
            logger.info(f"手动恢复了 {restored_count} 个队列通知")
            if restored_ids:
                logger.info(f"标记 {len(restored_ids)} 个通知为恢复状态，避免重新过滤")
                
            return restored_count
            
        except Exception as e:
            logger.error(f"手动恢复队列通知失败: {e}")
            return 0

    def cleanup_expired_queue(self) -> int:
        """清理过期的排队通知"""
        current_time = TimeZoneUtils.now_utc()
        initial_count = len(self.filtered_queue)
        
        self.filtered_queue = [
            notification for notification in self.filtered_queue
            if (current_time - notification.filtered_at).total_seconds() / 3600 <= self.config.queue_max_age_hours
        ]
        
        cleaned_count = initial_count - len(self.filtered_queue)
        
        if cleaned_count > 0:
            logger.info(f"清理了 {cleaned_count} 个过期的排队通知")
        
        return cleaned_count
    
    def set_filtered_behavior(self, behavior: FilteredBehavior):
        """设置过滤行为"""
        old_behavior = self.config.filtered_behavior
        self.config.filtered_behavior = behavior
        
        # 保存配置到文件
        self._save_config()
        
        logger.info(f"更新过滤行为: {old_behavior.value} -> {behavior.value}")
        
        # 如果从队列模式切换到其他模式，清空队列
        if old_behavior == FilteredBehavior.QUEUE and behavior != FilteredBehavior.QUEUE:
            cleared_count = len(self.filtered_queue)
            self.filtered_queue.clear()
            if cleared_count > 0:
                logger.info(f"清空了 {cleared_count} 个排队通知")
    
    def set_enabled(self, enabled: bool):
        """设置是否启用过滤器"""
        old_enabled = self.config.enabled
        self.config.enabled = enabled
        
        # 保存配置到文件
        self._save_config()
        
        logger.info(f"过滤器启用状态: {old_enabled} -> {enabled}")
    
    def _save_config(self):
        """保存过滤配置到文件 - 保留注释和格式"""
        try:
            # 读取原始文件内容
            with open(self.config_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            # 查找并更新specific配置行
            updated_lines = []
            in_level_filter_section = False
            notifications_section_found = False
            level_filter_section_found = False
            
            i = 0
            while i < len(lines):
                line = lines[i]
                stripped = line.strip()
                
                # 检查是否进入notifications部分
                if stripped.startswith('notifications:'):
                    notifications_section_found = True
                    updated_lines.append(line)
                elif notifications_section_found and stripped.startswith('level_filter:'):
                    level_filter_section_found = True
                    in_level_filter_section = True
                    updated_lines.append(line)
                elif in_level_filter_section and line.startswith('  ') and ':' in stripped:
                    # 在level_filter部分内的配置项
                    if 'min_level:' in stripped:
                        updated_lines.append(f"    min_level: {self.config.min_level.name}\n")
                    elif 'filtered_behavior:' in stripped:
                        updated_lines.append(f"    filtered_behavior: {self.config.filtered_behavior.value}\n")
                    elif 'enabled:' in stripped:
                        updated_lines.append(f"    enabled: {str(self.config.enabled).lower()}\n")
                    elif 'queue_max_age_hours:' in stripped:
                        updated_lines.append(f"    queue_max_age_hours: {self.config.queue_max_age_hours}\n")
                    else:
                        updated_lines.append(line)
                elif in_level_filter_section and not line.startswith('  '):
                    # 退出level_filter部分
                    in_level_filter_section = False
                    updated_lines.append(line)
                else:
                    updated_lines.append(line)
                
                i += 1
            
            # 如果没有找到level_filter部分，添加它
            if notifications_section_found and not level_filter_section_found:
                # 在notifications部分添加level_filter
                final_lines = []
                for i, line in enumerate(updated_lines):
                    final_lines.append(line)
                    if line.strip().startswith('notifications:'):
                        # 查找notifications部分的结束，插入level_filter
                        j = i + 1
                        while j < len(updated_lines) and (updated_lines[j].startswith('  ') or updated_lines[j].strip() == ''):
                            final_lines.append(updated_lines[j])
                            j += 1
                        
                        # 插入level_filter配置
                        final_lines.extend([
                            "  level_filter:\n",
                            f"    enabled: {str(self.config.enabled).lower()}\n",
                            f"    min_level: {self.config.min_level.name}\n", 
                            f"    filtered_behavior: {self.config.filtered_behavior.value}\n",
                            f"    queue_max_age_hours: {self.config.queue_max_age_hours}\n"
                        ])
                        
                        # 添加剩余行
                        final_lines.extend(updated_lines[j:])
                        break
                updated_lines = final_lines
            
            # 写回文件
            with open(self.config_path, 'w', encoding='utf-8') as f:
                f.writelines(updated_lines)
            
            logger.info(f"过滤配置已保存到: {self.config_path} (保留原格式)")
            
        except Exception as e:
            logger.error(f"保存过滤配置失败: {e}")
            # 备用方案：如果精确更新失败，使用原来的方法
            self._save_config_fallback()
    
    def _save_config_fallback(self):
        """备用的配置保存方法"""
        try:
            # 读取现有配置文件
            with open(self.config_path, 'r', encoding='utf-8') as f:
                if yaml:
                    config_data = yaml.safe_load(f)
                else:
                    config_data = json.load(f)
            
            # 确保notifications和level_filter部分存在
            if 'notifications' not in config_data:
                config_data['notifications'] = {}
            if 'level_filter' not in config_data['notifications']:
                config_data['notifications']['level_filter'] = {}
            
            # 更新过滤配置
            config_data['notifications']['level_filter'].update({
                'enabled': self.config.enabled,
                'min_level': self.config.min_level.name,
                'filtered_behavior': self.config.filtered_behavior.value,
                'queue_max_age_hours': self.config.queue_max_age_hours
            })
            
            # 写回文件
            with open(self.config_path, 'w', encoding='utf-8') as f:
                if yaml:
                    yaml.dump(config_data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
                else:
                    json.dump(config_data, f, indent=2, ensure_ascii=False)
            
            logger.warning(f"使用备用方法保存过滤配置: {self.config_path}")
            
        except Exception as e:
            logger.error(f"备用方法保存过滤配置也失败: {e}")
