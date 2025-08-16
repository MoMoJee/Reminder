"""
配置管理器 - 统一处理配置文件加载和验证
"""

import yaml
from ruamel.yaml import YAML
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass

from logger import logger

@dataclass
class AppConfig:
    """应用配置"""
    name: str = "智能提醒器"
    version: str = "0.1.10"
    author: str = "MoMoJee"
    startup_delay: int = 5

@dataclass
class DatabaseConfig:
    """数据库配置"""
    path: str = "data/reminders.sqlite"
    backup_enabled: bool = True
    backup_interval: str = "24h"

@dataclass
class NotificationConfig:
    """通知配置"""
    default_level: str = "NORMAL"
    win11_integration: bool = True
    windows_toast_enabled: bool = False
    powershell_fallback: bool = True
    persistent_critical: bool = True
    group_by_tag: bool = True
    duration_by_priority: Optional[Dict[str, int]] = None
    win11_features: Optional[Dict[str, bool]] = None
    
    # 🆕 新增格式配置
    format: Optional[Dict[str, Any]] = None

    def __post_init__(self):
        if self.duration_by_priority is None:
            self.duration_by_priority = {
                "CRITICAL": 30,
                "HIGH": 20,
                "NORMAL": 10,
                "LOW": 8,
                "DEBUG": 5
            }
        if self.win11_features is None:
            self.win11_features = {
                "quick_actions": True,
                "adaptive_layout": True,
                "focus_assist_aware": True,
                "notification_sounds": True
            }
        if self.format is None:
            self.format = {
                "show_original_time": True,
                "show_delay_info": True,
                "show_queue_status": True,
                "time_format": "%H:%M",
                "confirmation_prompt": {
                    "enabled": True,
                    "text": "💡 提示：如果您看到这个通知，请点击确认收到",
                    "only_for_priorities": ["CRITICAL", "HIGH"]
                },
                "priority_icons": {
                    "CRITICAL": "🚨",
                    "HIGH": "⚠️",
                    "NORMAL": "🔔",
                    "LOW": "ℹ️",
                    "DEBUG": "🔧"
                },
                "status_tags": {
                    "from_queue": "[队列恢复]",
                    "delayed": "[延迟触发]",
                    "daemon_offline": "[离线新增]",
                    "pre_alert": "[提前提醒]"
                }
            }

@dataclass
class SchedulerConfig:
    """调度器配置"""
    max_sleep_duration: int = 3600
    min_sleep_duration: float = 0.1
    reload_on_startup: bool = True
    rrule_calculation_threads: int = 2

@dataclass
class LoggingConfig:
    """日志配置"""
    level: str = "INFO"
    file: str = "reminder.log"
    max_size: str = "10MB"
    backup_count: int = 5
    detailed_logging: Optional[Dict[str, bool]] = None

    def __post_init__(self):
        if self.detailed_logging is None:
            self.detailed_logging = {
                "rrule_calculation": False,
                "notification_delivery": True,
                "quiet_hours_logic": True
            }

@dataclass
class SystemConfig:
    """系统配置"""
    windows_service: bool = False
    startup_registry: bool = False
    process_priority: str = "BELOW_NORMAL"
    windows_features: Optional[Dict[str, bool]] = None

    def __post_init__(self):
        if self.windows_features is None:
            self.windows_features = {
                "focus_assist_detection": True,
                "battery_saver_detection": True,
                "presentation_mode_detection": True
            }

class ConfigManager:
    """配置管理器"""

    def __init__(self, config_path: str = "config.yaml"):
        self.config_path = Path(config_path)
        self._raw_config: Dict[str, Any] = {}
        
        # 初始化 ruamel.yaml 用于保留注释和格式
        self.yaml_processor = None
        try:
            from ruamel.yaml import YAML
            self.yaml_processor = YAML()
            self.yaml_processor.preserve_quotes = True
            self.yaml_processor.width = 4096
        except ImportError:
            self.yaml_processor = None
            logger.warning("ruamel.yaml 未安装，将使用 PyYAML（不保留注释）")
        
        # 初始化为默认值，确保不为None
        self._app_config = AppConfig()
        self._database_config = DatabaseConfig()
        self._notification_config = NotificationConfig()
        self._scheduler_config = SchedulerConfig()
        self._logging_config = LoggingConfig()
        self._system_config = SystemConfig()
        
        self.load_config()

    def load_config(self) -> bool:
        """加载配置文件"""
        try:
            if not self.config_path.exists():
                logger.warning(f"配置文件不存在: {self.config_path}，使用默认配置")
                self._raw_config = {}
                self._init_default_configs()
                return False

            with open(self.config_path, 'r', encoding='utf-8') as f:
                if self.yaml_processor:
                    # 使用 ruamel.yaml 加载（保留注释）
                    self._raw_config = self.yaml_processor.load(f) or {}
                else:
                    # 使用 PyYAML 加载
                    self._raw_config = yaml.safe_load(f) or {}

            self._init_configs_from_raw()
            logger.info(f"配置文件加载成功: {self.config_path}")
            return True

        except Exception as e:
            logger.error(f"加载配置文件失败: {e}")
            self._raw_config = {}
            self._init_default_configs()
            return False

    def _init_default_configs(self):
        """初始化默认配置"""
        self._app_config = AppConfig()
        self._database_config = DatabaseConfig()
        self._notification_config = NotificationConfig()
        self._scheduler_config = SchedulerConfig()
        self._logging_config = LoggingConfig()
        self._system_config = SystemConfig()

    def _init_configs_from_raw(self):
        """从原始配置数据初始化各个配置对象"""
        # App配置
        app_data = self._raw_config.get('app', {})
        self._app_config = AppConfig(
            name=app_data.get('name', AppConfig.name),
            version=app_data.get('version', AppConfig.version),
            author=app_data.get('author', AppConfig.author),
            startup_delay=app_data.get('startup_delay', AppConfig.startup_delay)
        )

        # Database配置
        db_data = self._raw_config.get('database', {})
        self._database_config = DatabaseConfig(
            path=db_data.get('path', DatabaseConfig.path),
            backup_enabled=db_data.get('backup_enabled', DatabaseConfig.backup_enabled),
            backup_interval=db_data.get('backup_interval', DatabaseConfig.backup_interval)
        )

        # Notification配置
        notif_data = self._raw_config.get('notifications', {})
        self._notification_config = NotificationConfig(
            default_level=notif_data.get('default_level', NotificationConfig.default_level),
            win11_integration=notif_data.get('win11_integration', NotificationConfig.win11_integration),
            windows_toast_enabled=notif_data.get('windows_toast_enabled', NotificationConfig.windows_toast_enabled),
            powershell_fallback=notif_data.get('powershell_fallback', NotificationConfig.powershell_fallback),
            persistent_critical=notif_data.get('persistent_critical', NotificationConfig.persistent_critical),
            group_by_tag=notif_data.get('group_by_tag', NotificationConfig.group_by_tag),
            duration_by_priority=notif_data.get('duration_by_priority', NotificationConfig().duration_by_priority),
            win11_features=notif_data.get('win11_features', NotificationConfig().win11_features),
            format=notif_data.get('format', NotificationConfig().format)  # 🆕 添加格式配置
        )

        # Scheduler配置
        sched_data = self._raw_config.get('scheduler', {})
        self._scheduler_config = SchedulerConfig(
            max_sleep_duration=sched_data.get('max_sleep_duration', SchedulerConfig.max_sleep_duration),
            min_sleep_duration=sched_data.get('min_sleep_duration', SchedulerConfig.min_sleep_duration),
            reload_on_startup=sched_data.get('reload_on_startup', SchedulerConfig.reload_on_startup),
            rrule_calculation_threads=sched_data.get('rrule_calculation_threads', SchedulerConfig.rrule_calculation_threads)
        )

        # Logging配置
        log_data = self._raw_config.get('logging', {})
        self._logging_config = LoggingConfig(
            level=log_data.get('level', LoggingConfig.level),
            file=log_data.get('file', LoggingConfig.file),
            max_size=log_data.get('max_size', LoggingConfig.max_size),
            backup_count=log_data.get('backup_count', LoggingConfig.backup_count),
            detailed_logging=log_data.get('detailed_logging', LoggingConfig().detailed_logging)
        )

        # System配置
        sys_data = self._raw_config.get('system', {})
        self._system_config = SystemConfig(
            windows_service=sys_data.get('windows_service', SystemConfig.windows_service),
            startup_registry=sys_data.get('startup_registry', SystemConfig.startup_registry),
            process_priority=sys_data.get('process_priority', SystemConfig.process_priority),
            windows_features=sys_data.get('windows_features', SystemConfig().windows_features)
        )

    @property
    def app(self) -> AppConfig:
        """获取应用配置"""
        return self._app_config

    @property
    def database(self) -> DatabaseConfig:
        """获取数据库配置"""
        return self._database_config

    @property
    def notifications(self) -> NotificationConfig:
        """获取通知配置"""
        return self._notification_config

    @property
    def scheduler(self) -> SchedulerConfig:
        """获取调度器配置"""
        return self._scheduler_config

    @property
    def logging(self) -> LoggingConfig:
        """获取日志配置"""
        return self._logging_config

    @property
    def system(self) -> SystemConfig:
        """获取系统配置"""
        return self._system_config

    def get_raw_config(self) -> Dict[str, Any]:
        """获取原始配置数据"""
        return self._raw_config.copy()

    def save_config(self) -> bool:
        """保存配置到文件"""
        try:
            # 确保目录存在
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(self.config_path, 'w', encoding='utf-8') as f:
                if self.yaml_processor:
                    # 使用 ruamel.yaml 保存（保留注释和格式）
                    self.yaml_processor.dump(self._raw_config, f)
                else:
                    # 使用 PyYAML 保存
                    yaml.dump(self._raw_config, f, default_flow_style=False, 
                             allow_unicode=True, sort_keys=False)
            
            logger.info(f"配置文件已保存: {self.config_path}")
            return True
            
        except Exception as e:
            logger.error(f"保存配置文件失败: {e}")
            return False

    def update_raw_config(self, key_path: str, value: Any) -> bool:
        """更新原始配置中的值并保存
        
        Args:
            key_path: 配置键路径，如 'notification_filter.user_modified_filter'
            value: 要设置的值
        """
        try:
            keys = key_path.split('.')
            config = self._raw_config
            
            # 导航到目标位置
            for key in keys[:-1]:
                if key not in config:
                    config[key] = {}
                config = config[key]
            
            # 设置值
            config[keys[-1]] = value
            
            # 保存配置
            return self.save_config()
            
        except Exception as e:
            logger.error(f"更新配置失败: {key_path} = {value} - {e}")
            return False

    def get_nested_config(self, key_path: str, default_value: Any = None) -> Any:
        """
        获取嵌套配置值
        
        Args:
            key_path: 配置键路径，如 'timezone.application_timezone'
            default_value: 默认值
            
        Returns:
            配置值或默认值
        """
        try:
            keys = key_path.split('.')
            value = self._raw_config
            
            for key in keys:
                if isinstance(value, dict) and key in value:
                    value = value[key]
                else:
                    return default_value
                    
            return value
        except Exception as e:
            logger.warning(f"获取嵌套配置失败: {key_path} - {e}")
            return default_value

    def reload_config(self) -> bool:
        """重新加载配置"""
        return self.load_config()

# 全局配置实例
_global_config_manager: Optional[ConfigManager] = None

def get_config_manager() -> ConfigManager:
    """获取全局配置管理器实例"""
    global _global_config_manager
    if _global_config_manager is None:
        _global_config_manager = ConfigManager()
    return _global_config_manager

def reload_global_config():
    """重新加载全局配置"""
    global _global_config_manager
    if _global_config_manager:
        _global_config_manager.reload_config()
    else:
        _global_config_manager = ConfigManager()
