"""
全局时区管理器
提供统一的时区配置和管理功能
"""

from datetime import datetime, timezone
from typing import Optional
import platform
from logger import logger

class TimezoneError(Exception):
    """时区相关错误"""
    pass

class GlobalTimezoneManager:
    """全局时区管理器"""
    
    _instance = None
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if not self._initialized:
            self._config = None
            self._application_timezone: str = "Asia/Shanghai"  # 默认值
            self._system_timezone: str = "UTC"  # 默认值
            self._consistency_check = True
            self._mismatch_behavior = 'warn'
            self._allow_override = True
            self._show_offset_in_logs = True
            GlobalTimezoneManager._initialized = True
    
    def initialize(self, config_manager):
        """
        初始化时区管理器
        
        Args:
            config_manager: 配置管理器实例
        """
        try:
            self._config = config_manager
            
            # 加载配置
            tz_config = config_manager.get_nested_config('timezone', {})
            self._application_timezone = tz_config.get('application_timezone', 'Asia/Shanghai')
            self._consistency_check = tz_config.get('consistency_check', True)
            self._mismatch_behavior = tz_config.get('mismatch_behavior', 'warn')
            self._allow_override = tz_config.get('allow_override', True)
            self._show_offset_in_logs = tz_config.get('show_offset_in_logs', True)
            
            # 获取系统时区
            self._system_timezone = self._detect_system_timezone()
            
            # 验证配置的应用时区
            if not self._validate_timezone(self._application_timezone):
                raise TimezoneError(f"无效的应用时区配置: {self._application_timezone}")
            
            # 执行一致性检查
            if self._consistency_check:
                self._perform_consistency_check()
                
            # 记录初始化信息
            if self._show_offset_in_logs:
                app_offset = self._get_timezone_offset_display(self._application_timezone)
                sys_offset = self._get_timezone_offset_display(self._system_timezone)
                logger.info(f"时区管理器初始化完成:")
                logger.info(f"  应用时区: {self._application_timezone} ({app_offset})")
                logger.info(f"  系统时区: {self._system_timezone} ({sys_offset})")
            
        except Exception as e:
            logger.error(f"时区管理器初始化失败: {e}")
            raise TimezoneError(f"时区管理器初始化失败: {e}")
    
    def _detect_system_timezone(self) -> str:
        """检测系统时区"""
        try:
            # 获取系统本地时区
            local_tz = datetime.now().astimezone().tzinfo
            
            # 尝试获取时区名称
            if hasattr(local_tz, 'zone'):
                # pytz时区对象
                zone_name = getattr(local_tz, 'zone', None)
                if zone_name:
                    return str(zone_name)
            elif hasattr(local_tz, 'key'):
                # zoneinfo时区对象
                key_name = getattr(local_tz, 'key', None)
                if key_name:
                    return str(key_name)
            
            # Windows系统时区，尝试转换
            return self._convert_windows_timezone(local_tz)
                
        except Exception as e:
            logger.warning(f"无法检测系统时区，使用默认值: {e}")
            return "UTC"
    
    def _convert_windows_timezone(self, tz_info) -> str:
        """转换Windows时区为标准时区名称"""
        try:
            # 常见Windows时区映射
            windows_tz_map = {
                'China Standard Time': 'Asia/Shanghai',
                'UTC': 'UTC',
                'GMT Standard Time': 'Europe/London',
                'Eastern Standard Time': 'America/New_York',
                'Pacific Standard Time': 'America/Los_Angeles',
            }
            
            # 尝试通过偏移量判断
            offset = tz_info.utcoffset(datetime.now())
            if offset:
                total_seconds = int(offset.total_seconds())
                if total_seconds == 28800:  # +8小时
                    return 'Asia/Shanghai'
                elif total_seconds == 0:  # UTC
                    return 'UTC'
            
            return 'UTC'  # 默认返回UTC
            
        except Exception:
            return 'UTC'
    
    def _validate_timezone(self, timezone_str: str) -> bool:
        """验证时区字符串是否有效"""
        if not timezone_str:
            return False
            
        if timezone_str.upper() == 'UTC':
            return True
            
        try:
            # 尝试使用zoneinfo (Python 3.9+)
            try:
                import zoneinfo
                zoneinfo.ZoneInfo(timezone_str)
                return True
            except ImportError:
                # 使用pytz作为备选
                import pytz
                pytz.timezone(timezone_str)
                return True
        except Exception:
            return False
    
    def _perform_consistency_check(self):
        """执行时区一致性检查"""
        if self._application_timezone != self._system_timezone:
            message = (f"时区不匹配: 应用配置={self._application_timezone}, "
                      f"系统时区={self._system_timezone}")
            
            if self._mismatch_behavior == 'warn':
                logger.warning(message)
                logger.warning("建议：确保系统时区与应用配置一致，或在配置中设置 mismatch_behavior: 'ignore'")
            elif self._mismatch_behavior == 'error':
                raise TimezoneError(message)
            # 'ignore' 不做任何处理
    
    def _get_timezone_offset_display(self, timezone_str: str) -> str:
        """获取时区偏移显示"""
        try:
            if timezone_str.upper() == 'UTC':
                return "UTC+00:00"
                
            # 创建时区对象
            try:
                import zoneinfo
                tz = zoneinfo.ZoneInfo(timezone_str)
            except ImportError:
                import pytz
                tz = pytz.timezone(timezone_str)
            
            # 获取当前时间的偏移
            offset = tz.utcoffset(datetime.now())
            if offset is None:
                return "未知偏移"
                
            total_seconds = int(offset.total_seconds())
            hours, remainder = divmod(abs(total_seconds), 3600)
            minutes = remainder // 60
            sign = '+' if total_seconds >= 0 else '-'
            
            return f"UTC{sign}{hours:02d}:{minutes:02d}"
            
        except Exception:
            return "未知偏移"
    
    def get_application_timezone(self) -> str:
        """获取应用时区"""
        return self._application_timezone
    
    def get_system_timezone(self) -> str:
        """获取系统时区"""
        return self._system_timezone
    
    def get_effective_timezone(self, module_timezone: Optional[str] = None) -> str:
        """
        获取有效时区（按优先级）
        
        Args:
            module_timezone: 模块指定的时区
            
        Returns:
            有效的时区字符串
        """
        if module_timezone and self._allow_override:
            if self._validate_timezone(module_timezone):
                return module_timezone
            else:
                logger.warning(f"模块指定的时区无效: {module_timezone}, 使用应用时区")
        
        return self._application_timezone
    
    def is_consistency_check_enabled(self) -> bool:
        """是否启用一致性检查"""
        return self._consistency_check
    
    def get_timezone_info(self) -> dict:
        """获取时区信息摘要"""
        return {
            'application_timezone': self._application_timezone,
            'system_timezone': self._system_timezone,
            'consistency_check': self._consistency_check,
            'mismatch_behavior': self._mismatch_behavior,
            'allow_override': self._allow_override,
            'is_consistent': self._application_timezone == self._system_timezone
        }


# 全局单例实例
_global_timezone_manager = GlobalTimezoneManager()

def get_global_timezone_manager() -> GlobalTimezoneManager:
    """获取全局时区管理器实例"""
    return _global_timezone_manager

def get_application_timezone() -> str:
    """快捷方法：获取应用时区"""
    return _global_timezone_manager.get_application_timezone()

def get_effective_timezone(module_timezone: Optional[str] = None) -> str:
    """快捷方法：获取有效时区"""
    return _global_timezone_manager.get_effective_timezone(module_timezone)
