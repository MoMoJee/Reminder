"""
HTTP Webhook 通知器
支持向远程服务发送提醒通知，实现多设备同步
"""

import json
import requests
import hashlib
import hmac
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from urllib.parse import urljoin
import uuid

from .models import Reminder, NotificationLevel, ReminderStatus
from .timezone_utils import TimeZoneUtils
from logger import logger


class WebhookNotifier:
    """HTTP Webhook 通知器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.enabled = config.get('enabled', False)
        self.base_url = config.get('base_url', '')
        self.api_key = config.get('api_key', '')
        self.secret_key = config.get('secret_key', '')  # 用于HMAC签名
        self.timeout = config.get('timeout', 30)
        self.retry_count = config.get('retry_count', 3)
        self.retry_delay = config.get('retry_delay', 5)  # 秒
        
        # 设备标识
        self.device_id = config.get('device_id') or self._generate_device_id()
        self.device_name = config.get('device_name', 'Windows-Reminder')
        
        # 请求头配置
        self.headers = {
            'Content-Type': 'application/json',
            'User-Agent': f'Smart-Reminder/2.0.0 ({self.device_name})',
            'X-Device-ID': self.device_id,
            'X-API-Key': self.api_key
        }
        
        logger.info(f"Webhook通知器初始化完成 - 设备ID: {self.device_id}")
    
    def _generate_device_id(self) -> str:
        """生成唯一设备ID"""
        import platform
        import getpass
        
        # 基于计算机名和用户名生成稳定的设备ID
        machine_info = f"{platform.node()}-{getpass.getuser()}"
        device_id = hashlib.md5(machine_info.encode()).hexdigest()[:16]
        return f"windows-{device_id}"
    
    def _sign_request(self, method: str, url: str, data: str = '') -> str:
        """生成请求签名"""
        if not self.secret_key:
            return ''
        
        timestamp = str(int(datetime.now().timestamp()))
        message = f"{method.upper()}|{url}|{data}|{timestamp}"
        signature = hmac.new(
            self.secret_key.encode(),
            message.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return f"{timestamp}.{signature}"
    
    def _make_request(self, method: str, endpoint: str, data: Optional[Dict] = None) -> Tuple[bool, Optional[Dict]]:
        """发送HTTP请求"""
        if not self.enabled:
            logger.debug("Webhook功能已禁用，跳过请求")
            return False, None
        
        url = urljoin(self.base_url, endpoint)
        json_data = json.dumps(data) if data else ''
        
        # 添加签名
        headers = self.headers.copy()
        if self.secret_key:
            headers['X-Signature'] = self._sign_request(method, url, json_data)
        
        for attempt in range(self.retry_count):
            try:
                logger.debug(f"发送Webhook请求: {method} {url} (尝试 {attempt + 1}/{self.retry_count})")
                
                response = requests.request(
                    method=method,
                    url=url,
                    headers=headers,
                    json=data,
                    timeout=self.timeout
                )
                
                response.raise_for_status()
                
                result = response.json() if response.content else {}
                logger.info(f"Webhook请求成功: {method} {url}")
                return True, result
                
            except requests.exceptions.RequestException as e:
                logger.warning(f"Webhook请求失败 (尝试 {attempt + 1}/{self.retry_count}): {e}")
                if attempt < self.retry_count - 1:
                    import time
                    time.sleep(self.retry_delay)
                else:
                    logger.error(f"Webhook请求最终失败: {method} {url}")
                    return False, None
        
        return False, None
    
    def send_reminder(self, reminder: Reminder) -> bool:
        """发送提醒到远程服务"""
        try:
            # 将提醒转换为API格式
            reminder_data = self._reminder_to_api_format(reminder)
            
            # 发送到远程服务
            success, response = self._make_request('POST', '/api/reminders', reminder_data)
            
            if success:
                logger.info(f"提醒已发送到远程服务: {reminder.title} ({reminder.id})")
                
                # 如果远程服务返回了ID，可以保存用于后续同步
                if response and 'remote_id' in response:
                    reminder.metadata = reminder.metadata or {}
                    reminder.metadata['remote_id'] = response['remote_id']
                    reminder.metadata['last_sync'] = TimeZoneUtils.now_utc().isoformat()
                
                return True
            else:
                logger.error(f"发送提醒到远程服务失败: {reminder.title}")
                return False
                
        except Exception as e:
            logger.error(f"发送Webhook通知异常: {e}")
            return False
    
    def update_reminder(self, reminder: Reminder) -> bool:
        """更新远程服务中的提醒"""
        try:
            # 检查是否有远程ID
            remote_id = reminder.metadata.get('remote_id') if reminder.metadata else None
            if not remote_id:
                logger.warning(f"提醒 {reminder.id} 没有远程ID，尝试创建新的")
                return self.send_reminder(reminder)
            
            # 将提醒转换为API格式
            reminder_data = self._reminder_to_api_format(reminder)
            
            # 更新远程服务
            success, response = self._make_request('PUT', f'/api/reminders/{remote_id}', reminder_data)
            
            if success:
                logger.info(f"提醒已更新到远程服务: {reminder.title}")
                if reminder.metadata:
                    reminder.metadata['last_sync'] = TimeZoneUtils.now_utc().isoformat()
                return True
            else:
                logger.error(f"更新远程提醒失败: {reminder.title}")
                return False
                
        except Exception as e:
            logger.error(f"更新远程提醒异常: {e}")
            return False
    
    def delete_reminder(self, reminder: Reminder) -> bool:
        """从远程服务删除提醒"""
        try:
            remote_id = reminder.metadata.get('remote_id') if reminder.metadata else None
            if not remote_id:
                logger.debug(f"提醒 {reminder.id} 没有远程ID，跳过删除")
                return True
            
            success, _ = self._make_request('DELETE', f'/api/reminders/{remote_id}')
            
            if success:
                logger.info(f"提醒已从远程服务删除: {reminder.title}")
                return True
            else:
                logger.error(f"删除远程提醒失败: {reminder.title}")
                return False
                
        except Exception as e:
            logger.error(f"删除远程提醒异常: {e}")
            return False
    
    def fetch_reminders(self, since: Optional[datetime] = None) -> List[Dict]:
        """从远程服务获取提醒列表"""
        try:
            endpoint = '/api/reminders'
            params = {}
            
            # 添加时间过滤参数
            if since:
                params['since'] = since.isoformat()
            
            # 添加设备过滤，避免获取自己发送的提醒
            params['exclude_device'] = self.device_id
            
            if params:
                from urllib.parse import urlencode
                endpoint += '?' + urlencode(params)
            
            success, response = self._make_request('GET', endpoint)
            
            if success and response:
                reminders = response.get('reminders', [])
                logger.info(f"从远程服务获取到 {len(reminders)} 个提醒")
                return reminders
            else:
                logger.error("获取远程提醒失败")
                return []
                
        except Exception as e:
            logger.error(f"获取远程提醒异常: {e}")
            return []
    
    def test_connection(self) -> Tuple[bool, str]:
        """测试连接状态"""
        try:
            success, response = self._make_request('GET', '/api/health')
            
            if success:
                server_info = response.get('server', 'Unknown') if response else 'Unknown'
                return True, f"连接成功 - 服务器: {server_info}"
            else:
                return False, "连接失败 - 无法访问远程服务"
                
        except Exception as e:
            return False, f"连接测试异常: {e}"
    
    def _reminder_to_api_format(self, reminder: Reminder) -> Dict:
        """将提醒对象转换为API格式"""
        data = {
            'id': reminder.id,
            'title': reminder.title,
            'content': reminder.content,
            'tags': reminder.tags,
            'priority': reminder.priority.name,
            'status': reminder.status.value,
            'created_at': reminder.created_at.isoformat(),
            'updated_at': reminder.updated_at.isoformat(),
            
            # 设备信息
            'device_id': self.device_id,
            'device_name': self.device_name,
            'sync_timestamp': TimeZoneUtils.now_utc().isoformat(),
            
            # 时间信息
            'trigger_at': reminder.trigger_at.isoformat() if reminder.trigger_at else None,
            'duration_seconds': reminder.duration_seconds,
            'countdown_start': reminder.countdown_start.isoformat() if reminder.countdown_start else None,
            
            # RRULE信息
            'rrule': reminder.rrule,
            'rrule_info': self._rrule_info_to_dict(reminder.rrule_info) if reminder.rrule_info else None,
            
            # 时区信息
            'timezone_handling': reminder.timezone_handling.value if reminder.timezone_handling else None,
            'specific_timezone': reminder.specific_timezone,
            
            # 其他配置
            'miss_policy': reminder.miss_policy.value if reminder.miss_policy else None,
            'quiet_hours_behavior': reminder.quiet_hours_behavior.value if reminder.quiet_hours_behavior else None,
            'max_retries': reminder.max_retries,
            
            # 元数据
            'metadata': reminder.metadata or {}
        }
        
        return data
    
    def _rrule_info_to_dict(self, rrule_info) -> Dict:
        """将RRuleInfo转换为字典"""
        if not rrule_info:
            return {}
        
        return {
            'rule_string': rrule_info.rule_string,
            'complexity': rrule_info.complexity.name,
            'estimated_occurrences': rrule_info.estimated_occurrences,
            'next_occurrences_cache': [dt.isoformat() for dt in rrule_info.next_occurrences_cache],
            'cache_expires_at': rrule_info.cache_expires_at.isoformat() if rrule_info.cache_expires_at else None,
            'parse_errors': rrule_info.parse_errors
        }
