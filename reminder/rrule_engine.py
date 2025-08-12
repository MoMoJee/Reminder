import re
from datetime import datetime, timedelta, UTC
from typing import List, Optional, Dict, Any, Generator
from dateutil import rrule, tz
from dateutil.parser import parse as parse_datetime
import pytz

from .models import Reminder, RRuleFrequency
from logger import logger

class RRuleEngine:
    """RRULE 解析和计算引擎"""

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.max_occurrences = self.config.get('max_occurrences', 1000)
        self.lookahead_days = self.config.get('lookahead_days', 365)
        self.timezone_aware = self.config.get('timezone_aware', True)

        # RRULE频率映射
        self.freq_mapping = {
            'DAILY': rrule.DAILY,
            'WEEKLY': rrule.WEEKLY,
            'MONTHLY': rrule.MONTHLY,
            'YEARLY': rrule.YEARLY
        }

        # 星期映射
        self.weekday_mapping = {
            'MO': rrule.MO, 'TU': rrule.TU, 'WE': rrule.WE, 'TH': rrule.TH,
            'FR': rrule.FR, 'SA': rrule.SA, 'SU': rrule.SU
        }

    def parse_rrule(self, rrule_str: str, dtstart: datetime = None) -> Optional[rrule.rrule]:
        """解析RRULE字符串"""
        try:
            if not rrule_str:
                return None

            # 确保RRULE字符串格式正确
            if not rrule_str.upper().startswith('RRULE:'):
                rrule_str = f'RRULE:{rrule_str}'

            # 设置起始时间
            if dtstart is None:
                dtstart = datetime.now()

            # 确保时区信息
            if self.timezone_aware and dtstart.tzinfo is None:
                local_tz = tz.tzlocal()
                dtstart = dtstart.replace(tzinfo=local_tz)

            # 解析RRULE
            parsed_rrule = rrule.rrulestr(rrule_str, dtstart=dtstart)

            logger.debug(f"RRULE解析成功: {rrule_str}")
            return parsed_rrule

        except Exception as e:
            logger.error(f"RRULE解析失败: {rrule_str} - {e}")
            return None

    def calculate_next_occurrence(self, reminder: Reminder, after: datetime = None) -> Optional[datetime]:
        """计算下一次触发时间"""
        try:
            if not reminder.rrule:
                return reminder.trigger_at

            if after is None:
                after = datetime.now(UTC)

            # 解析RRULE
            parsed_rrule = self.parse_rrule(reminder.rrule, reminder.trigger_at or after)
            if not parsed_rrule:
                return None

            # 获取下一次触发时间
            next_occurrence = parsed_rrule.after(after, inc=False)

            if next_occurrence:
                # 检查是否超过截止时间或次数限制
                if reminder.rrule_until and next_occurrence > reminder.rrule_until:
                    logger.info(f"提醒已达到截止时间: {reminder.id}")
                    return None

                if reminder.rrule_count:
                    # 计算已经触发的次数
                    triggered_count = self._count_triggered_occurrences(reminder, next_occurrence)
                    if triggered_count >= reminder.rrule_count:
                        logger.info(f"提醒已达到重复次数限制: {reminder.id}")
                        return None

                logger.debug(f"计算得到下次触发时间: {reminder.id} -> {next_occurrence}")
                return next_occurrence

            return None

        except Exception as e:
            logger.error(f"计算下次触发时间失败: {reminder.id} - {e}")
            return None

    def calculate_occurrences_in_range(self, reminder: Reminder, start: datetime, end: datetime) -> List[datetime]:
        """计算指定时间范围内的所有触发时间"""
        try:
            if not reminder.rrule:
                if reminder.trigger_at and start <= reminder.trigger_at <= end:
                    return [reminder.trigger_at]
                return []

            parsed_rrule = self.parse_rrule(reminder.rrule, reminder.trigger_at or start)
            if not parsed_rrule:
                return []

            # 获取时间范围内的所有触发时间
            occurrences = list(parsed_rrule.between(start, end, inc=True))

            # 应用次数限制
            if reminder.rrule_count and len(occurrences) > reminder.rrule_count:
                occurrences = occurrences[:reminder.rrule_count]

            # 应用截止时间限制
            if reminder.rrule_until:
                occurrences = [occ for occ in occurrences if occ <= reminder.rrule_until]

            logger.debug(f"计算范围内触发时间: {reminder.id} -> {len(occurrences)}次")
            return occurrences

        except Exception as e:
            logger.error(f"计算范围内触发时间失败: {reminder.id} - {e}")
            return []

    def _count_triggered_occurrences(self, reminder: Reminder, before: datetime) -> int:
        """计算在指定时间之前已经触发的次数"""
        try:
            if not reminder.rrule or not reminder.trigger_at:
                return 0

            parsed_rrule = self.parse_rrule(reminder.rrule, reminder.trigger_at)
            if not parsed_rrule:
                return 0

            # 计算从开始到指定时间之前的所有触发时间
            occurrences = list(parsed_rrule.between(reminder.trigger_at, before, inc=False))
            return len(occurrences)

        except Exception as e:
            logger.error(f"计算已触发次数失败: {reminder.id} - {e}")
            return 0

    def validate_rrule(self, rrule_str: str) -> Dict[str, Any]:
        """验证RRULE字符串的有效性"""
        result = {
            'valid': False,
            'parsed': None,
            'errors': [],
            'warnings': [],
            'info': {}
        }

        try:
            if not rrule_str:
                result['errors'].append('RRULE字符串为空')
                return result

            # 尝试解析
            parsed_rrule = self.parse_rrule(rrule_str)
            if not parsed_rrule:
                result['errors'].append('RRULE解析失败')
                return result

            result['valid'] = True
            result['parsed'] = parsed_rrule

            # 提取RRULE信息
            rule_dict = self._parse_rrule_components(rrule_str)
            result['info'] = rule_dict

            # 检查潜在问题
            self._check_rrule_warnings(rule_dict, result['warnings'])

            logger.debug(f"RRULE验证成功: {rrule_str}")

        except Exception as e:
            result['errors'].append(f'验证异常: {str(e)}')
            logger.error(f"RRULE验证失败: {rrule_str} - {e}")

        return result

    def _parse_rrule_components(self, rrule_str: str) -> Dict[str, Any]:
        """解析RRULE字符串组件"""
        components = {}

        # 移除RRULE:前缀
        rule_part = rrule_str.upper()
        if rule_part.startswith('RRULE:'):
            rule_part = rule_part[6:]

        # 解析各个组件
        for component in rule_part.split(';'):
            if '=' in component:
                key, value = component.split('=', 1)
                components[key] = value

        return components

    def _check_rrule_warnings(self, rule_dict: Dict[str, str], warnings: List[str]):
        """检查RRULE的潜在问题"""

        # 检查无限重复
        if 'COUNT' not in rule_dict and 'UNTIL' not in rule_dict:
            warnings.append('无限重复规则，建议设置COUNT或UNTIL限制')

        # 检查过高的重复频率
        if rule_dict.get('FREQ') == 'DAILY':
            interval = int(rule_dict.get('INTERVAL', '1'))
            if interval == 1:
                warnings.append('每日重复可能产生大量提醒')

        # 检查COUNT是否过大
        count = rule_dict.get('COUNT')
        if count and int(count) > self.max_occurrences:
            warnings.append(f'重复次数({count})超过建议最大值({self.max_occurrences})')

        # 检查复杂规则
        complex_rules = ['BYSETPOS', 'BYWEEKNO', 'BYYEARDAY']
        if any(rule in rule_dict for rule in complex_rules):
            warnings.append('使用了复杂的RRULE规则，请仔细验证结果')

    def generate_rrule_examples(self) -> Dict[str, str]:
        """生成常用的RRULE示例"""
        return {
            "每天上午9点": "FREQ=DAILY;BYHOUR=9;BYMINUTE=0",
            "工作日每天": "FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR",
            "每周一上午10点": "FREQ=WEEKLY;BYDAY=MO;BYHOUR=10;BYMINUTE=0",
            "每月15日": "FREQ=MONTHLY;BYMONTHDAY=15",
            "每月第一个周一": "FREQ=MONTHLY;BYDAY=1MO",
            "每月最后一天": "FREQ=MONTHLY;BYMONTHDAY=-1",
            "每2周的周三和周五": "FREQ=WEEKLY;INTERVAL=2;BYDAY=WE,FR",
            "每年生日提醒": "FREQ=YEARLY;BYMONTH=1;BYMONTHDAY=1",
            "每季度第一天": "FREQ=MONTHLY;INTERVAL=3;BYMONTHDAY=1",
            "每年春分": "FREQ=YEARLY;BYMONTH=3;BYMONTHDAY=20"
        }

    def explain_rrule(self, rrule_str: str) -> str:
        """解释RRULE字符串的含义"""
        try:
            rule_dict = self._parse_rrule_components(rrule_str)

            explanation_parts = []

            # 频率
            freq = rule_dict.get('FREQ', '')
            if freq == 'DAILY':
                explanation_parts.append('每日')
            elif freq == 'WEEKLY':
                explanation_parts.append('每周')
            elif freq == 'MONTHLY':
                explanation_parts.append('每月')
            elif freq == 'YEARLY':
                explanation_parts.append('每年')

            # 间隔
            interval = rule_dict.get('INTERVAL')
            if interval and int(interval) > 1:
                explanation_parts.append(f'间隔{interval}')

            # 星期
            byday = rule_dict.get('BYDAY')
            if byday:
                weekday_names = {
                    'MO': '周一', 'TU': '周二', 'WE': '周三', 'TH': '周四',
                    'FR': '周五', 'SA': '周六', 'SU': '周日'
                }
                days = [weekday_names.get(day, day) for day in byday.split(',')]
                explanation_parts.append('在' + '、'.join(days))

            # 月日
            bymonthday = rule_dict.get('BYMONTHDAY')
            if bymonthday:
                if bymonthday == '-1':
                    explanation_parts.append('月末最后一天')
                else:
                    explanation_parts.append(f'{bymonthday}日')

            # 次数限制
            count = rule_dict.get('COUNT')
            if count:
                explanation_parts.append(f'共{count}次')

            # 截止时间
            until = rule_dict.get('UNTIL')
            if until:
                explanation_parts.append(f'直到{until}')

            return '、'.join(explanation_parts) if explanation_parts else '无效规则'

        except Exception as e:
            logger.error(f"解释RRULE失败: {rrule_str} - {e}")
            return '规则解释失败'

    def optimize_reminder_schedule(self, reminders: List[Reminder]) -> Dict[str, Any]:
        """优化提醒调度性能"""
        optimization_info = {
            'total_reminders': len(reminders),
            'recurring_reminders': 0,
            'next_calculations_needed': 0,
            'performance_warnings': []
        }

        try:
            for reminder in reminders:
                if reminder.is_recurring():
                    optimization_info['recurring_reminders'] += 1

                    # 检查是否需要重新计算下次触发时间
                    if not reminder.next_trigger:
                        optimization_info['next_calculations_needed'] += 1

                    # 性能警告
                    if reminder.rrule:
                        rule_dict = self._parse_rrule_components(reminder.rrule)

                        # 检查高频重复
                        if rule_dict.get('FREQ') == 'DAILY' and not rule_dict.get('INTERVAL'):
                            optimization_info['performance_warnings'].append(
                                f"提醒 {reminder.id} 使用每日重复，可能影响性能"
                            )

                        # 检查无限重复
                        if 'COUNT' not in rule_dict and 'UNTIL' not in rule_dict:
                            optimization_info['performance_warnings'].append(
                                f"提醒 {reminder.id} 使用无限重复规则"
                            )

            logger.info(f"调度优化分析完成: {optimization_info}")
            return optimization_info

        except Exception as e:
            logger.error(f"调度优化分析失败: {e}")
            return optimization_info
