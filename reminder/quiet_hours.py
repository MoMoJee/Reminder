"""
静默时段管理模块
处理提醒的静默时段逻辑，包括Win11 Focus Assist集成
"""

import json
import subprocess
from datetime import datetime, time as datetime_time, timedelta, date
from typing import List, Optional, Dict, Tuple
import psutil

from .models import QuietHoursPeriod, NotificationLevel, QuietBehavior
from .timezone_utils import TimeZoneUtils

from logger import logger


class QuietHoursManager:
    """静默时段管理器"""

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self.quiet_periods = []
        self.respect_focus_assist = self.config.get('respect_focus_assist', True)
        self.respect_presentation_mode = self.config.get('respect_presentation_mode', True)
        self._load_quiet_periods()

    def _load_quiet_periods(self):
        """从配置加载静默时段"""
        try:
            quiet_config = self.config.get('quiet_hours', {})
            if not quiet_config.get('enabled', True):
                logger.info("静默时段功能已禁用")
                return

            # 加载工作日静默时段 (周一到周五)
            weekdays_config = quiet_config.get('weekdays', {})
            if isinstance(weekdays_config, dict):
                for period_name, period_config in weekdays_config.items():
                    period_config['name'] = period_name
                    period = self._create_quiet_period(period_config, [0, 1, 2, 3, 4])
                    if period:
                        self.quiet_periods.append(period)

            # 加载周末静默时段 (周六、周日)
            weekends_config = quiet_config.get('weekends', {})
            if isinstance(weekends_config, dict):
                for period_name, period_config in weekends_config.items():
                    period_config['name'] = period_name
                    period = self._create_quiet_period(period_config, [5, 6])
                    if period:
                        self.quiet_periods.append(period)

            logger.info(f"加载了 {len(self.quiet_periods)} 个静默时段")
            for period in self.quiet_periods:
                logger.debug(f"静默时段: {period.name} ({period.start_time}-{period.end_time}, 阈值: {period.level_threshold})")

        except Exception as e:
            logger.error(f"加载静默时段配置失败: {e}")
            import traceback
            logger.error(f"详细错误: {traceback.format_exc()}")

    def _create_quiet_period(self, period_config: Dict, default_days: List[int]) -> Optional[QuietHoursPeriod]:
        """创建静默时段对象"""
        try:
            name = period_config.get('name', '未命名时段')
            start_time_str = period_config.get('start', '00:00')
            end_time_str = period_config.get('end', '00:00')
            level_threshold_str = period_config.get('level_threshold', 'HIGH')
            behavior_str = period_config.get('behavior', 'defer_to_next_active')

            # 解析时间
            start_time = datetime.strptime(start_time_str, '%H:%M').time()
            end_time = datetime.strptime(end_time_str, '%H:%M').time()

            # 解析等级阈值
            level_threshold = getattr(NotificationLevel, level_threshold_str.upper(), NotificationLevel.HIGH)

            # 解析行为
            behavior = getattr(QuietBehavior, behavior_str.upper(), QuietBehavior.DEFER_TO_NEXT_ACTIVE)

            # 获取应用的星期几
            days_of_week = period_config.get('days_of_week', default_days)

            return QuietHoursPeriod(
                name=name,
                start_time=start_time,
                end_time=end_time,
                level_threshold=level_threshold,
                behavior=behavior,
                days_of_week=days_of_week
            )

        except Exception as e:
            logger.error(f"创建静默时段失败: {e}")
            return None

    def is_quiet_time(self, check_time: Optional[datetime] = None, 
                     notification_level: NotificationLevel = NotificationLevel.NORMAL) -> Tuple[bool, Optional[QuietHoursPeriod]]:
        """
        检查是否处于静默时段

        Returns:
            Tuple[bool, Optional[QuietHoursPeriod]]: (是否静默, 匹配的静默时段)
        """
        if check_time is None:
            check_time = datetime.now()

        # 检查系统级别的静默状态
        if self._is_system_quiet():
            return True, None

        # 检查配置的静默时段
        for period in self.quiet_periods:
            if period.is_in_quiet_hours(check_time):
                # 检查通知等级是否足够高以打破静默
                # NotificationLevel是IntEnum，数字越小优先级越高
                if notification_level <= period.level_threshold:
                    # 等级足够高（数字小），不静默
                    return False, None
                else:
                    # 等级不够高（数字大），需要静默
                    return True, period

        return False, None

    def _is_system_quiet(self) -> bool:
        """检查系统级别的静默状态"""
        try:
            # 检查Win11 Focus Assist状态
            if self.respect_focus_assist and self._is_focus_assist_active():
                return True

            # 检查演示模式
            if self.respect_presentation_mode and self._is_presentation_mode_active():
                return True

            # 检查全屏应用
            if self._is_fullscreen_app_active():
                return True

            return False

        except Exception as e:
            logger.debug(f"检查系统静默状态失败: {e}")
            return False

    def _is_focus_assist_active(self) -> bool:
        """检查Windows Focus Assist是否激活"""
        try:
            # 使用PowerShell查询Focus Assist状态
            ps_script = '''
            $FocusAssistMode = Get-ItemProperty -Path "HKCU:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\CloudStore\\Store\\Cache\\DefaultAccount\\$$windows.data.notifications.quiethours" -Name "Data" -ErrorAction SilentlyContinue
            if ($FocusAssistMode) {
                $bytes = $FocusAssistMode.Data
                # Focus Assist状态在字节数组的特定位置
                # 0 = Off, 1 = Priority only, 2 = Alarms only
                if ($bytes.Length -gt 20) {
                    $status = $bytes[20]
                    return $status -gt 0
                }
            }
            return $false
            '''

            result = subprocess.run(
                ["powershell", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=5,
                creationflags=subprocess.CREATE_NO_WINDOW
            )

            if result.returncode == 0:
                return result.stdout.strip().lower() == 'true'

        except Exception as e:
            logger.debug(f"检查Focus Assist状态失败: {e}")

        return False

    def _is_presentation_mode_active(self) -> bool:
        """检查是否处于演示模式"""
        try:
            # 检查是否有演示软件在运行
            presentation_apps = ['powerpnt.exe', 'winword.exe', 'excel.exe', 
                               'chrome.exe', 'firefox.exe', 'msedge.exe']

            for proc in psutil.process_iter(['pid', 'name', 'status']):
                try:
                    process_name = proc.info['name'].lower()
                    if any(app in process_name for app in presentation_apps):
                        # 检查窗口是否全屏
                        if self._is_process_fullscreen(proc.info['pid']):
                            return True
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue

        except Exception as e:
            logger.debug(f"检查演示模式失败: {e}")

        return False

    def _is_fullscreen_app_active(self) -> bool:
        """检查是否有全屏应用运行"""
        try:
            # 使用PowerShell检查全屏窗口
            ps_script = '''
            Add-Type -TypeDefinition @"
            using System;
            using System.Runtime.InteropServices;
            public class Win32 {
                [DllImport("user32.dll")]
                public static extern IntPtr GetForegroundWindow();

                [DllImport("user32.dll")]
                public static extern bool GetWindowRect(IntPtr hWnd, out RECT lpRect);

                [DllImport("user32.dll")]
                public static extern IntPtr MonitorFromWindow(IntPtr hwnd, uint dwFlags);

                [DllImport("user32.dll")]
                public static extern bool GetMonitorInfo(IntPtr hMonitor, ref MONITORINFO lpmi);

                public struct RECT {
                    public int Left, Top, Right, Bottom;
                }

                public struct MONITORINFO {
                    public int cbSize;
                    public RECT rcMonitor;
                    public RECT rcWork;
                    public uint dwFlags;
                }
            }
"@

            $hwnd = [Win32]::GetForegroundWindow()
            $rect = New-Object Win32+RECT
            $monitorInfo = New-Object Win32+MONITORINFO
            $monitorInfo.cbSize = [System.Runtime.InteropServices.Marshal]::SizeOf($monitorInfo)

            if ([Win32]::GetWindowRect($hwnd, [ref]$rect)) {
                $monitor = [Win32]::MonitorFromWindow($hwnd, 2)
                if ([Win32]::GetMonitorInfo($monitor, [ref]$monitorInfo)) {
                    $screenWidth = $monitorInfo.rcMonitor.Right - $monitorInfo.rcMonitor.Left
                    $screenHeight = $monitorInfo.rcMonitor.Bottom - $monitorInfo.rcMonitor.Top
                    $windowWidth = $rect.Right - $rect.Left
                    $windowHeight = $rect.Bottom - $rect.Top

                    # 检查窗口是否几乎占满整个屏幕
                    return ($windowWidth -ge $screenWidth * 0.95 -and $windowHeight -ge $screenHeight * 0.95)
                }
            }
            return $false
            '''

            result = subprocess.run(
                ["powershell", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=5,
                creationflags=subprocess.CREATE_NO_WINDOW
            )

            if result.returncode == 0:
                return result.stdout.strip().lower() == 'true'

        except Exception as e:
            logger.debug(f"检查全屏应用失败: {e}")

        return False

    def _is_process_fullscreen(self, pid: int) -> bool:
        """检查指定进程是否全屏（简化版）"""
        # 这里是一个简化的实现，实际可能需要更复杂的逻辑
        return False

    def get_next_active_time(self, from_time: Optional[datetime] = None) -> Optional[datetime]:
        """获取下一个活跃时段的开始时间 - 返回UTC时间"""
        if from_time is None:
            from_time = datetime.now()

        # 确保from_time有时区信息，如果没有则假设是本地时间
        if from_time.tzinfo is None:
            from_time = TimeZoneUtils.to_utc(from_time)
        
        # 转换为本地时间进行计算
        local_from_time = TimeZoneUtils.to_local(from_time)

        # 如果当前不在静默时段，返回当前时间(UTC)
        is_quiet, current_period = self.is_quiet_time(local_from_time)
        if not is_quiet:
            return from_time

        # 查找当前时间之后最近的活跃时段
        current_date = local_from_time.date()

        # 检查接下来7天，防止无限循环
        for days_ahead in range(8):
            check_date = current_date + timedelta(days=days_ahead)

            # 对于当前日期，从当前时间开始检查；对于未来日期，从00:00开始
            if days_ahead == 0:
                start_time = local_from_time.time()
            else:
                start_time = datetime_time(0, 0)

            # 检查这一天是否有活跃时段
            active_time = self._find_active_time_in_day(check_date, start_time)
            if active_time:
                # 转换回UTC时间返回
                return TimeZoneUtils.to_utc(active_time)

        # 如果7天内都找不到活跃时段，返回None
        logger.warning("未来7天内找不到活跃时段")
        return None

    def _find_active_time_in_day(self, check_date: date, 
                                from_time: datetime_time) -> Optional[datetime]:
        """在指定日期查找活跃时段"""
        # 生成这一天的时间点列表（每分钟检查一次）
        current_time = datetime_time(from_time.hour, from_time.minute)
        end_time = datetime_time(23, 59)

        time_to_check = current_time
        while time_to_check <= end_time:
            check_datetime = datetime.combine(check_date, time_to_check)
            is_quiet, _ = self.is_quiet_time(check_datetime)

            if not is_quiet:
                return check_datetime

            # 跳到下一分钟
            time_to_check = (datetime.combine(check_date, time_to_check) + 
                           timedelta(minutes=1)).time()

            # 防止无限循环
            if time_to_check == datetime_time(0, 0):
                break

        return None

    def should_defer_notification(self, notification_level: NotificationLevel,
                                current_time: Optional[datetime] = None) -> Tuple[bool, Optional[datetime]]:
        """
        检查是否应该延后通知

        Returns:
            Tuple[bool, Optional[datetime]]: (是否延后, 建议的触发时间)
        """
        is_quiet, period = self.is_quiet_time(current_time, notification_level)

        if not is_quiet:
            return False, None

        if period and period.behavior == QuietBehavior.DEFER_TO_NEXT_ACTIVE:
            next_active = self.get_next_active_time(current_time)
            return True, next_active
        elif period and period.behavior == QuietBehavior.IGNORE:
            return True, None  # 完全忽略
        else:
            # 其他情况，立即触发
            return False, None

    def add_custom_quiet_period(self, period: QuietHoursPeriod):
        """添加自定义静默时段"""
        self.quiet_periods.append(period)
        logger.info(f"添加自定义静默时段: {period.name}")

    def remove_quiet_period(self, period_name: str) -> bool:
        """移除指定的静默时段"""
        original_count = len(self.quiet_periods)
        self.quiet_periods = [p for p in self.quiet_periods if p.name != period_name]

        removed_count = original_count - len(self.quiet_periods)
        if removed_count > 0:
            logger.info(f"移除了 {removed_count} 个名为 '{period_name}' 的静默时段")
            return True
        return False

    def get_active_quiet_periods(self, check_time: Optional[datetime] = None) -> List[QuietHoursPeriod]:
        """获取当前活跃的静默时段"""
        if check_time is None:
            check_time = datetime.now()

        active_periods = []
        for period in self.quiet_periods:
            if period.is_in_quiet_hours(check_time):
                active_periods.append(period)

        return active_periods

    def get_status(self) -> Dict:
        """获取静默时段管理器状态"""
        current_time = datetime.now()
        is_quiet, active_period = self.is_quiet_time(current_time)
        next_active = self.get_next_active_time(current_time) if is_quiet else None

        return {
            'is_quiet_time': is_quiet,
            'active_period': active_period.name if active_period else None,
            'next_active_time': next_active.isoformat() if next_active else None,
            'total_periods': len(self.quiet_periods),
            'system_focus_assist': self._is_focus_assist_active() if self.respect_focus_assist else None,
            'system_presentation_mode': self._is_presentation_mode_active() if self.respect_presentation_mode else None
        }
