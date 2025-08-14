import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from typing import Optional

from .models import Reminder, NotificationLevel, ReminderStatus, MissPolicy, QuietBehavior
from .database import ReminderDatabase
from .scheduler import SchedulerEngine
from .improved_notifier import ImprovedWindowsNotifier as WindowsNotifier
from .timezone_utils import TimeZoneUtils

# 导入日志
from logger import logger

class ReminderCLI:
    """提醒器命令行接口"""

    def __init__(self, database: ReminderDatabase, scheduler: Optional[SchedulerEngine] = None):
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

        # 创建提醒对象
        reminder = Reminder(
            title=args.title,
            content=args.content,
            tags=tags,
            priority=priority
        )

        # 解析时间
        if args.time and args.duration:
            print("错误: 不能同时指定触发时间和倒计时时长")
            return

        if args.time:
            try:
                # 解析时间字符串
                if ' ' in args.time:
                    # 包含日期和时间
                    trigger_time = TimeZoneUtils.parse_datetime_input(args.time, input_timezone=args.timezone)  # TODO 这里缺少时区的检查机制和提示
                else:
                    # 只有日期，默认时间为当前时间
                    current_time = datetime.now().strftime('%H:%M:%S')
                    trigger_time = TimeZoneUtils.parse_datetime_input(args.time, current_time, args.timezone)
                
                reminder.trigger_at = trigger_time
                reminder.next_trigger = trigger_time
                
                print(f"触发时间设置为: {TimeZoneUtils.format_for_display(trigger_time)}")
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

        # 保存到数据库
        if self.db.save_reminder(reminder):
            print(f"创建提醒成功: {reminder.id}")
            print(f"标题: {reminder.title}")
            print(f"触发时间: {TimeZoneUtils.format_for_display(reminder.next_trigger, local_time=True)}")

            # 如果调度器可用，添加到调度队列
            if self.scheduler:
                self.scheduler.add_reminder(reminder)
        else:
            print("保存提醒失败")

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
                
                print(f"[{i}] {reminder.title}")
                print(f"    ID: {reminder.id}")  # 完整ID，便于复制
                print(f"    状态: {reminder.status.value} | 优先级: {reminder.priority.name}")
                print(f"    下次触发: {next_trigger_display}")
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

        if reminder.trigger_at:
            print(f"触发时间: {TimeZoneUtils.format_for_display(reminder.trigger_at, local_time=True)}")
        elif reminder.duration:
            print(f"倒计时时长: {reminder.duration}")
            if reminder.countdown_start:
                print(f"开始时间: {TimeZoneUtils.format_for_display(reminder.countdown_start, local_time=True)}")

        if reminder.next_trigger:
            print(f"下次触发: {TimeZoneUtils.format_for_display(reminder.next_trigger)}")

        print(f"创建时间: {TimeZoneUtils.format_for_display(reminder.created_at)}")
        print(f"更新时间: {TimeZoneUtils.format_for_display(reminder.updated_at)}")

        if reminder.last_triggered:
            print(f"最后触发: {TimeZoneUtils.format_for_display(reminder.last_triggered)}")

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



