import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from typing import Optional

from .models import Reminder, NotificationLevel, ReminderStatus, MissPolicy, QuietBehavior, TimeZoneHandling
from .database import ReminderDatabase
from .scheduler import SchedulerEngine
from .improved_notifier import ImprovedWindowsNotifier as WindowsNotifier
from .timezone_utils import TimeZoneUtils
from .rrule_parser import RRuleParser, RRuleBuilder, COMMON_RRULES

# 导入日志
from logger import logger

class ReminderCLI:
    """提醒器命令行接口"""

    def __init__(self, database: ReminderDatabase, scheduler: Optional[SchedulerEngine] = None):
        self.ai_assistant = None  # 预定义，不一定启动
        self.db = database
        self.scheduler = scheduler

    def run(self, args=None):
        """运行CLI"""
        parser = self.create_parser()
        parsed_args = parser.parse_args(args)

        if hasattr(parsed_args, 'func'):
            try:
                parsed_args.func(parsed_args)
            except Exception as e:
                print(f"错误: {e}")
                sys.exit(1)
        else:
            parser.print_help()

    def create_parser(self):
        """创建参数解析器"""
        parser = argparse.ArgumentParser(description='智能提醒器')
        subparsers = parser.add_subparsers(title='命令', dest='command')

        # 创建提醒
        create_parser = subparsers.add_parser('create', help='创建新提醒')
        create_parser.add_argument('title', help='提醒标题')
        create_parser.add_argument('-c', '--content', help='提醒内容', default='')
        create_parser.add_argument('-t', '--time', help='触发时间 (YYYY-MM-DD HH:MM:SS)')
        create_parser.add_argument('-d', '--duration', help='倒计时时长 (如: 30m, 2h, 1d)')
        create_parser.add_argument('-p', '--priority', choices=['critical', 'high', 'normal', 'low', 'debug'], 
                                 default='normal', help='优先级')
        create_parser.add_argument('--tags', help='标签，逗号分隔')
        create_parser.add_argument('--timezone', help='时区 (UTC, 本地时区名称，或留空使用本地时区)', default=None,
                                   choices=['UTC', 'Asia/Shanghai', 'Asia/Hong_Kong', 'Europe/London', 'America/New_York'])
        create_parser.set_defaults(func=self.create_reminder)

        # 列出提醒
        list_parser = subparsers.add_parser('list', help='列出提醒')
        list_parser.add_argument('-s', '--status', choices=['active', 'paused', 'completed', 'expired'], 
                               help='按状态筛选')
        list_parser.add_argument('-a', '--all', action='store_true', help='显示所有状态')
        list_parser.add_argument('--compact', action='store_true', help='使用紧凑格式显示')
        list_parser.set_defaults(func=self.list_reminders)

        # 显示提醒详情
        show_parser = subparsers.add_parser('show', help='显示提醒详情')
        show_parser.add_argument('id', help='提醒ID')
        show_parser.set_defaults(func=self.show_reminder)

        # 编辑提醒
        edit_parser = subparsers.add_parser('edit', help='编辑提醒')
        edit_parser.add_argument('id', help='提醒ID')
        edit_parser.add_argument('-t', '--title', help='新标题')
        edit_parser.add_argument('-c', '--content', help='新内容')
        edit_parser.add_argument('--time', help='新触发时间 (YYYY-MM-DD HH:MM:SS)')
        edit_parser.add_argument('-p', '--priority', choices=['critical', 'high', 'normal', 'low', 'debug'], 
                               help='新优先级')
        edit_parser.set_defaults(func=self.edit_reminder)

        # 删除提醒
        delete_parser = subparsers.add_parser('delete', help='删除提醒')
        delete_parser.add_argument('id', help='提醒ID')
        delete_parser.set_defaults(func=self.delete_reminder)

        # 暂停/恢复提醒
        pause_parser = subparsers.add_parser('pause', help='暂停提醒')
        pause_parser.add_argument('id', help='提醒ID')
        pause_parser.set_defaults(func=self.pause_reminder)

        resume_parser = subparsers.add_parser('resume', help='恢复提醒')
        resume_parser.add_argument('id', help='提醒ID')
        resume_parser.set_defaults(func=self.resume_reminder)

        # 重置倒计时
        reset_parser = subparsers.add_parser('reset', help='重置倒计时')
        reset_parser.add_argument('id', help='提醒ID')
        reset_parser.set_defaults(func=self.reset_reminder)

        # 立即触发
        trigger_parser = subparsers.add_parser('trigger', help='立即触发提醒')
        trigger_parser.add_argument('id', help='提醒ID')
        trigger_parser.set_defaults(func=self.trigger_reminder)

        # 统计信息
        stats_parser = subparsers.add_parser('stats', help='显示统计信息')
        stats_parser.set_defaults(func=self.show_statistics)

        # 队列管理
        queue_parser = subparsers.add_parser('queue', help='队列管理')
        queue_subparsers = queue_parser.add_subparsers(dest='queue_action', help='队列操作')
        
        # 查看队列状态
        queue_status_parser = queue_subparsers.add_parser('status', help='查看队列状态')
        queue_status_parser.set_defaults(func=self.show_queue_status)
        
        # 恢复队列通知
        queue_restore_parser = queue_subparsers.add_parser('restore', help='恢复队列中的通知')
        queue_restore_parser.set_defaults(func=self.restore_queue_notifications)
        
        # 清理过期队列
        queue_cleanup_parser = queue_subparsers.add_parser('cleanup', help='清理过期队列项目')
        queue_cleanup_parser.set_defaults(func=self.cleanup_queue)

        # 测试通知
        test_parser = subparsers.add_parser('test', help='测试通知功能')
        test_parser.set_defaults(func=self.test_notification)

        # 通知过滤管理
        filter_parser = subparsers.add_parser('filter', help='通知过滤管理')
        filter_subparsers = filter_parser.add_subparsers(title='过滤操作', dest='filter_action')
        
        # 查看过滤状态
        filter_status_parser = filter_subparsers.add_parser('status', help='查看过滤状态')
        filter_status_parser.set_defaults(func=self.show_filter_status)
        
        # 设置过滤等级
        filter_level_parser = filter_subparsers.add_parser('level', help='设置过滤等级')
        filter_level_parser.add_argument('min_level', 
                                       choices=['critical', 'high', 'normal', 'low', 'debug'],
                                       help='最低通知等级')
        filter_level_parser.set_defaults(func=self.set_filter_level)
        
        # 设置过滤行为
        filter_behavior_parser = filter_subparsers.add_parser('behavior', help='设置过滤行为')
        filter_behavior_parser.add_argument('behavior',
                                          choices=['ignore', 'silent', 'queue', 'log_only'],
                                          help='被过滤通知的处理方式')
        filter_behavior_parser.set_defaults(func=self.set_filter_behavior)
        
        # 清理过滤队列
        filter_cleanup_parser = filter_subparsers.add_parser('cleanup', help='清理过期的过滤通知')
        filter_cleanup_parser.set_defaults(func=self.cleanup_queue)  # 和 queue_cleanup_parser 清理是同一个函数
        
        # 重置静默时段自动调整
        filter_reset_parser = filter_subparsers.add_parser('reset-quiet', help='重新启用静默时段自动过滤器调整')
        filter_reset_parser.set_defaults(func=self.reset_quiet_hours_auto)

        # 静默时段管理
        quiet_parser = subparsers.add_parser('quiet', help='静默时段管理')
        quiet_subparsers = quiet_parser.add_subparsers(title='静默时段操作', dest='quiet_action')
        
        # 静默时段状态
        quiet_status_parser = quiet_subparsers.add_parser('status', help='查看静默时段当前状态')
        quiet_status_parser.set_defaults(func=self.show_quiet_hours_status)
        
        # 静默时段配置
        quiet_config_parser = quiet_subparsers.add_parser('config', help='查看静默时段配置')
        quiet_config_parser.set_defaults(func=self.show_quiet_hours_config)
        
        # 临时禁用静默时段
        quiet_disable_parser = quiet_subparsers.add_parser('disable', help='临时禁用静默时段')
        quiet_disable_parser.add_argument('--duration', type=int, help='禁用时长(分钟)，默认60分钟', default=60)
        quiet_disable_parser.set_defaults(func=self.disable_quiet_hours)
        
        # 重新启用静默时段
        quiet_enable_parser = quiet_subparsers.add_parser('enable', help='重新启用静默时段')
        quiet_enable_parser.add_argument('--reset', action='store_true', help='同时重置用户修改标志，恢复自动调整')
        quiet_enable_parser.set_defaults(func=self.enable_quiet_hours)
        
        # 测试静默时段判断
        quiet_test_parser = quiet_subparsers.add_parser('test', help='测试指定时间的静默时段判断')
        quiet_test_parser.add_argument('time', help='测试时间 (HH:MM 格式)')
        quiet_test_parser.add_argument('--date', help='测试日期 (YYYY-MM-DD 格式，默认今天)', default=None)
        quiet_test_parser.set_defaults(func=self.test_quiet_hours)

        # 时区管理命令
        timezone_parser = subparsers.add_parser('timezone', help='时区管理')
        timezone_subparsers = timezone_parser.add_subparsers(title='时区命令', dest='timezone_command')
        
        # 时区信息查看
        tz_info_parser = timezone_subparsers.add_parser('info', help='显示时区信息')
        tz_info_parser.set_defaults(func=self.show_timezone_info)
        
        # 时区检查
        tz_check_parser = timezone_subparsers.add_parser('check', help='检查时区配置')
        tz_check_parser.set_defaults(func=self.check_timezone)

        # 🆕 Webhook 同步管理
        webhook_parser = subparsers.add_parser('webhook', help='Webhook 同步管理')
        webhook_subparsers = webhook_parser.add_subparsers(title='Webhook 命令', dest='webhook_command')
        
        # Webhook 状态查看
        webhook_status_parser = webhook_subparsers.add_parser('status', help='查看 Webhook 同步状态')
        webhook_status_parser.set_defaults(func=self.show_webhook_status)
        
        # 测试 Webhook 连接
        webhook_test_parser = webhook_subparsers.add_parser('test', help='测试 Webhook 连接')
        webhook_test_parser.set_defaults(func=self.test_webhook_connection)
        
        # 手动同步
        webhook_sync_parser = webhook_subparsers.add_parser('sync', help='手动同步提醒')
        webhook_sync_parser.add_argument('--force', action='store_true', help='强制同步，忽略进行中的同步')
        webhook_sync_parser.set_defaults(func=self.manual_webhook_sync)
        
        # 发送单个提醒
        webhook_send_parser = webhook_subparsers.add_parser('send', help='发送单个提醒到远程服务')
        webhook_send_parser.add_argument('id', help='提醒ID')
        webhook_send_parser.set_defaults(func=self.send_reminder_webhook)
        
        # 配置 Webhook
        webhook_config_parser = webhook_subparsers.add_parser('config', help='配置 Webhook 设置')
        webhook_config_parser.add_argument('--url', help='设置 API 基础 URL')
        webhook_config_parser.add_argument('--api-key', help='设置 API Key')
        webhook_config_parser.add_argument('--enable', action='store_true', help='启用 Webhook')
        webhook_config_parser.add_argument('--disable', action='store_true', help='禁用 Webhook')
        webhook_config_parser.set_defaults(func=self.configure_webhook)

        # RRule 重复规则管理
        rrule_parser = subparsers.add_parser('rrule', help='重复规则管理')
        rrule_subparsers = rrule_parser.add_subparsers(title='重复规则命令', dest='rrule_command')
        
        # 创建重复提醒
        rrule_create_parser = rrule_subparsers.add_parser('create', help='创建重复提醒')
        rrule_create_parser.add_argument('title', help='提醒标题')
        rrule_create_parser.add_argument('rrule', help='重复规则 (如: FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR)')
        rrule_create_parser.add_argument('-c', '--content', help='提醒内容', default='')
        rrule_create_parser.add_argument('-t', '--time', help='RRule计算起始时间 (YYYY-MM-DD HH:MM:SS) - 实际触发时间由RRule规则决定', required=True)
        rrule_create_parser.add_argument('-p', '--priority', choices=['critical', 'high', 'normal', 'low', 'debug'], 
                                        default='normal', help='优先级')
        rrule_create_parser.add_argument('--tags', help='标签，逗号分隔')
        rrule_create_parser.add_argument('--timezone', help='时区处理方式', 
                                        choices=['local', 'utc', 'floating'], default='local')
        rrule_create_parser.set_defaults(func=self.create_recurring_reminder)
        
        # 使用模板创建重复提醒
        rrule_template_parser = rrule_subparsers.add_parser('template', help='使用模板创建重复提醒')
        rrule_template_parser.add_argument('title', help='提醒标题')
        rrule_template_parser.add_argument('template', help='模板名称', 
                                          choices=['workdays', 'weekends', 'daily', 'weekly', 'monthly', 'yearly'])
        rrule_template_parser.add_argument('-c', '--content', help='提醒内容', default='')
        rrule_template_parser.add_argument('-t', '--time', help='RRule计算起始时间 (YYYY-MM-DD HH:MM:SS)', required=True)
        rrule_template_parser.add_argument('-p', '--priority', choices=['critical', 'high', 'normal', 'low', 'debug'], 
                                          default='normal', help='优先级')
        rrule_template_parser.add_argument('--tags', help='标签，逗号分隔')
        rrule_template_parser.add_argument('--count', type=int, help='限制重复次数')
        rrule_template_parser.set_defaults(func=self.create_recurring_from_template)
        
        # 列出重复提醒
        rrule_list_parser = rrule_subparsers.add_parser('list', help='列出重复提醒')
        rrule_list_parser.add_argument('-a', '--all', action='store_true', help='显示所有状态的重复提醒')
        rrule_list_parser.add_argument('--compact', action='store_true', help='紧凑格式显示')
        rrule_list_parser.set_defaults(func=self.list_recurring_reminders)
        
        # 验证RRule
        rrule_validate_parser = rrule_subparsers.add_parser('validate', help='验证RRule表达式')
        rrule_validate_parser.add_argument('rrule', help='要验证的RRule表达式')
        rrule_validate_parser.set_defaults(func=self.validate_rrule)
        
        # 预览RRule触发时间
        rrule_preview_parser = rrule_subparsers.add_parser('preview', help='预览RRule触发时间')
        rrule_preview_parser.add_argument('rrule', help='RRule表达式')
        rrule_preview_parser.add_argument('-s', '--start', help='开始时间 (YYYY-MM-DD HH:MM:SS)', 
                                         default=datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        rrule_preview_parser.add_argument('-n', '--count', type=int, default=10, help='显示的次数 (默认10次)')
        rrule_preview_parser.add_argument('--timezone', choices=['local', 'utc'], default='local', help='时区显示方式')
        rrule_preview_parser.set_defaults(func=self.preview_rrule)
        
        # RRule构建器
        rrule_build_parser = rrule_subparsers.add_parser('build', help='交互式RRule构建器')
        rrule_build_parser.set_defaults(func=self.interactive_rrule_builder)
        
        # 修改重复提醒的RRule
        rrule_edit_parser = rrule_subparsers.add_parser('edit', help='修改重复提醒的规则')
        rrule_edit_parser.add_argument('id', help='提醒ID')
        rrule_edit_parser.add_argument('rrule', help='新的RRule表达式')
        rrule_edit_parser.set_defaults(func=self.edit_recurring_rrule)
        
        # 显示重复提醒的详细信息
        rrule_show_parser = rrule_subparsers.add_parser('show', help='显示重复提醒详情')
        rrule_show_parser.add_argument('id', help='提醒ID')
        rrule_show_parser.add_argument('-n', '--next', type=int, default=5, help='显示接下来的N次触发时间')
        rrule_show_parser.set_defaults(func=self.show_recurring_reminder)

        # AI助手命令
        ai_parser = subparsers.add_parser('ai', help='AI智能助手（自然语言创建和管理提醒）')
        ai_parser.add_argument('query', nargs='*', help='自然语言描述，如：明天9点提醒我开会')
        ai_parser.add_argument('-i', '--interactive', action='store_true', help='启动交互模式')
        ai_parser.set_defaults(func=self.handle_ai_command)

        return parser

    def create_reminder(self, args):
        """创建新提醒"""
        # 解析优先级
        priority_map = {
            'critical': NotificationLevel.CRITICAL,
            'high': NotificationLevel.HIGH,
            'normal': NotificationLevel.NORMAL,
            'low': NotificationLevel.LOW,
            'debug': NotificationLevel.DEBUG
        }
        priority = priority_map[args.priority]

        # 解析标签
        tags = [tag.strip() for tag in args.tags.split(',')] if args.tags else []

        # 解析时区设置
        from .models import TimeZoneHandling
        from .global_timezone import get_global_timezone_manager
        
        # 获取全局时区管理器
        global_tz_manager = get_global_timezone_manager()
        
        # 确定有效时区（优先级：命令行 > 全局配置 > 系统本地）
        if args.timezone:
            # 用户明确指定时区
            effective_timezone = args.timezone
            timezone_source = "命令行指定"
        else:
            # 使用全局配置时区
            effective_timezone = global_tz_manager.get_application_timezone()
            timezone_source = "全局配置"
        
        # 验证时区有效性
        if not TimeZoneUtils.validate_timezone(effective_timezone):
            print(f"错误: 无效的时区参数 '{effective_timezone}' (来源: {timezone_source})")
            print("支持的时区格式:")
            print("  - UTC")
            print("  - Asia/Shanghai")
            print("  - Asia/Hong_Kong")
            print("  - Europe/London")
            print("  - America/New_York")
            return
        
        # 设置时区处理方式
        if effective_timezone.upper() == 'UTC':
            timezone_handling = TimeZoneHandling.UTC
            offset_info = TimeZoneUtils.get_timezone_offset_info('UTC')
            print(f"使用时区: UTC ({offset_info}) - {timezone_source}")
        else:
            timezone_handling = TimeZoneHandling.SPECIFIC
            specific_timezone = effective_timezone
            offset_info = TimeZoneUtils.get_timezone_offset_info(effective_timezone)
            print(f"使用时区: {effective_timezone} ({offset_info}) - {timezone_source}")
            
        # 如果使用的是全局配置且与系统时区不同，给出提示
        if not args.timezone and effective_timezone != global_tz_manager.get_system_timezone():
            print(f"💡 提示: 输入的时间将被理解为 {effective_timezone} 时区的时间")
            print(f"    如需使用系统本地时区({global_tz_manager.get_system_timezone()})，请使用 --timezone 参数明确指定")

        # 创建提醒对象
        reminder = Reminder(
            title=args.title,
            content=args.content,
            tags=tags,
            priority=priority,
            timezone_handling=timezone_handling,
            specific_timezone=specific_timezone
        )

        # 解析时间
        if args.time and args.duration:
            print("错误: 不能同时指定触发时间和倒计时时长")
            return

        if args.time:
            try:
                # 解析时间字符串，使用有效时区
                if ' ' in args.time:
                    # 包含日期和时间
                    trigger_time = TimeZoneUtils.parse_datetime_input(args.time, input_timezone=effective_timezone)
                else:
                    # 只有日期，默认时间为当前时间
                    current_time = datetime.now().strftime('%H:%M:%S')
                    trigger_time = TimeZoneUtils.parse_datetime_input(args.time, current_time, effective_timezone)
                
                reminder.trigger_at = trigger_time
                reminder.next_trigger = trigger_time
                
                # 显示时区转换信息
                local_time = TimeZoneUtils.to_local(trigger_time)
                utc_time = TimeZoneUtils.ensure_utc(trigger_time)
                
                print(f"触发时间设置完成:")
                if effective_timezone.upper() == 'UTC':
                    print(f"  UTC时间: {utc_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
                    print(f"  本地时间: {local_time.strftime('%Y-%m-%d %H:%M:%S %Z')}")
                elif effective_timezone != global_tz_manager.get_system_timezone():
                    print(f"  指定时区({effective_timezone}): {args.time}")
                    print(f"  UTC时间: {utc_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
                    print(f"  本地时间: {local_time.strftime('%Y-%m-%d %H:%M:%S %Z')}")
                else:
                    print(f"  本地时间: {local_time.strftime('%Y-%m-%d %H:%M:%S %Z')}")
                    print(f"  UTC时间: {utc_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
                    
            except ValueError as e:
                print(f"错误: 时间格式不正确 - {e}")
                print("正确格式: YYYY-MM-DD HH:MM:SS 或 YYYY-MM-DD")
                return

        elif args.duration:
            duration = self.parse_duration(args.duration)
            if duration:
                reminder.duration = duration
                reminder.countdown_start = datetime.now(timezone.utc)
                reminder.next_trigger = reminder.countdown_start + duration
            else:
                print("错误: 时长格式不正确，如: 30m, 2h, 1d")
                return

        else:
            print("错误: 必须指定触发时间(-t)或倒计时时长(-d)")
            return

        # 🆕 检测守护进程状态并设置上下文
        daemon_status = self._check_daemon_status()
        if not daemon_status['running']:
            reminder.set_notification_context('daemon_offline', True)
            reminder.set_notification_context('created_when_offline', True)

        # 保存到数据库
        if self.db.save_reminder(reminder):
            print(f"创建提醒成功: {reminder.id}")
            print(f"标题: {reminder.title}")
            print(f"触发时间: {TimeZoneUtils.format_for_display(reminder.next_trigger, local_time=True)}")

            # 检查静默时段 - 即使在CLI模式下也提供提示
            self._check_quiet_hours_for_reminder(reminder)

            # 如果调度器可用，添加到调度队列
            if self.scheduler:
                self.scheduler.add_reminder(reminder)
            else:
                print("\n💡 提示: 当前为CLI模式，提醒已保存但不会自动触发")
                print("   启动守护进程模式以自动发送通知: python main.py daemon")
        else:
            print("保存提醒失败")

    def _check_quiet_hours_for_reminder(self, reminder: Reminder):
        """检查提醒是否会在静默时段被影响"""
        try:
            from .quiet_hours_filter import QuietHoursFilterManager
            from .notification_filter import NotificationLevelFilter
            import yaml
            
            # 加载配置
            with open('config.yaml', 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            
            # 创建临时的过滤器和静默时段管理器来检查
            temp_filter = NotificationLevelFilter('config.yaml')
            quiet_manager = QuietHoursFilterManager(config, temp_filter)
            
            if reminder.next_trigger:
                # 使用静默时段管理器的时区来检查
                # 将 UTC 时间转换为配置的时区时间
                if quiet_manager.timezone:
                    if hasattr(quiet_manager.timezone, 'localize'):
                        # pytz 时区
                        try:
                            # 如果 next_trigger 是 naive datetime，假设它是 UTC
                            if reminder.next_trigger.tzinfo is None:
                                import pytz
                                utc_trigger = pytz.UTC.localize(reminder.next_trigger)
                            else:
                                utc_trigger = reminder.next_trigger
                            trigger_time_in_tz = utc_trigger.astimezone(quiet_manager.timezone)
                        except Exception as e:
                            trigger_time_in_tz = reminder.next_trigger
                    else:
                        # zoneinfo 时区
                        try:
                            if reminder.next_trigger.tzinfo is None:
                                import zoneinfo
                                utc_trigger = reminder.next_trigger.replace(tzinfo=zoneinfo.ZoneInfo('UTC'))
                            else:
                                utc_trigger = reminder.next_trigger
                            trigger_time_in_tz = utc_trigger.astimezone(quiet_manager.timezone)
                        except Exception as e:
                            trigger_time_in_tz = reminder.next_trigger
                else:
                    # 没有配置时区，使用本地时间
                    trigger_time_in_tz = TimeZoneUtils.to_local(reminder.next_trigger)
                
                current_period = quiet_manager._get_current_quiet_period(trigger_time_in_tz)
                
                # 获取时区名称用于显示
                timezone_name = getattr(quiet_manager.timezone, 'zone', None) if hasattr(quiet_manager.timezone, 'zone') else str(quiet_manager.timezone) if quiet_manager.timezone else 'Local'
                if timezone_name == 'None':
                    timezone_name = 'Local'
                
                if current_period:
                    print(f"\n⚠️ 静默时段提醒:")
                    print(f"   触发时间 {trigger_time_in_tz.strftime('%H:%M')} ({timezone_name}) 处于静默时段: {current_period.name}")
                    print(f"   该时段过滤阈值: {current_period.level_threshold.name}, 您的提醒级别: {reminder.priority.name}")
                    
                    if reminder.priority > current_period.level_threshold:
                        print(f"   ⚠️ 在守护进程模式下，此提醒会被过滤器阻止发送")
                        print(f"   解决方案：")
                        print(f"     1. 将提醒级别改为 {current_period.level_threshold.name} 或更高")
                        print(f"     2. 等待静默时段结束后提醒会自动发送")
                        print(f"     3. 手动调整过滤器级别: python main.py filter level {reminder.priority.name.lower()}")
                    else:
                        print(f"   ✅ 该提醒级别足够高，不会被静默时段影响")
                else:
                    print(f"\n✅ 该提醒不在静默时段内，将正常发送 (时区: {timezone_name})")
                    
        except Exception as e:
            # 静默时段检查失败不影响提醒创建
            print(f"\n⚠️ 静默时段检查失败: {e}")
            import traceback
            logger.debug(f"静默时段检查异常详情: {traceback.format_exc()}")

    def reset_quiet_hours_auto(self, args):
        """重新启用静默时段自动过滤器调整"""
        if not self.scheduler:
            print("错误: 调度器未运行，无法重置静默时段设置")
            print("请在守护进程模式下使用此命令")
            return
        
        try:
            self.scheduler.quiet_hours_manager.reset_user_modification()
            print("✅ 已重新启用静默时段自动过滤器调整")
            print("静默时段现在会根据配置自动调整通知过滤等级")
            
            # 强制检查当前状态
            self.scheduler.quiet_hours_manager.force_check()
            
            # 显示当前状态
            status = self.scheduler.quiet_hours_manager.get_status()
            if status['current_period']:
                print(f"当前处于静默时段: {status['current_period']}")
                print(f"过滤器等级已调整为: {status['current_filter_level']}")
            else:
                print("当前不在静默时段")
                
        except Exception as e:
            print(f"重置静默时段设置失败: {e}")

    def list_reminders(self, args):
        """列出提醒"""
        status_filter = None
        if args.status:
            status_filter = ReminderStatus(args.status)
        elif not args.all:
            status_filter = ReminderStatus.ACTIVE  # 默认只显示活跃的

        reminders = self.db.get_all_reminders(status_filter)

        if not reminders:
            print("没有找到提醒")
            return

        print(f"\n找到 {len(reminders)} 个提醒:\n")
        
        if args.compact:
            # 紧凑格式，便于快速浏览和复制ID
            print(f"{'序号':<4} {'ID':<36} {'标题':<25} {'状态':<8} {'优先级':<8}")
            print("-" * 85)
            for i, reminder in enumerate(reminders, 1):
                print(f"{i:<4} {reminder.id:<36} {reminder.title[:25]:<25} {reminder.status.value:<8} {reminder.priority.name:<8}")
        else:
            # 详细格式，显示更多信息
            for i, reminder in enumerate(reminders, 1):
                next_trigger_display = TimeZoneUtils.format_for_display(reminder.next_trigger, local_time=True) if reminder.next_trigger else 'N/A'
                
                # 时区信息显示
                from .models import TimeZoneHandling
                timezone_info = ""
                if reminder.timezone_handling == TimeZoneHandling.UTC:
                    timezone_info = " (UTC)"
                elif reminder.timezone_handling == TimeZoneHandling.SPECIFIC and reminder.specific_timezone:
                    timezone_info = f" ({reminder.specific_timezone})"
                
                print(f"[{i}] {reminder.title}")
                print(f"    ID: {reminder.id}")  # 完整ID，便于复制
                print(f"    状态: {reminder.status.value} | 优先级: {reminder.priority.name}")
                print(f"    下次触发: {next_trigger_display}{timezone_info}")
                if reminder.tags:
                    print(f"    标签: {', '.join(reminder.tags)}")
                print()  # 空行分隔

    def show_reminder(self, args):
        """显示提醒详情"""
        reminder = self.db.get_reminder(args.id)
        if not reminder:
            print(f"未找到ID为 {args.id} 的提醒")
            return

        print(f"\n提醒详情:")
        print(f"ID: {reminder.id}")
        print(f"标题: {reminder.title}")
        print(f"内容: {reminder.content}")
        print(f"标签: {', '.join(reminder.tags)}")
        print(f"优先级: {reminder.priority.name}")
        print(f"状态: {reminder.status.value}")

        # 显示时区设置信息
        from .models import TimeZoneHandling
        if reminder.timezone_handling == TimeZoneHandling.UTC:
            print(f"时区设置: UTC")
        elif reminder.timezone_handling == TimeZoneHandling.SPECIFIC and reminder.specific_timezone:
            print(f"时区设置: {reminder.specific_timezone}")
        else:
            print(f"时区设置: 本地时区")

        if reminder.trigger_at:
            utc_time = TimeZoneUtils.ensure_utc(reminder.trigger_at)
            local_time = TimeZoneUtils.to_local(reminder.trigger_at)
            
            print(f"触发时间:")
            print(f"  本地时间: {local_time.strftime('%Y-%m-%d %H:%M:%S %Z')}")
            print(f"  UTC时间: {utc_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
            
        elif reminder.duration:
            print(f"倒计时时长: {reminder.duration}")
            if reminder.countdown_start:
                print(f"开始时间: {TimeZoneUtils.format_for_display(reminder.countdown_start, local_time=True)}")

        if reminder.next_trigger:
            next_local = TimeZoneUtils.to_local(reminder.next_trigger)
            next_utc = TimeZoneUtils.ensure_utc(reminder.next_trigger)
            print(f"下次触发:")
            print(f"  本地时间: {next_local.strftime('%Y-%m-%d %H:%M:%S %Z')}")
            print(f"  UTC时间: {next_utc.strftime('%Y-%m-%d %H:%M:%S UTC')}")

        print(f"创建时间: {TimeZoneUtils.format_for_display(reminder.created_at)}")
        print(f"更新时间: {TimeZoneUtils.format_for_display(reminder.updated_at)}")

        if reminder.last_triggered:
            print(f"最后触发: {TimeZoneUtils.format_for_display(reminder.last_triggered)}")

    def show_timezone_info(self, args):
        """显示时区信息"""
        try:
            from .global_timezone import get_global_timezone_manager
            timezone_manager = get_global_timezone_manager()
            
            info = timezone_manager.get_timezone_info()
            
            print("\n时区配置信息:")
            print(f"应用时区: {info['application_timezone']}")
            print(f"系统时区: {info['system_timezone']}")
            print(f"一致性检查: {'启用' if info['consistency_check'] else '禁用'}")
            print(f"不匹配行为: {info['mismatch_behavior']}")
            print(f"允许覆盖: {'是' if info['allow_override'] else '否'}")
            print(f"时区是否一致: {'是' if info['is_consistent'] else '否'}")
            
            if not info['is_consistent']:
                print(f"\n⚠️  警告: 应用时区与系统时区不一致")
                print(f"  建议: 确保系统时区设置正确，或修改配置文件中的 timezone.application_timezone")
                
        except Exception as e:
            print(f"获取时区信息失败: {e}")
    
    def check_timezone(self, args):
        """检查时区配置"""
        try:
            from .global_timezone import get_global_timezone_manager
            timezone_manager = get_global_timezone_manager()
            
            print("正在检查时区配置...")
            
            # 重新执行一致性检查
            info = timezone_manager.get_timezone_info()
            
            if info['is_consistent']:
                print("✅ 时区配置检查通过")
                print(f"   应用时区和系统时区都是: {info['application_timezone']}")
            else:
                print("⚠️  时区配置不一致")
                print(f"   应用时区: {info['application_timezone']}")
                print(f"   系统时区: {info['system_timezone']}")
                
                if info['mismatch_behavior'] == 'warn':
                    print("   当前配置: 仅警告，将使用应用时区")
                elif info['mismatch_behavior'] == 'error':
                    print("   当前配置: 严格模式，将阻止启动")
                else:
                    print("   当前配置: 忽略不一致")
                    
            # 验证时区有效性
            app_tz = info['application_timezone']
            if timezone_manager._validate_timezone(app_tz):
                offset_display = timezone_manager._get_timezone_offset_display(app_tz)
                print(f"✅ 应用时区有效: {app_tz} ({offset_display})")
            else:
                print(f"❌ 应用时区无效: {app_tz}")
                
        except Exception as e:
            print(f"时区检查失败: {e}")

    def edit_reminder(self, args):
        """编辑提醒"""
        reminder = self.db.get_reminder(args.id)
        if not reminder:
            print(f"未找到ID为 {args.id} 的提醒")
            return

        # 更新字段
        updated = False

        if args.title:
            reminder.title = args.title
            updated = True

        if args.content:
            reminder.content = args.content
            updated = True

        if args.priority:
            priority_map = {
                'critical': NotificationLevel.CRITICAL,
                'high': NotificationLevel.HIGH,
                'normal': NotificationLevel.NORMAL,
                'low': NotificationLevel.LOW,
                'debug': NotificationLevel.DEBUG
            }
            reminder.priority = priority_map[args.priority]
            updated = True

        if args.time:
            try:
                trigger_time = datetime.strptime(args.time, '%Y-%m-%d %H:%M:%S')
                # 假设输入的是本地时间，转换为UTC
                local_tz = datetime.now().astimezone().tzinfo
                trigger_time = trigger_time.replace(tzinfo=local_tz).astimezone(timezone.utc)
                reminder.trigger_at = trigger_time
                reminder.next_trigger = trigger_time
                reminder.duration = None  # 清除倒计时
                reminder.countdown_start = None
                updated = True
            except ValueError:
                print("错误: 时间格式不正确，应为 YYYY-MM-DD HH:MM:SS")
                return

        if updated:
            reminder.updated_at = datetime.now(timezone.utc)
            if self.db.save_reminder(reminder):
                print(f"更新提醒成功: {reminder.id}")

                # 如果调度器可用，重新加载
                if self.scheduler:
                    self.scheduler._reload_reminders()
            else:
                print("保存提醒失败")
        else:
            print("没有指定要更新的字段")

    def delete_reminder(self, args):
        """删除提醒"""
        # 首先检查提醒是否存在
        reminder = self.db.get_reminder(args.id)
        if not reminder:
            print(f"错误: 未找到ID为 '{args.id}' 的提醒")
            print("提示: 使用 'list' 命令查看所有提醒的完整ID")
            return
        
        # 显示要删除的提醒信息
        print(f"即将删除提醒:")
        print(f"  ID: {reminder.id}")
        print(f"  标题: {reminder.title}")
        print(f"  状态: {reminder.status.value}")
        
        # 执行删除操作
        try:
            if self.db.delete_reminder(args.id):
                print(f"✓ 删除提醒成功")

                # 如果调度器可用，从调度队列中移除
                if self.scheduler:
                    self.scheduler.remove_reminder(args.id)
                    print(f"✓ 已从调度队列中移除")
            else:
                print(f"✗ 删除提醒失败: 数据库操作返回失败")
                print("可能原因: 提醒已被其他进程删除")
        except Exception as e:
            print(f"✗ 删除提醒失败: {e}")
            logger.error(f"删除提醒异常: {args.id} - {e}")

    def pause_reminder(self, args):
        """暂停提醒"""
        reminder = self.db.get_reminder(args.id)
        if not reminder:
            print(f"未找到ID为 {args.id} 的提醒")
            return

        reminder.pause()
        if self.db.save_reminder(reminder):
            print(f"暂停提醒成功: {args.id}")

            # 如果调度器可用，重新加载
            if self.scheduler:
                self.scheduler.remove_reminder(args.id)
        else:
            print("保存提醒失败")

    def resume_reminder(self, args):
        """恢复提醒"""
        reminder = self.db.get_reminder(args.id)
        if not reminder:
            print(f"未找到ID为 {args.id} 的提醒")
            return

        reminder.resume()
        if self.db.save_reminder(reminder):
            print(f"恢复提醒成功: {args.id}")

            # 如果调度器可用，添加到调度队列
            if self.scheduler:
                self.scheduler.add_reminder(reminder)
        else:
            print("保存提醒失败")

    def reset_reminder(self, args):
        """重置倒计时提醒"""
        reminder = self.db.get_reminder(args.id)
        if not reminder:
            print(f"未找到ID为 {args.id} 的提醒")
            return

        if not reminder.duration:
            print("该提醒不是倒计时类型")
            return

        reminder.reset_countdown()
        if self.db.save_reminder(reminder):
            print(f"重置倒计时成功: {args.id}")
            print(f"新的触发时间: {TimeZoneUtils.format_for_display(reminder.next_trigger, local_time=True)}")

            # 如果调度器可用，重新加载
            if self.scheduler:
                self.scheduler.add_reminder(reminder)
        else:
            print("保存提醒失败")

    def trigger_reminder(self, args):
        """立即触发提醒"""
        if self.scheduler:
            if self.scheduler.trigger_now(args.id):
                print(f"触发提醒成功: {args.id}")
            else:
                print(f"触发提醒失败: {args.id}")
        else:
            print("调度器不可用，无法触发提醒")

    def show_statistics(self, args):
        """显示统计信息"""
        stats = self.db.get_statistics()

        print("\n=== 提醒器统计信息 ===\n")

        # 按状态统计
        if 'by_status' in stats:
            print("按状态分布:")
            for status, count in stats['by_status'].items():
                print(f"  {status}: {count}")
            print()

        # 按优先级统计
        if 'by_priority' in stats:
            print("按优先级分布:")
            for priority, count in stats['by_priority'].items():
                print(f"  {priority}: {count}")
            print()

        # 通知成功率
        if 'notification_success_rate' in stats:
            print(f"通知成功率: {stats['notification_success_rate']}%")
            print()

        # 调度器状态
        if self.scheduler:
            status = self.scheduler.get_status()
            print("调度器状态:")
            print(f"  运行状态: {'运行中' if status['running'] else '已停止'}")
            print(f"  队列中提醒数: {status['queued_reminders']}")

            if status['next_triggers']:
                print("  接下来的触发时间:")
                for trigger_time, reminder_id in status['next_triggers']:
                    print(f"    {trigger_time} - {reminder_id[:8]}")

    def test_notification(self, args):
        """测试通知功能"""
        notifier = WindowsNotifier()
        if notifier.test_notification():
            print("通知测试成功")
        else:
            print("通知测试失败")

    def parse_duration(self, duration_str: str) -> Optional[timedelta]:
        """解析时长字符串"""
        try:
            # 支持的格式: 30s, 5m, 2h, 1d
            if duration_str.endswith('s'):
                seconds = int(duration_str[:-1])
                return timedelta(seconds=seconds)
            elif duration_str.endswith('m'):
                minutes = int(duration_str[:-1])
                return timedelta(minutes=minutes)
            elif duration_str.endswith('h'):
                hours = int(duration_str[:-1])
                return timedelta(hours=hours)
            elif duration_str.endswith('d'):
                days = int(duration_str[:-1])
                return timedelta(days=days)
            else:
                # 尝试解析为分钟数
                minutes = int(duration_str)
                return timedelta(minutes=minutes)
        except ValueError:
            return None

    def show_queue_status(self, args):
        """显示队列状态"""
        try:
            from reminder.database import ReminderDatabase
            
            db = ReminderDatabase("data/reminders.sqlite")
            queued_items = db.get_queue_items()
            
            if not queued_items:
                print("队列为空")
                return
            
            print(f"\n队列状态 (共 {len(queued_items)} 项):\n")
            print(f"{'ID':<10} {'类型':<10} {'提醒标题':<20} {'原始级别':<10} {'预定时间':<20}")
            print("-" * 80)
            
            for item in queued_items:
                # 获取提醒信息
                reminder = db.get_reminder(item['reminder_id'])
                title = reminder.title[:18] if reminder else "未知"
                
                # 从队列数据中获取原始级别
                queue_data = item.get('queue_data', {})
                original_level = queue_data.get('original_level', 'N/A')
                
                # 格式化时间
                scheduled_time = TimeZoneUtils.format_for_display(item['scheduled_time'], local_time=True)
                
                print(f"{item['reminder_id'][:8]:<10} {item['queue_type']:<10} {title:<20} {original_level:<10} {scheduled_time:<20}")
                
        except Exception as e:
            print(f"获取队列状态失败: {e}")
    
    def restore_queue_notifications(self, args):
        """恢复队列中的通知（智能恢复，考虑当前过滤状态）"""
        try:
            from reminder.notification_filter import NotificationLevelFilter
            from reminder.database import ReminderDatabase
            
            db = ReminderDatabase("data/reminders.sqlite")
            filter_obj = NotificationLevelFilter("config.yaml", db)
            
            # 获取当前队列状态
            queued_items = db.get_queue_items('filtered')
            if not queued_items:
                print("📋 队列为空，无需恢复")
                return
            
            print(f"📋 发现 {len(queued_items)} 个队列通知")
            print(f"🎯 当前过滤级别: {filter_obj.config.min_level.name}")
            
            # 分析哪些可以恢复
            can_restore = []
            will_be_filtered = []
            
            for item in queued_items:
                queue_data = item.get('queue_data', {})
                original_level_str = queue_data.get('original_level', 'DEBUG')
                
                try:
                    from reminder.models import NotificationLevel
                    original_level = NotificationLevel[original_level_str]
                    
                    if original_level <= filter_obj.config.min_level:
                        can_restore.append((item, original_level))
                    else:
                        will_be_filtered.append((item, original_level))
                except:
                    continue
            
            print(f"[√] 可以恢复: {len(can_restore)} 个")
            print(f"⚠️  仍会被过滤: {len(will_be_filtered)} 个")
            
            if will_be_filtered:
                print("\n⚠️  警告: 以下通知在当前过滤级别下仍会被过滤:")
                for item, level in will_be_filtered:
                    reminder = db.get_reminder(item['reminder_id'])
                    title = reminder.title if reminder else "未知"
                    print(f"   - {title} ({level.name})")
                
                response = input("\n是否继续恢复所有通知？(y/N): ").strip().lower()
                if response not in ['y', 'yes']:
                    print("❌ 恢复操作已取消")
                    return
            
            # 执行恢复
            restored_count = filter_obj.restore_filtered_notifications()
            
            if restored_count > 0:
                print(f"🎉 成功恢复了 {restored_count} 个队列通知")
                if will_be_filtered:
                    print("⚠️  注意: 某些通知可能会根据当前过滤设置被重新过滤")
            else:
                print("❌ 没有恢复任何通知")
                
        except Exception as e:
            print(f"恢复队列通知失败: {e}")
    
    def cleanup_queue(self, args):
        """清理过期队列项目（统一清理数据库和内存队列）"""
        try:
            from reminder.database import ReminderDatabase
            
            # 清理数据库队列
            db = ReminderDatabase("data/reminders.sqlite")
            db.cleanup_expired_queue_items()
            
            # 如果调度器运行中，也清理内存队列
            memory_cleaned = 0
            if self.scheduler and hasattr(self.scheduler, 'cleanup_filtered_notifications'):
                memory_cleaned = self.scheduler.cleanup_filtered_notifications()
            
            print("[√] 数据库队列清理完成")
            if memory_cleaned > 0:
                print(f"🧹 内存队列清理了 {memory_cleaned} 个过期项目")
            else:
                print("📋 内存队列无需清理")
                
        except Exception as e:
            print(f"清理队列失败: {e}")

    def show_filter_status(self, args):
        """显示通知过滤器状态"""
        if not self.scheduler:
            print("错误: 调度器未运行，无法获取过滤器状态")
            return

        status = self.scheduler.get_notification_filter_status()

        print("🎯 通知过滤器状态")
        print("=" * 40)
        print(f"状态: {'启用' if status['enabled'] else '禁用'}")
        print(f"最低等级: {status['current_min_level']}")
        print(f"过滤行为: {status['filtered_behavior']}")

        if status['queue_total'] > 0:
            print(f"\n📋 过滤队列状态:")
            print(f"总数: {status['queue_total']}")
            print(f"过期数: {status['queue_expired']}")
            print(f"最大保留时间: {status['queue_max_age_hours']} 小时")

            if status['queue_by_level']:
                print("按等级分布:")
                for level, count in status['queue_by_level'].items():
                    print(f"  {level}: {count}")
        else:
            print("\n📋 过滤队列: 空")

    def set_filter_level(self, args):
        """设置通知过滤等级"""
        if not self.scheduler:
            print("错误: 调度器未运行，无法设置过滤等级")
            return

        # 解析等级
        level_map = {
            'critical': NotificationLevel.CRITICAL,
            'high': NotificationLevel.HIGH,
            'normal': NotificationLevel.NORMAL,
            'low': NotificationLevel.LOW,
            'debug': NotificationLevel.DEBUG
        }

        new_level = level_map[args.min_level]

        # 更新过滤等级
        reprocessed_count = self.scheduler.update_notification_filter_level(new_level)

        print(f"[√] 通知过滤等级已更新为: {new_level.name}")

        if reprocessed_count > 0:
            print(f"📤 重新发送了 {reprocessed_count} 个排队通知")

    def set_filter_behavior(self, args):
        """设置通知过滤行为"""
        if not self.scheduler:
            print("错误: 调度器未运行，无法设置过滤行为")
            return

        # 设置过滤行为
        self.scheduler.set_notification_filter_behavior(args.behavior)

        print(f"[√] 通知过滤行为已更新为: {args.behavior}")

        # 显示行为说明
        behavior_descriptions = {
            'ignore': '完全忽略被过滤的通知',
            'silent': '静默发送被过滤的通知（无声音）',
            'queue': '将被过滤的通知加入队列，等待过滤等级改变后重新发送',
            'log_only': '只记录被过滤的通知到日志，不发送'
        }

        if args.behavior in behavior_descriptions:
            print(f"📝 说明: {behavior_descriptions[args.behavior]}")
    
    # 静默时段管理方法
    def show_quiet_hours_status(self, args):
        """显示静默时段当前状态"""
        if not self.scheduler:
            print("错误: 调度器未运行，无法获取静默时段状态")
            print("请在守护进程模式下使用此命令")
            return
        
        try:
            status = self.scheduler.quiet_hours_manager.get_status()
            
            print("🔇 静默时段状态")
            print("=" * 50)
            
            print(f"📊 基本状态:")
            
            # 检查配置是否启用静默时段
            config_enabled = self.scheduler.quiet_hours_manager.config.get('quiet_hours', {}).get('enabled', True)
            print(f"  功能启用: {'✅ 已启用' if config_enabled else '❌ 已禁用'}")
            
            # 检查监控线程是否运行（守护进程模式）
            monitoring_running = status['enabled']
            print(f"  监控状态: {'✅ 运行中' if monitoring_running else '⏸️  未启动 (CLI模式)'}")
            
            print(f"  时段数量: {status['quiet_periods_count']} 个")
            print(f"  自动调整: {'✅ 活跃' if not status['user_modified_filter'] else '❌ 禁用'}")
            
            # 检查临时禁用状态
            if status['temporarily_disabled']:
                print(f"  临时状态: ⏸️ 已禁用至 {status['disable_until']}")
            elif not config_enabled:
                print(f"  临时状态: ❌ 配置禁用")
            else:
                print(f"  临时状态: ✅ 正常运行")
            
            print(f"\n⏰ 当前状态:")
            if status.get('timezone'):
                print(f"  时区: {status['timezone']}")
                print(f"  当前时间: {status.get('current_time_full', status['current_time'])}")
            
            if status['current_period']:
                print(f"  当前时段: 🔇 {status['current_period']}")
            else:
                print(f"  当前时段: 🔔 无 (活跃状态)")
            
            print(f"\n🎛️ 过滤器状态:")
            print(f"  当前等级: {status['current_filter_level']}")
            if status['original_filter_level']:
                print(f"  原始等级: {status['original_filter_level']}")
            
            if status['user_modified_filter']:
                print(f"  ⚠️ 用户已手动修改过滤器，自动调整已禁用")
            
            if status['temporarily_disabled']:
                print(f"  ⏸️ 临时禁用至: {status['disable_until']}")
            
            print(f"\n📈 变更历史:")
            print(f"  过滤器变更次数: {status['filter_changes']}")
                
        except Exception as e:
            print(f"获取静默时段状态失败: {e}")
    
    def show_quiet_hours_config(self, args):
        """显示静默时段配置"""
        try:
            import yaml
            with open('config.yaml', 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            
            quiet_config = config.get('quiet_hours', {})
            
            print("🔧 静默时段配置")
            print("=" * 50)
            
            print(f"启用状态: {'✅ 启用' if quiet_config.get('enabled', False) else '❌ 禁用'}")
            
            # 显示工作日配置
            weekdays = quiet_config.get('weekdays', {})
            if weekdays:
                print(f"\n📅 工作日时段 (周一至周五):")
                for name, period in weekdays.items():
                    start = period.get('start', 'N/A')
                    end = period.get('end', 'N/A')
                    threshold = period.get('level_threshold', 'N/A')
                    print(f"  • {name}: {start} - {end} (阈值: {threshold})")
            
            # 显示周末配置
            weekends = quiet_config.get('weekends', {})
            if weekends:
                print(f"\n🎮 周末时段 (周六至周日):")
                for name, period in weekends.items():
                    start = period.get('start', 'N/A')
                    end = period.get('end', 'N/A')
                    threshold = period.get('level_threshold', 'N/A')
                    print(f"  • {name}: {start} - {end} (阈值: {threshold})")
            
            # 显示行为配置
            behavior = quiet_config.get('behavior', 'N/A')
            print(f"\n⚙️ 默认行为: {behavior}")
            
        except Exception as e:
            print(f"读取静默时段配置失败: {e}")
    
    def disable_quiet_hours(self, args):
        """临时禁用静默时段"""
        if not self.scheduler:
            print("错误: 调度器未运行，无法禁用静默时段")
            print("请在守护进程模式下使用此命令")
            return
        
        duration = args.duration or 60  # 默认60分钟
        
        try:
            # 获取禁用前的状态
            status_before = self.scheduler.quiet_hours_manager.get_status()
            current_period_before = status_before['current_period']
            
            self.scheduler.quiet_hours_manager.temporarily_disable_quiet_hours(duration)
            
            print(f"⏸️ 静默时段已临时禁用 {duration} 分钟")
            print(f"📝 作用：在指定时间内停止静默时段的自动过滤器调整")
            
            # 显示禁用截止时间
            from datetime import datetime, timedelta
            disable_until = datetime.now() + timedelta(minutes=duration)
            print(f"📅 将于 {disable_until.strftime('%H:%M')} 自动重新启用")
            
            # 解释当前行为
            if current_period_before:
                print(f"🔄 已退出静默时段 '{current_period_before}'，过滤器可能已调整")
            
            # 显示当前过滤器状态
            status = self.scheduler.quiet_hours_manager.get_status()
            print(f"🎛️ 当前过滤器等级: {status['current_filter_level']}")
            
            print(f"\n💡 提示:")
            print(f"   • 现在可以使用 'filter level <等级>' 命令调整过滤器")
            print(f"   • 手动调整过滤器将触发用户修改标志，禁用自动调整")
            print(f"   • 使用 'quiet enable --reset' 可重置用户修改标志")
            print(f"   • 临时禁用状态会在重启后保持有效")
            
        except Exception as e:
            print(f"禁用静默时段失败: {e}")
    
    def enable_quiet_hours(self, args):
        """重新启用静默时段"""
        if not self.scheduler:
            print("错误: 调度器未运行，无法启用静默时段")
            print("请在守护进程模式下使用此命令")
            return
        
        try:
            # 如果指定了 --reset 选项，重置用户修改标志
            if hasattr(args, 'reset') and args.reset:
                self.scheduler.quiet_hours_manager.reset_user_modification()
                print("🔄 已重置用户修改标志，静默时段自动调整已恢复")
            
            # 重新启用静默时段
            self.scheduler.quiet_hours_manager.enable_quiet_hours()
            print("✅ 静默时段已重新启用")
            
            # 显示当前状态
            status = self.scheduler.quiet_hours_manager.get_status()
            if status['current_period']:
                print(f"🔇 当前处于静默时段: {status['current_period']}")
                print(f"🎛️ 过滤器等级已调整为: {status['current_filter_level']}")
            else:
                print(f"🔔 当前不在静默时段")
                
            # 显示自动调整状态
            if status['user_modified_filter']:
                print(f"⚠️ 注意：用户曾手动修改过滤器，自动调整仍被禁用")
                print(f"💡 使用 'quiet enable --reset' 来重置并恢复自动调整")
            else:
                print(f"🤖 自动调整功能已启用")
                
        except Exception as e:
            print(f"启用静默时段失败: {e}")
    
    def test_quiet_hours(self, args):
        """测试指定时间的静默时段判断"""
        try:
            from datetime import datetime, date
            import yaml
            
            # 解析时间
            test_time_str = args.time
            test_date_str = args.date or datetime.now().strftime('%Y-%m-%d')
            
            test_datetime = datetime.strptime(f"{test_date_str} {test_time_str}", '%Y-%m-%d %H:%M')
            
            # 创建管理器来获取时区信息
            with open('config.yaml', 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            
            from .quiet_hours_filter import QuietHoursFilterManager
            from .notification_filter import NotificationLevelFilter
            
            temp_filter = NotificationLevelFilter('config.yaml')
            quiet_manager = QuietHoursFilterManager(config, temp_filter)
            
            # 将测试时间转换为配置的时区
            if quiet_manager.timezone:
                try:
                    # 尝试 pytz 的 localize 方法
                    localize_method = getattr(quiet_manager.timezone, 'localize', None)
                    if localize_method:
                        test_datetime = localize_method(test_datetime)
                    else:
                        # 如果没有 localize 方法，则是 zoneinfo 时区
                        test_datetime = test_datetime.replace(tzinfo=quiet_manager.timezone)
                except Exception as e:
                    logger.warning(f"时区转换失败: {e}")
            
            # 获取时区信息
            timezone_name = getattr(quiet_manager.timezone, 'zone', None) if hasattr(quiet_manager.timezone, 'zone') else str(quiet_manager.timezone) if quiet_manager.timezone else 'Local'
            if timezone_name == 'None':
                timezone_name = 'Local'
            
            print(f"🧪 测试时间: {test_datetime.strftime('%Y-%m-%d %H:%M')} (周{test_datetime.weekday() + 1})")
            print(f"🌍 时区: {timezone_name}")
            print("=" * 60)
            
            # 检查该时间点是否在静默时段
            current_period = quiet_manager._get_current_quiet_period(test_datetime)
            
            if current_period:
                print(f"🔇 该时间处于静默时段: {current_period.name}")
                print(f"📊 时段详情:")
                print(f"  时间范围: {current_period.start_time} - {current_period.end_time}")
                print(f"  等级阈值: {current_period.level_threshold.name}")
                print(f"  适用星期: {current_period.days_of_week}")
                
                # 测试不同等级的通知
                print(f"\n🔔 不同等级通知的处理结果:")
                from .models import NotificationLevel
                for level in NotificationLevel:
                    if level <= current_period.level_threshold:
                        result = "✅ 通过 (等级足够高)"
                    else:
                        result = "🔇 被过滤 (等级不够)"
                    print(f"  {level.name}: {result}")
            else:
                print(f"🔔 该时间不在任何静默时段内，所有通知都会正常发送")
                
        except ValueError as e:
            print(f"时间格式错误: {e}")
            print("正确格式: HH:MM (如: 14:30)")
        except Exception as e:
            print(f"测试失败: {e}")

    def _check_daemon_status(self) -> dict:
        """检查守护进程状态"""
        try:
            from .process_manager import ProcessManager
            process_manager = ProcessManager()
            return process_manager.get_daemon_status()
        except Exception as e:
            logger.debug(f"检查守护进程状态失败: {e}")
            return {'running': False, 'error': str(e)}
            import traceback
            logger.debug(f"测试异常详情: {traceback.format_exc()}")

    # ======================================
    # RRule 重复规则相关命令
    # ======================================
    
    def create_recurring_reminder(self, args):
        """创建重复提醒"""
        try:
            # 解析优先级
            priority_map = {
                'critical': NotificationLevel.CRITICAL,
                'high': NotificationLevel.HIGH,
                'normal': NotificationLevel.NORMAL,
                'low': NotificationLevel.LOW,
                'debug': NotificationLevel.DEBUG
            }
            priority = priority_map[args.priority]
            
            # 解析时区处理方式
            timezone_map = {
                'local': TimeZoneHandling.LOCAL,
                'utc': TimeZoneHandling.UTC,
                'floating': TimeZoneHandling.FLOATING
            }
            timezone_handling = timezone_map[args.timezone]
            
            # 解析开始时间并添加时区信息
            start_time_naive = datetime.strptime(args.time, '%Y-%m-%d %H:%M:%S')
            
            # 根据timezone_handling添加时区信息
            if timezone_handling == TimeZoneHandling.LOCAL:
                from .global_timezone import get_application_timezone
                app_tz_name = get_application_timezone()
                import zoneinfo
                app_tz = zoneinfo.ZoneInfo(app_tz_name)
                start_time = start_time_naive.replace(tzinfo=app_tz)
            elif timezone_handling == TimeZoneHandling.UTC:
                import zoneinfo
                start_time = start_time_naive.replace(tzinfo=zoneinfo.ZoneInfo('UTC'))
            else:  # FLOATING
                start_time = start_time_naive
            
            # 验证RRule
            parser = RRuleParser()
            is_valid, errors = parser.validate_rrule_string(args.rrule)
            
            if not is_valid:
                print(f"❌ 无效的RRule表达式:")
                for error in errors:
                    print(f"  • {error}")
                return
            
            # 解析RRule信息
            rrule_info = parser.parse_rrule(args.rrule, start_time, timezone_handling)
            
            # 解析标签
            tags = []
            if args.tags:
                tags = [tag.strip() for tag in args.tags.split(',') if tag.strip()]
            
            # 创建重复提醒
            reminder = Reminder(
                title=args.title,
                content=args.content,
                priority=priority,
                trigger_at=start_time,
                rrule=args.rrule,
                rrule_info=rrule_info,
                timezone_handling=timezone_handling,
                tags=tags,
                status=ReminderStatus.ACTIVE
            )
            
            # 保存到数据库
            if self.db.save_reminder(reminder):
                print(f"✅ 重复提醒创建成功!")
                print(f"📋 ID: {reminder.id}")
                print(f"🔔 标题: {reminder.title}")
                print(f"🔄 规则: {args.rrule}")
                print(f"📊 复杂度: {rrule_info.complexity.name}")
                print(f"🔢 预估次数: {rrule_info.estimated_occurrences or '无限'}")
                
                # 显示接下来几次触发时间
                if rrule_info.next_occurrences_cache:
                    print(f"📅 接下来的触发时间:")
                    for i, dt in enumerate(rrule_info.next_occurrences_cache[:5], 1):
                        local_dt = dt.astimezone()
                        print(f"  {i}. {local_dt.strftime('%Y-%m-%d %H:%M:%S')}")
                
                # 如果调度器可用，通知重新加载（具体方法待实现）
                if self.scheduler:
                    try:
                        # TODO: 实现scheduler的reload_reminders方法
                        print("🔄 提醒已保存，守护进程将自动检测到变化")
                    except:
                        print("⚠️ 守护进程可能需要重启以加载新提醒")
            else:
                print("❌ 保存提醒失败")
                
        except ValueError as e:
            print(f"❌ 时间格式错误: {e}")
            print("正确格式: YYYY-MM-DD HH:MM:SS (如: 2025-08-17 09:30:00)")
        except Exception as e:
            print(f"❌ 创建重复提醒失败: {e}")
            logger.error(f"创建重复提醒异常: {e}")
    
    def create_recurring_from_template(self, args):
        """使用模板创建重复提醒"""
        try:
            # 获取模板
            if args.template in COMMON_RRULES:
                rrule_string = COMMON_RRULES[args.template]
            else:
                # 使用构建器创建简单模板
                builder = RRuleBuilder()
                if args.template == 'daily':
                    rrule_string = builder.daily().build()
                elif args.template == 'weekly':
                    rrule_string = builder.weekly().build()
                elif args.template == 'monthly':
                    rrule_string = builder.monthly().build()
                elif args.template == 'yearly':
                    rrule_string = builder.yearly().build()
                else:
                    print(f"❌ 未知的模板: {args.template}")
                    return
            
            # 如果指定了次数，添加COUNT
            if args.count:
                if 'COUNT=' not in rrule_string:
                    rrule_string += f";COUNT={args.count}"
                else:
                    print("⚠️ 模板已包含COUNT参数，忽略--count选项")
            
            print(f"📋 使用模板: {args.template}")
            print(f"🔄 生成的RRule: {rrule_string}")
            
            # 创建一个临时的args对象来复用create_recurring_reminder方法
            from argparse import Namespace
            
            temp_args = Namespace()
            temp_args.title = args.title
            temp_args.content = args.content
            temp_args.time = args.time
            temp_args.priority = args.priority
            temp_args.tags = args.tags
            temp_args.timezone = 'local'
            temp_args.rrule = rrule_string
            
            self.create_recurring_reminder(temp_args)
            
        except Exception as e:
            print(f"❌ 使用模板创建提醒失败: {e}")
            logger.error(f"模板创建异常: {e}")
    
    def list_recurring_reminders(self, args):
        """列出重复提醒"""
        try:
            # 获取所有提醒
            if args.all:
                reminders = self.db.get_all_reminders()
            else:
                # 使用过滤参数获取活跃状态的提醒
                reminders = self.db.get_all_reminders(ReminderStatus.ACTIVE)
            
            # 过滤出重复提醒
            recurring_reminders = [r for r in reminders if r.is_recurring()]
            
            if not recurring_reminders:
                print("📭 没有找到重复提醒")
                return
            
            print(f"🔄 重复提醒列表 ({len(recurring_reminders)} 个)")
            print("=" * 80)
            
            for reminder in recurring_reminders:
                if args.compact:
                    # 紧凑格式
                    status_icon = self._get_status_icon(reminder.status)
                    priority_icon = self._get_priority_icon(reminder.priority)
                    next_trigger = "未知"
                    if reminder.next_trigger:
                        next_trigger = reminder.next_trigger.astimezone().strftime('%m-%d %H:%M')
                    
                    rrule_display = reminder.rrule[:40] if reminder.rrule else "一次性"
                    print(f"{status_icon}{priority_icon} {reminder.title[:30]:30} | {next_trigger} | {rrule_display}")
                else:
                    # 详细格式
                    print(f"📋 {reminder.title}")
                    print(f"   ID: {reminder.id}")
                    print(f"   状态: {self._get_status_display(reminder.status)}")
                    print(f"   优先级: {self._get_priority_display(reminder.priority)}")
                    print(f"   RRule: {reminder.rrule}")
                    
                    if reminder.rrule_info:
                        print(f"   复杂度: {reminder.rrule_info.complexity.name}")
                        print(f"   预估次数: {reminder.rrule_info.estimated_occurrences or '无限'}")
                    
                    if reminder.next_trigger:
                        next_local = reminder.next_trigger.astimezone()
                        print(f"   下次触发: {next_local.strftime('%Y-%m-%d %H:%M:%S')}")
                    
                    if reminder.tags:
                        print(f"   标签: {', '.join(reminder.tags)}")
                    
                    print()
            
        except Exception as e:
            print(f"❌ 列出重复提醒失败: {e}")
            logger.error(f"列出重复提醒异常: {e}")
    
    def validate_rrule(self, args):
        """验证RRule表达式"""
        try:
            parser = RRuleParser()
            is_valid, errors = parser.validate_rrule_string(args.rrule)
            
            print(f"🔍 验证RRule: {args.rrule}")
            print("=" * 60)
            
            if is_valid:
                print("✅ RRule表达式有效")
                
                # 解析详细信息
                start_time = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)
                rrule_info = parser.parse_rrule(args.rrule, start_time)
                
                print(f"📊 复杂度: {rrule_info.complexity.name}")
                print(f"🔢 预估次数: {rrule_info.estimated_occurrences or '无限'}")
                print(f"💾 缓存大小: {len(rrule_info.next_occurrences_cache)}")
                
                if rrule_info.parse_errors:
                    print(f"⚠️ 警告:")
                    for warning in rrule_info.parse_errors:
                        print(f"  • {warning}")
            else:
                print("❌ RRule表达式无效")
                print("错误:")
                for error in errors:
                    print(f"  • {error}")
                
        except Exception as e:
            print(f"❌ 验证失败: {e}")
            logger.error(f"RRule验证异常: {e}")
    
    def preview_rrule(self, args):
        """预览RRule触发时间"""
        try:
            # 解析开始时间
            start_time = datetime.strptime(args.start, '%Y-%m-%d %H:%M:%S')
            
            # 解析时区处理
            timezone_handling = TimeZoneHandling.LOCAL if args.timezone == 'local' else TimeZoneHandling.UTC
            
            parser = RRuleParser()
            
            # 验证RRule
            is_valid, errors = parser.validate_rrule_string(args.rrule)
            if not is_valid:
                print(f"❌ 无效的RRule表达式:")
                for error in errors:
                    print(f"  • {error}")
                return
            
            # 解析RRule
            rrule_info = parser.parse_rrule(args.rrule, start_time, timezone_handling)
            
            print(f"🔍 预览RRule: {args.rrule}")
            print(f"⏰ 开始时间: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"📊 复杂度: {rrule_info.complexity.name}")
            print("=" * 60)
            
            if rrule_info.next_occurrences_cache:
                print(f"📅 接下来的 {min(args.count, len(rrule_info.next_occurrences_cache))} 次触发时间:")
                
                for i, dt in enumerate(rrule_info.next_occurrences_cache[:args.count], 1):
                    if args.timezone == 'local':
                        display_dt = dt.astimezone()
                        timezone_str = display_dt.strftime('%Z')
                    else:
                        display_dt = dt
                        timezone_str = 'UTC'
                    
                    print(f"  {i:2d}. {display_dt.strftime('%Y-%m-%d %H:%M:%S')} ({timezone_str})")
                    
                    # 计算间隔
                    if i == 1:
                        first_dt = dt
                    elif i == 2:
                        interval = dt - first_dt
                        print(f"      间隔: {interval}")
            else:
                print("❌ 无法计算触发时间")
                
        except ValueError as e:
            print(f"❌ 时间格式错误: {e}")
            print("正确格式: YYYY-MM-DD HH:MM:SS")
        except Exception as e:
            print(f"❌ 预览失败: {e}")
            logger.error(f"RRule预览异常: {e}")
    
    def interactive_rrule_builder(self, args):
        """交互式RRule构建器"""
        print("🔧 交互式RRule构建器")
        print("=" * 50)
        
        try:
            builder = RRuleBuilder()
            
            # 选择频率
            print("\n1. 选择重复频率:")
            print("   1) 每天 (DAILY)")
            print("   2) 每周 (WEEKLY)")
            print("   3) 每月 (MONTHLY)")
            print("   4) 每年 (YEARLY)")
            
            freq_choice = input("请选择 (1-4): ").strip()
            freq_map = {'1': 'daily', '2': 'weekly', '3': 'monthly', '4': 'yearly'}
            
            if freq_choice not in freq_map:
                print("❌ 无效选择")
                return
            
            freq = freq_map[freq_choice]
            
            # 设置间隔
            print(f"\n2. 设置间隔 (默认每1次):")
            interval_input = input("间隔 (直接回车使用默认值1): ").strip()
            interval = int(interval_input) if interval_input.isdigit() else 1
            
            # 根据频率构建基础规则
            if freq == 'daily':
                builder.daily(interval)
            elif freq == 'weekly':
                builder.weekly(interval)
            elif freq == 'monthly':
                builder.monthly(interval)
            elif freq == 'yearly':
                builder.yearly(interval)
            
            # 特殊条件
            if freq in ['daily', 'weekly']:
                print(f"\n3. 选择星期几 (可选):")
                print("   输入星期代码，用逗号分隔 (MO,TU,WE,TH,FR,SA,SU)")
                print("   直接回车跳过")
                weekdays_input = input("星期几: ").strip()
                
                if weekdays_input:
                    weekdays = [day.strip().upper() for day in weekdays_input.split(',')]
                    builder.on_weekdays(weekdays)
            
            elif freq == 'monthly':
                print(f"\n3. 选择月度模式:")
                print("   1) 指定日期 (如: 1,15表示每月1号和15号)")
                print("   2) 跳过")
                monthly_choice = input("请选择 (1-2): ").strip()
                
                if monthly_choice == '1':
                    days_input = input("日期 (用逗号分隔): ").strip()
                    if days_input:
                        try:
                            days = [int(day.strip()) for day in days_input.split(',')]
                            builder.on_month_day(days)
                        except ValueError:
                            print("⚠️ 日期格式错误，跳过")
            
            # 限制条件
            print(f"\n4. 设置限制 (可选):")
            print("   1) 限制次数")
            print("   2) 跳过")
            limit_choice = input("请选择 (1-2): ").strip()
            
            if limit_choice == '1':
                count_input = input("重复次数: ").strip()
                if count_input.isdigit():
                    builder.count(int(count_input))
            
            # 构建并显示结果
            rrule_string = builder.build()
            
            print(f"\n✅ 构建完成!")
            print(f"🔄 RRule: {rrule_string}")
            
            # 验证并预览
            parser = RRuleParser()
            start_time = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)
            rrule_info = parser.parse_rrule(rrule_string, start_time)
            
            print(f"📊 复杂度: {rrule_info.complexity.name}")
            print(f"🔢 预估次数: {rrule_info.estimated_occurrences or '无限'}")
            
            if rrule_info.next_occurrences_cache:
                print(f"📅 前5次触发时间:")
                for i, dt in enumerate(rrule_info.next_occurrences_cache[:5], 1):
                    local_dt = dt.astimezone()
                    print(f"  {i}. {local_dt.strftime('%Y-%m-%d %H:%M:%S')}")
            
            # 询问是否保存为提醒
            print(f"\n💾 是否创建为提醒? (y/N): ", end="")
            save_choice = input().strip().lower()
            
            if save_choice in ['y', 'yes']:
                title = input("提醒标题: ").strip()
                if title:
                    # 创建临时args来调用创建方法
                    from argparse import Namespace
                    
                    temp_args = Namespace()
                    temp_args.title = title
                    temp_args.content = input("提醒内容 (可选): ").strip()
                    temp_args.time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    temp_args.priority = 'normal'
                    temp_args.tags = None
                    temp_args.timezone = 'local'
                    temp_args.rrule = rrule_string
                    
                    self.create_recurring_reminder(temp_args)
            
        except KeyboardInterrupt:
            print(f"\n👋 构建器已退出")
        except Exception as e:
            print(f"❌ 构建器失败: {e}")
            logger.error(f"交互式构建器异常: {e}")
    
    def edit_recurring_rrule(self, args):
        """修改重复提醒的RRule"""
        try:
            # 获取提醒
            reminder = self.db.get_reminder(args.id)
            if not reminder:
                print(f"❌ 未找到ID为 {args.id} 的提醒")
                return
            
            if not reminder.is_recurring():
                print(f"❌ 该提醒不是重复提醒")
                return
            
            # 验证新的RRule
            parser = RRuleParser()
            is_valid, errors = parser.validate_rrule_string(args.rrule)
            
            if not is_valid:
                print(f"❌ 无效的RRule表达式:")
                for error in errors:
                    print(f"  • {error}")
                return
            
            # 解析新的RRule信息
            start_time = reminder.trigger_at or datetime.now()
            rrule_info = parser.parse_rrule(args.rrule, start_time, reminder.timezone_handling)
            
            # 显示变更信息
            print(f"📋 修改重复提醒: {reminder.title}")
            print(f"🔄 原RRule: {reminder.rrule}")
            print(f"🔄 新RRule: {args.rrule}")
            print(f"📊 新复杂度: {rrule_info.complexity.name}")
            
            # 确认修改
            confirm = input("确认修改? (y/N): ").strip().lower()
            if confirm not in ['y', 'yes']:
                print("❌ 已取消修改")
                return
            
            # 更新提醒
            reminder.rrule = args.rrule
            reminder.rrule_info = rrule_info
            reminder.updated_at = TimeZoneUtils.now_utc()
            
            if self.db.save_reminder(reminder):
                print(f"✅ RRule修改成功!")
                
                # 显示接下来几次触发时间
                if rrule_info.next_occurrences_cache:
                    print(f"📅 接下来的触发时间:")
                    for i, dt in enumerate(rrule_info.next_occurrences_cache[:5], 1):
                        local_dt = dt.astimezone()
                        print(f"  {i}. {local_dt.strftime('%Y-%m-%d %H:%M:%S')}")
                
                # 更新调度器（具体方法待实现）
                if self.scheduler:
                    try:
                        # TODO: 实现scheduler的reload_reminders方法
                        print("🔄 提醒已保存，守护进程将自动检测到变化")
                    except:
                        print("⚠️ 守护进程可能需要重启以加载新提醒")
            else:
                print("❌ 保存修改失败")
                
        except Exception as e:
            print(f"❌ 修改RRule失败: {e}")
            logger.error(f"修改RRule异常: {e}")
    
    def show_recurring_reminder(self, args):
        """显示重复提醒详情"""
        try:
            # 获取提醒
            reminder = self.db.get_reminder(args.id)
            if not reminder:
                print(f"❌ 未找到ID为 {args.id} 的提醒")
                return
            
            if not reminder.is_recurring():
                print(f"❌ 该提醒不是重复提醒")
                return
            
            print(f"🔄 重复提醒详情")
            print("=" * 60)
            print(f"📋 标题: {reminder.title}")
            print(f"📝 内容: {reminder.content or '(无)'}")
            print(f"🆔 ID: {reminder.id}")
            print(f"📊 状态: {self._get_status_display(reminder.status)}")
            print(f"⭐ 优先级: {self._get_priority_display(reminder.priority)}")
            
            if reminder.tags:
                print(f"🏷️ 标签: {', '.join(reminder.tags)}")
            
            print(f"🔄 RRule: {reminder.rrule}")
            print(f"🌍 时区处理: {reminder.timezone_handling.name}")
            
            if reminder.rrule_info:
                print(f"📊 复杂度: {reminder.rrule_info.complexity.name}")
                print(f"🔢 预估次数: {reminder.rrule_info.estimated_occurrences or '无限'}")
                print(f"💾 缓存状态: {'有效' if reminder.rrule_info.is_cache_valid() else '已过期'}")
            
            if reminder.trigger_at:
                trigger_local = reminder.trigger_at.astimezone()
                print(f"⏰ 开始时间: {trigger_local.strftime('%Y-%m-%d %H:%M:%S')}")
            
            if reminder.next_trigger:
                next_local = reminder.next_trigger.astimezone()
                print(f"⏭️ 下次触发: {next_local.strftime('%Y-%m-%d %H:%M:%S')}")
            
            if reminder.last_triggered:
                last_local = reminder.last_triggered.astimezone()
                print(f"✅ 上次触发: {last_local.strftime('%Y-%m-%d %H:%M:%S')}")
            
            # 显示接下来的N次触发时间
            if reminder.rrule_info and reminder.rrule_info.next_occurrences_cache:
                print(f"\n📅 接下来的 {args.next} 次触发时间:")
                for i, dt in enumerate(reminder.rrule_info.next_occurrences_cache[:args.next], 1):
                    local_dt = dt.astimezone()
                    print(f"  {i:2d}. {local_dt.strftime('%Y-%m-%d %H:%M:%S (%A)')}")
            
            created_local = reminder.created_at.astimezone()
            updated_local = reminder.updated_at.astimezone()
            print(f"\n📅 创建时间: {created_local.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"📅 更新时间: {updated_local.strftime('%Y-%m-%d %H:%M:%S')}")
            
        except Exception as e:
            print(f"❌ 显示重复提醒详情失败: {e}")
            logger.error(f"显示重复提醒详情异常: {e}")

    def _get_status_icon(self, status: ReminderStatus) -> str:
        """获取状态图标"""
        icons = {
            ReminderStatus.ACTIVE: "🟢",
            ReminderStatus.PAUSED: "🟡",
            ReminderStatus.COMPLETED: "✅",
            ReminderStatus.EXPIRED: "🔴",
            ReminderStatus.DELETED: "❌",
            ReminderStatus.SNOOZED: "😴"
        }
        return icons.get(status, "❓")
    
    def _get_priority_icon(self, priority: NotificationLevel) -> str:
        """获取优先级图标"""
        icons = {
            NotificationLevel.CRITICAL: "🚨",
            NotificationLevel.HIGH: "⚠️",
            NotificationLevel.NORMAL: "🔔",
            NotificationLevel.LOW: "ℹ️",
            NotificationLevel.DEBUG: "🔧"
        }
        return icons.get(priority, "❓")
    
    def _get_status_display(self, status: ReminderStatus) -> str:
        """获取状态显示文本"""
        displays = {
            ReminderStatus.ACTIVE: "🟢 活跃",
            ReminderStatus.PAUSED: "🟡 暂停",
            ReminderStatus.COMPLETED: "✅ 完成",
            ReminderStatus.EXPIRED: "🔴 过期",
            ReminderStatus.DELETED: "❌ 已删除",
            ReminderStatus.SNOOZED: "😴 延后"
        }
        return displays.get(status, f"❓ {status.value}")
    
    def _get_priority_display(self, priority: NotificationLevel) -> str:
        """获取优先级显示文本"""
        displays = {
            NotificationLevel.CRITICAL: "🚨 关键",
            NotificationLevel.HIGH: "⚠️ 高",
            NotificationLevel.NORMAL: "🔔 普通",
            NotificationLevel.LOW: "ℹ️ 低",
            NotificationLevel.DEBUG: "🔧 调试"
        }
        return displays.get(priority, f"❓ {priority.name}")

    # 🆕 Webhook 相关命令实现

    def show_webhook_status(self, args):
        """显示 Webhook 同步状态"""
        try:
            if not self.scheduler or not hasattr(self.scheduler, 'webhook_sync_manager'):
                print("❌ Webhook 功能不可用或未启用")
                return
            
            sync_manager = self.scheduler.webhook_sync_manager
            if not sync_manager:
                print("❌ Webhook 同步管理器未初始化")
                return
            
            status = sync_manager.get_sync_status()
            
            print("🌐 Webhook 同步状态")
            print("=" * 50)
            print(f"连接状态: {'🟢 已连接' if status['connection_status'] == 'connected' else '🔴 断开连接'}")
            print(f"连接信息: {status['connection_message']}")
            print(f"总提醒数: {status['total_reminders']}")
            print(f"已同步数: {status['synced_reminders']}")
            print(f"待同步数: {status['pending_sync']}")
            
            if status['last_sync']:
                last_sync = status['last_sync']
                if isinstance(last_sync, str):
                    from datetime import datetime
                    last_sync = datetime.fromisoformat(last_sync)
                local_time = last_sync.astimezone()
                print(f"最后同步: {local_time.strftime('%Y-%m-%d %H:%M:%S')}")
            else:
                print("最后同步: 从未同步")
            
            print(f"同步状态: {'🔄 同步中' if status['sync_in_progress'] else '⏸️ 空闲'}")
            
        except Exception as e:
            print(f"❌ 获取 Webhook 状态失败: {e}")
            logger.error(f"获取 Webhook 状态异常: {e}")

    def test_webhook_connection(self, args):
        """测试 Webhook 连接"""
        try:
            if not self.scheduler or not hasattr(self.scheduler, 'webhook_notifier'):
                print("❌ Webhook 功能不可用或未启用")
                return
            
            webhook_notifier = self.scheduler.webhook_notifier
            if not webhook_notifier:
                print("❌ Webhook 通知器未初始化")
                return
            
            print("🔄 测试 Webhook 连接...")
            success, message = webhook_notifier.test_connection()
            
            if success:
                print(f"✅ 连接测试成功: {message}")
            else:
                print(f"❌ 连接测试失败: {message}")
                
        except Exception as e:
            print(f"❌ 测试连接失败: {e}")
            logger.error(f"测试 Webhook 连接异常: {e}")

    def manual_webhook_sync(self, args):
        """手动同步提醒"""
        try:
            if not self.scheduler or not hasattr(self.scheduler, 'webhook_sync_manager'):
                print("❌ Webhook 功能不可用或未启用")
                return
            
            sync_manager = self.scheduler.webhook_sync_manager
            if not sync_manager:
                print("❌ Webhook 同步管理器未初始化")
                return
            
            print("🔄 开始手动同步...")
            stats = sync_manager.sync_reminders(force=args.force)
            
            print("✅ 同步完成")
            print(f"📤 上传: {stats['uploaded']} 个提醒")
            print(f"📥 下载: {stats['downloaded']} 个提醒")
            if stats['conflicts'] > 0:
                print(f"⚠️ 冲突: {stats['conflicts']} 个")
            if stats['errors'] > 0:
                print(f"❌ 错误: {stats['errors']} 个")
                
        except Exception as e:
            print(f"❌ 手动同步失败: {e}")
            logger.error(f"手动 Webhook 同步异常: {e}")

    def send_reminder_webhook(self, args):
        """发送单个提醒到远程服务"""
        try:
            if not self.scheduler or not hasattr(self.scheduler, 'webhook_notifier'):
                print("❌ Webhook 功能不可用或未启用")
                return
            
            webhook_notifier = self.scheduler.webhook_notifier
            if not webhook_notifier:
                print("❌ Webhook 通知器未初始化")
                return
            
            # 获取提醒
            reminder = self.db.get_reminder(args.id)
            if not reminder:
                print(f"❌ 未找到提醒: {args.id}")
                return
            
            print(f"📤 发送提醒到远程服务: {reminder.title}")
            success = webhook_notifier.send_reminder(reminder)
            
            if success:
                print("✅ 发送成功")
                # 保存更新后的提醒（可能包含remote_id）
                self.db.save_reminder(reminder)
            else:
                print("❌ 发送失败")
                
        except Exception as e:
            print(f"❌ 发送提醒失败: {e}")
            logger.error(f"发送提醒 Webhook 异常: {e}")

    def configure_webhook(self, args):
        """配置 Webhook 设置"""
        try:
            # 加载当前配置
            from .config_manager import get_config_manager
            config_manager = get_config_manager()
            
            # 更新配置
            changes_made = False
            
            if args.url:
                config_manager._raw_config.setdefault('notifications', {})
                config_manager._raw_config['notifications'].setdefault('webhook', {})
                config_manager._raw_config['notifications']['webhook']['base_url'] = args.url
                changes_made = True
                print(f"✅ 设置 API URL: {args.url}")
            
            if args.api_key:
                config_manager._raw_config.setdefault('notifications', {})
                config_manager._raw_config['notifications'].setdefault('webhook', {})
                config_manager._raw_config['notifications']['webhook']['api_key'] = args.api_key
                changes_made = True
                print("✅ 设置 API Key")
            
            if args.enable:
                config_manager._raw_config.setdefault('notifications', {})
                config_manager._raw_config['notifications'].setdefault('webhook', {})
                config_manager._raw_config['notifications']['webhook']['enabled'] = True
                changes_made = True
                print("✅ 启用 Webhook")
            
            if args.disable:
                config_manager._raw_config.setdefault('notifications', {})
                config_manager._raw_config['notifications'].setdefault('webhook', {})
                config_manager._raw_config['notifications']['webhook']['enabled'] = False
                changes_made = True
                print("✅ 禁用 Webhook")
            
            if changes_made:
                # 保存配置文件
                config_manager.save_config()
                print("💾 配置已保存，重启应用后生效")
            else:
                # 显示当前配置
                webhook_config = config_manager._raw_config.get('notifications', {}).get('webhook', {})
                print("🔧 当前 Webhook 配置:")
                print(f"  状态: {'🟢 启用' if webhook_config.get('enabled', False) else '🔴 禁用'}")
                print(f"  URL: {webhook_config.get('base_url', '未设置')}")
                print(f"  API Key: {'🔑 已设置' if webhook_config.get('api_key') else '❌ 未设置'}")
                print(f"  设备名: {webhook_config.get('device_name', 'Windows-Reminder')}")
                
        except Exception as e:
            print(f"❌ 配置 Webhook 失败: {e}")
            logger.error(f"配置 Webhook 异常: {e}")

    def handle_ai_command(self, args):
        """处理AI自然语言命令"""
        try:
            # 延迟导入，避免启动时的依赖问题
            from .ai_assistant import ReminderAIAssistant
            
            # 初始化AI助手（如果还没有）
            if not hasattr(self, 'ai_assistant'):
                from .config_manager import get_config_manager
                config_manager = get_config_manager()
                self.ai_assistant = ReminderAIAssistant(self, config_manager)
            
            if args.interactive:
                self._start_interactive_ai_mode()
            else:
                if not args.query:
                    print("请提供自然语言描述，或使用 -i 参数启动交互模式")
                    print("例如: python main.py ai '明天9点提醒我开会'")
                    print("或者: python main.py ai -i")
                    return
                
                user_input = ' '.join(args.query)
                session_id = str(__import__('uuid').uuid4())
                result = self.ai_assistant.process_input(user_input, session_id, auto_execute=True)
                print(result)
                
        except ImportError as e:
            print("❌ AI助手功能需要额外的依赖: Responsor. 请检查 utils.py 中是否有 Responsor 类可用")
            logger.error(f"AI助手导入失败: {e}")
        except Exception as e:
            print(f"❌ AI助手执行失败: {e}")
            logger.error(f"AI助手异常: {e}")

    def _start_interactive_ai_mode(self):
        """启动交互式AI模式"""
        print("🤖 智能提醒器AI助手启动！")
        print("💡 您可以用自然语言描述需求，例如:")
        print("   • 明天上午9点提醒我开会")
        print("   • 每天早上7点提醒我起床")
        print("   • 设置过滤器只显示高优先级通知")
        print("   • 禁用静默时段2小时")
        print("   • 输入 '退出' 结束对话")
        print()
        
        session_id = str(__import__('uuid').uuid4())
        
        while True:
            try:
                user_input = input("您> ").strip()
                if not user_input:
                    continue
                    
                if user_input.lower() in ['退出', 'exit', 'quit', 'q']:
                    break
                    
                result = self.ai_assistant.process_input(user_input, session_id)
                print(f"\n🤖 助手> {result}\n")
                
            except KeyboardInterrupt:
                break
            except EOFError:
                break
            except Exception as e:
                print(f"\n❌ 处理请求时发生错误: {e}\n")
                logger.error(f"交互式AI模式异常: {e}")
        
        print("\n👋 再见！感谢使用智能提醒器AI助手！")