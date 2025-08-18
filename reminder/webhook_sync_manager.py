"""
Webhook 同步管理器
负责多设备间的提醒同步，包括冲突解决和重复检测
"""

import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Set, Any
from dataclasses import asdict

from .models import Reminder, ReminderStatus, NotificationLevel, TimeZoneHandling, RRuleInfo, RRuleComplexity
from .database import ReminderDatabase
from .webhook_notifier import WebhookNotifier
from .timezone_utils import TimeZoneUtils
from logger import logger


class WebhookSyncManager:
    """Webhook 同步管理器"""
    
    def __init__(self, database: ReminderDatabase, webhook_notifier: WebhookNotifier):
        self.db = database
        self.webhook = webhook_notifier
        self.sync_lock = False  # 防止并发同步
        
        # 同步配置
        self.sync_interval = 300  # 5分钟同步一次
        self.conflict_resolution = 'latest_wins'  # 冲突解决策略
        self.max_sync_age = timedelta(days=30)  # 最大同步时间范围
        
        logger.info("Webhook同步管理器初始化完成")
    
    def sync_reminders(self, force: bool = False) -> Dict[str, int]:
        """同步提醒 - 双向同步"""
        if self.sync_lock and not force:
            logger.debug("同步正在进行中，跳过本次同步")
            return {'uploaded': 0, 'downloaded': 0, 'conflicts': 0, 'errors': 0}
        
        self.sync_lock = True
        stats = {'uploaded': 0, 'downloaded': 0, 'conflicts': 0, 'errors': 0}
        
        try:
            logger.info("开始同步提醒...")
            
            # 1. 上传本地修改的提醒
            upload_stats = self._upload_local_changes()
            stats['uploaded'] = upload_stats['success']
            stats['errors'] += upload_stats['errors']
            
            # 2. 下载远程提醒
            download_stats = self._download_remote_changes()
            stats['downloaded'] = download_stats['success']
            stats['conflicts'] = download_stats['conflicts']
            stats['errors'] += download_stats['errors']
            
            # 3. 更新最后同步时间
            self._update_last_sync_time()
            
            logger.info(f"同步完成 - 上传: {stats['uploaded']}, 下载: {stats['downloaded']}, "
                       f"冲突: {stats['conflicts']}, 错误: {stats['errors']}")
            
        except Exception as e:
            logger.error(f"同步过程异常: {e}")
            stats['errors'] += 1
        finally:
            self.sync_lock = False
        
        return stats
    
    def _upload_local_changes(self) -> Dict[str, int]:
        """上传本地修改的提醒"""
        stats = {'success': 0, 'errors': 0}
        
        try:
            # 获取需要同步的本地提醒
            local_reminders = self._get_local_changes_for_sync()
            
            for reminder in local_reminders:
                try:
                    # 根据远程ID决定是创建还是更新
                    remote_id = reminder.metadata.get('remote_id') if reminder.metadata else None
                    
                    if reminder.status == ReminderStatus.DELETED:
                        # 删除远程提醒
                        if remote_id:
                            success = self.webhook.delete_reminder(reminder)
                            if success:
                                stats['success'] += 1
                            else:
                                stats['errors'] += 1
                    elif remote_id:
                        # 更新远程提醒
                        success = self.webhook.update_reminder(reminder)
                        if success:
                            stats['success'] += 1
                            self._mark_reminder_synced(reminder)
                        else:
                            stats['errors'] += 1
                    else:
                        # 创建新的远程提醒
                        success = self.webhook.send_reminder(reminder)
                        if success:
                            stats['success'] += 1
                            self._mark_reminder_synced(reminder)
                            # 保存更新后的提醒（包含remote_id）
                            self.db.save_reminder(reminder)
                        else:
                            stats['errors'] += 1
                            
                except Exception as e:
                    logger.error(f"上传提醒失败 {reminder.id}: {e}")
                    stats['errors'] += 1
        
        except Exception as e:
            logger.error(f"获取本地变更失败: {e}")
            stats['errors'] += 1
        
        return stats
    
    def _download_remote_changes(self) -> Dict[str, int]:
        """下载远程提醒变更"""
        stats = {'success': 0, 'conflicts': 0, 'errors': 0}
        
        try:
            # 获取最后同步时间
            last_sync = self._get_last_sync_time()
            
            # 从远程服务获取提醒
            remote_reminders = self.webhook.fetch_reminders(since=last_sync)
            
            for remote_data in remote_reminders:
                try:
                    # 转换远程数据为本地Reminder对象
                    remote_reminder = self._api_format_to_reminder(remote_data)
                    
                    # 检查本地是否已存在
                    existing_reminder = self._find_existing_reminder(remote_reminder, remote_data)
                    
                    if existing_reminder:
                        # 处理冲突
                        conflict_resolved = self._resolve_conflict(existing_reminder, remote_reminder, remote_data)
                        if conflict_resolved:
                            stats['success'] += 1
                        else:
                            stats['conflicts'] += 1
                    else:
                        # 新提醒，直接添加
                        self._import_remote_reminder(remote_reminder, remote_data)
                        stats['success'] += 1
                        
                except Exception as e:
                    logger.error(f"处理远程提醒失败: {e}")
                    stats['errors'] += 1
        
        except Exception as e:
            logger.error(f"下载远程变更失败: {e}")
            stats['errors'] += 1
        
        return stats
    
    def _get_local_changes_for_sync(self) -> List[Reminder]:
        """获取需要同步的本地变更"""
        try:
            # 获取所有活跃的提醒
            all_reminders = self.db.get_all_reminders()
            
            # 过滤需要同步的提醒
            sync_needed = []
            for reminder in all_reminders:
                if self._needs_sync(reminder):
                    sync_needed.append(reminder)
            
            return sync_needed
            
        except Exception as e:
            logger.error(f"获取本地变更失败: {e}")
            return []
    
    def _needs_sync(self, reminder: Reminder) -> bool:
        """检查提醒是否需要同步"""
        if not reminder.metadata:
            # 没有元数据，说明是新创建的
            return True
        
        last_sync = reminder.metadata.get('last_sync')
        if not last_sync:
            return True
        
        try:
            last_sync_time = datetime.fromisoformat(last_sync)
            # 如果更新时间晚于最后同步时间，需要同步
            return reminder.updated_at > last_sync_time
        except (ValueError, TypeError):
            return True
    
    def _mark_reminder_synced(self, reminder: Reminder):
        """标记提醒已同步"""
        if not reminder.metadata:
            reminder.metadata = {}
        reminder.metadata['last_sync'] = TimeZoneUtils.now_utc().isoformat()
    
    def _find_existing_reminder(self, remote_reminder: Reminder, remote_data: Dict) -> Optional[Reminder]:
        """查找已存在的本地提醒"""
        # 1. 通过remote_id查找
        remote_id = remote_data.get('id')
        if remote_id:
            local_reminders = self.db.get_all_reminders()
            for reminder in local_reminders:
                if (reminder.metadata and 
                    reminder.metadata.get('remote_id') == remote_id):
                    return reminder
        
        # 2. 通过本地ID查找（如果远程数据包含本地ID）
        local_id = remote_data.get('original_local_id')
        if local_id:
            try:
                return self.db.get_reminder(local_id)
            except:
                pass
        
        # 3. 通过标题和时间匹配（模糊匹配）
        return self._find_similar_reminder(remote_reminder)
    
    def _find_similar_reminder(self, remote_reminder: Reminder) -> Optional[Reminder]:
        """通过相似度查找可能重复的提醒"""
        local_reminders = self.db.get_all_reminders()
        
        for local_reminder in local_reminders:
            # 标题完全匹配
            if local_reminder.title == remote_reminder.title:
                # 时间相近（允许1分钟误差）
                if (local_reminder.trigger_at and remote_reminder.trigger_at and
                    abs((local_reminder.trigger_at - remote_reminder.trigger_at).total_seconds()) < 60):
                    return local_reminder
                
                # RRULE匹配
                if (local_reminder.rrule and remote_reminder.rrule and
                    local_reminder.rrule == remote_reminder.rrule):
                    return local_reminder
        
        return None
    
    def _resolve_conflict(self, local_reminder: Reminder, remote_reminder: Reminder, remote_data: Dict) -> bool:
        """解决同步冲突"""
        try:
            # 获取时间戳进行比较
            local_updated = local_reminder.updated_at
            remote_updated = datetime.fromisoformat(remote_data.get('updated_at', ''))
            
            if self.conflict_resolution == 'latest_wins':
                # 最新更新获胜
                if remote_updated > local_updated:
                    logger.info(f"冲突解决：使用远程版本 {local_reminder.id}")
                    self._update_local_from_remote(local_reminder, remote_reminder, remote_data)
                    return True
                else:
                    logger.info(f"冲突解决：保持本地版本 {local_reminder.id}")
                    # 需要上传本地版本
                    return True
            
            elif self.conflict_resolution == 'manual':
                # 手动解决（暂时使用本地版本）
                logger.warning(f"检测到冲突，需要手动解决: {local_reminder.id}")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"解决冲突失败: {e}")
            return False
    
    def _update_local_from_remote(self, local_reminder: Reminder, remote_reminder: Reminder, remote_data: Dict):
        """用远程数据更新本地提醒"""
        # 保留本地ID
        original_id = local_reminder.id
        
        # 更新字段
        local_reminder.title = remote_reminder.title
        local_reminder.content = remote_reminder.content
        local_reminder.tags = remote_reminder.tags
        local_reminder.priority = remote_reminder.priority
        local_reminder.trigger_at = remote_reminder.trigger_at
        local_reminder.rrule = remote_reminder.rrule
        local_reminder.status = remote_reminder.status
        local_reminder.updated_at = TimeZoneUtils.now_utc()
        
        # 更新同步元数据
        if not local_reminder.metadata:
            local_reminder.metadata = {}
        local_reminder.metadata['remote_id'] = remote_data.get('id')
        local_reminder.metadata['last_sync'] = TimeZoneUtils.now_utc().isoformat()
        
        # 保存到数据库
        self.db.save_reminder(local_reminder)
    
    def _import_remote_reminder(self, remote_reminder: Reminder, remote_data: Dict):
        """导入远程提醒到本地"""
        # 设置同步元数据
        if not remote_reminder.metadata:
            remote_reminder.metadata = {}
        remote_reminder.metadata['remote_id'] = remote_data.get('id')
        remote_reminder.metadata['last_sync'] = TimeZoneUtils.now_utc().isoformat()
        remote_reminder.metadata['imported_from'] = remote_data.get('device_name', 'Unknown')
        
        # 保存到本地数据库
        self.db.save_reminder(remote_reminder)
        logger.info(f"导入远程提醒: {remote_reminder.title} ({remote_reminder.id})")
    
    def _api_format_to_reminder(self, data: Dict) -> Reminder:
        """将API格式数据转换为Reminder对象"""
        # 解析时间字段
        trigger_at = None
        if data.get('trigger_at'):
            trigger_at = datetime.fromisoformat(data['trigger_at'])
        
        countdown_start = None
        if data.get('countdown_start'):
            countdown_start = datetime.fromisoformat(data['countdown_start'])
        
        created_at = TimeZoneUtils.now_utc()
        if data.get('created_at'):
            created_at = datetime.fromisoformat(data['created_at'])
        
        updated_at = TimeZoneUtils.now_utc()
        if data.get('updated_at'):
            updated_at = datetime.fromisoformat(data['updated_at'])
        
        # 解析duration
        duration = None
        if data.get('duration_seconds'):
            duration = timedelta(seconds=data['duration_seconds'])
        
        # 解析枚举字段
        priority = NotificationLevel.NORMAL
        if data.get('priority'):
            try:
                priority = getattr(NotificationLevel, data['priority'])
            except AttributeError:
                pass
        
        status = ReminderStatus.ACTIVE
        if data.get('status'):
            try:
                status = ReminderStatus(data['status'])
            except ValueError:
                pass
        
        # 解析RRuleInfo
        rrule_info = None
        if data.get('rrule_info'):
            rrule_info = self._dict_to_rrule_info(data['rrule_info'])
        
        # 创建Reminder对象
        reminder = Reminder(
            title=data.get('title', ''),
            content=data.get('content', ''),
            tags=data.get('tags', []),
            priority=priority,
            status=status,
            trigger_at=trigger_at,
            duration=duration,
            countdown_start=countdown_start,
            rrule=data.get('rrule'),
            rrule_info=rrule_info,
            created_at=created_at,
            updated_at=updated_at,
            metadata=data.get('metadata', {})
        )
        
        return reminder
    
    def _dict_to_rrule_info(self, data: Dict) -> Optional[RRuleInfo]:
        """将字典转换为RRuleInfo对象"""
        if not data:
            return None
        
        try:
            return RRuleInfo(
                rule_string=data.get('rule_string', ''),
                complexity=RRuleComplexity[data.get('complexity', 'SIMPLE')],
                estimated_occurrences=data.get('estimated_occurrences'),
                next_occurrences_cache=[
                    datetime.fromisoformat(dt) for dt in data.get('next_occurrences_cache', [])
                ],
                cache_expires_at=datetime.fromisoformat(data['cache_expires_at']) if data.get('cache_expires_at') else None,
                parse_errors=data.get('parse_errors', [])
            )
        except Exception as e:
            logger.error(f"解析RRuleInfo失败: {e}")
            return None
    
    def _get_last_sync_time(self) -> Optional[datetime]:
        """获取最后同步时间"""
        # 可以从配置文件或数据库中读取
        # 暂时返回30天前
        return TimeZoneUtils.now_utc() - self.max_sync_age
    
    def _update_last_sync_time(self):
        """更新最后同步时间"""
        # 可以保存到配置文件或数据库中
        # 暂时只记录日志
        logger.debug(f"更新最后同步时间: {TimeZoneUtils.now_utc()}")
    
    def get_sync_status(self) -> Dict[str, Any]:
        """获取同步状态"""
        try:
            # 测试连接
            connection_ok, connection_msg = self.webhook.test_connection()
            
            # 统计本地提醒
            all_reminders = self.db.get_all_reminders()
            synced_count = sum(1 for r in all_reminders if r.metadata and r.metadata.get('remote_id'))
            pending_count = sum(1 for r in all_reminders if self._needs_sync(r))
            
            return {
                'connection_status': 'connected' if connection_ok else 'disconnected',
                'connection_message': connection_msg,
                'total_reminders': len(all_reminders),
                'synced_reminders': synced_count,
                'pending_sync': pending_count,
                'last_sync': self._get_last_sync_time(),
                'sync_in_progress': self.sync_lock
            }
        except Exception as e:
            logger.error(f"获取同步状态失败: {e}")
            return {
                'connection_status': 'error',
                'connection_message': str(e),
                'total_reminders': 0,
                'synced_reminders': 0,
                'pending_sync': 0,
                'last_sync': None,
                'sync_in_progress': False
            }
