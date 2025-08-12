"""
时区处理工具模块
提供统一的时区转换和处理功能
"""

from datetime import datetime, timezone
from typing import Optional, Union
from logger import logger

class TimeZoneUtils:
    """时区处理工具类"""
    
    @staticmethod
    def to_utc(dt: datetime, input_timezone: Optional[str] = None) -> datetime:
        """
        将datetime转换为UTC时间
        
        Args:
            dt: 输入的datetime对象
            input_timezone: 输入时间的时区（None表示本地时区）
            
        Returns:
            UTC时间的datetime对象
        """
        if dt.tzinfo is not None:
            # 已有时区信息，直接转换到UTC
            return dt.astimezone(timezone.utc)
        
        # 无时区信息的datetime，需要根据参数处理
        if input_timezone is None:
            # 假设是本地时间
            local_tz = datetime.now().astimezone().tzinfo
            local_dt = dt.replace(tzinfo=local_tz)
            return local_dt.astimezone(timezone.utc)
        elif input_timezone.upper() == 'UTC':
            # 假设已经是UTC时间
            return dt.replace(tzinfo=timezone.utc)
        else:
            # 使用指定时区
            try:
                # Python 3.9+ 使用zoneinfo
                try:
                    import zoneinfo
                    specific_tz = zoneinfo.ZoneInfo(input_timezone)
                except ImportError:
                    # 使用pytz作为备选
                    import pytz
                    specific_tz = pytz.timezone(input_timezone)
                
                local_dt = dt.replace(tzinfo=specific_tz)
                return local_dt.astimezone(timezone.utc)
            except Exception as e:
                logger.warning(f"时区处理失败，回退到本地时间: {input_timezone} - {e}")
                # 回退到本地时间处理
                local_tz = datetime.now().astimezone().tzinfo
                local_dt = dt.replace(tzinfo=local_tz)
                return local_dt.astimezone(timezone.utc)
    
    @staticmethod
    def to_local(dt: datetime) -> datetime:
        """
        将UTC时间转换为本地时间
        
        Args:
            dt: UTC时间的datetime对象
            
        Returns:
            本地时间的datetime对象
        """
        if dt.tzinfo is None:
            # 假设是UTC时间
            dt = dt.replace(tzinfo=timezone.utc)
        
        return dt.astimezone()
    
    @staticmethod
    def now_utc() -> datetime:
        """获取当前UTC时间"""
        return datetime.now(timezone.utc)
    
    @staticmethod
    def now_local() -> datetime:
        """获取当前本地时间"""
        return datetime.now()
    
    @staticmethod
    def parse_datetime_input(
        date_str: str, 
        time_str: Optional[str] = None,
        input_timezone: Optional[str] = None
    ) -> datetime:
        """
        解析用户输入的日期时间字符串
        
        Args:
            date_str: 日期字符串，如 "2023-12-25" 或 "2023-12-25 14:30"
            time_str: 时间字符串，如 "14:30"（如果date_str中没有时间）
            input_timezone: 输入时区（None表示本地时区，'UTC'表示UTC时区）
            
        Returns:
            UTC时间的datetime对象
        """
        try:
            # 尝试解析完整的日期时间
            if ' ' in date_str:
                dt = datetime.fromisoformat(date_str)
            else:
                # 只有日期，需要添加时间
                if time_str:
                    dt = datetime.fromisoformat(f"{date_str} {time_str}")
                else:
                    # 默认时间为00:00
                    dt = datetime.fromisoformat(f"{date_str} 00:00")
            
            # 转换为UTC
            return TimeZoneUtils.to_utc(dt, input_timezone)
            
        except ValueError as e:
            logger.error(f"日期时间解析失败: {date_str} {time_str} - {e}")
            raise ValueError(f"无效的日期时间格式: {date_str} {time_str}")
    
    @staticmethod
    def format_for_display(dt: Optional[datetime], local_time: bool = True) -> str:
        """
        格式化时间用于显示
        
        Args:
            dt: 要格式化的datetime对象
            local_time: 是否转换为本地时间显示
            
        Returns:
            格式化的时间字符串
        """
        if dt is None:
            return "未设置"
            
        if local_time:
            display_dt = TimeZoneUtils.to_local(dt)
            return display_dt.strftime("%Y-%m-%d %H:%M (%Z)")
        else:
            # 显示UTC时间
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.strftime("%Y-%m-%d %H:%M UTC")
    
    @staticmethod
    def ensure_utc(dt: datetime) -> datetime:
        """
        确保datetime对象是UTC时间
        如果没有时区信息，假设是UTC
        """
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        elif dt.tzinfo != timezone.utc:
            return dt.astimezone(timezone.utc)
        return dt
