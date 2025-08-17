"""
iCal RRULE 解析和处理模块
支持RFC 5545标准的重复规则
"""

import re
from datetime import datetime, timedelta, time as datetime_time, UTC
from typing import List, Optional, Dict, Any, Iterator, Tuple
from dateutil import rrule, tz
from dateutil.parser import parse as dateutil_parse

from .models import RRuleInfo, RRuleComplexity, TimeZoneHandling

from logger import logger


class RRuleParser:
    """RRULE 解析器"""

    # 支持的频率类型
    SUPPORTED_FREQUENCIES = {
        'DAILY': rrule.DAILY,
        'WEEKLY': rrule.WEEKLY, 
        'MONTHLY': rrule.MONTHLY,
        'YEARLY': rrule.YEARLY
    }

    # 复杂度评估权重
    COMPLEXITY_WEIGHTS = {
        'INTERVAL': 1,
        'COUNT': 1,
        'UNTIL': 1,
        'BYMONTH': 2,
        'BYWEEKNO': 3,
        'BYYEARDAY': 3,
        'BYMONTHDAY': 2,
        'BYDAY': 2,
        'BYHOUR': 1,
        'BYMINUTE': 1,
        'BYSECOND': 1,
        'BYSETPOS': 4,
        'WKST': 1
    }

    def __init__(self, max_occurrences: int = 1000, lookahead_days: int = 365):
        self.max_occurrences = max_occurrences
        self.lookahead_days = lookahead_days

    def parse_rrule(self, rrule_string: str, dtstart: datetime, 
                   timezone_handling: TimeZoneHandling = TimeZoneHandling.LOCAL) -> RRuleInfo:
        """
        解析RRULE字符串

        Args:
            rrule_string: RRULE字符串，如 "FREQ=DAILY;INTERVAL=2"
            dtstart: 开始时间
            timezone_handling: 时区处理方式

        Returns:
            RRuleInfo: 解析结果和元数据
        """
        try:
            logger.debug(f"解析RRULE: {rrule_string}")

            # 解析RRULE字符串
            rule_dict = self._parse_rrule_string(rrule_string)

            # 验证规则
            validation_errors = self._validate_rule(rule_dict)

            # 评估复杂度
            complexity = self._assess_complexity(rule_dict)

            # 创建dateutil.rrule对象
            rrule_obj = self._create_rrule_object(rule_dict, dtstart, timezone_handling)

            # 预计算未来的触发时间
            next_occurrences = self._calculate_next_occurrences(rrule_obj, dtstart)

            # 估算总重复次数
            estimated_count = self._estimate_total_occurrences(rule_dict, rrule_obj)

            # 设置缓存过期时间
            cache_expires = datetime.now(UTC) + timedelta(hours=1)

            rrule_info = RRuleInfo(
                rule_string=rrule_string,
                complexity=complexity,
                estimated_occurrences=estimated_count,
                next_occurrences_cache=next_occurrences,
                cache_expires_at=cache_expires,
                parse_errors=validation_errors
            )

            logger.info(f"RRULE解析成功: 复杂度={complexity.name}, 预估次数={estimated_count}")
            return rrule_info

        except Exception as e:
            logger.error(f"RRULE解析失败: {e}")
            return RRuleInfo(
                rule_string=rrule_string,
                complexity=RRuleComplexity.SIMPLE,
                parse_errors=[str(e)]
            )

    def _parse_rrule_string(self, rrule_string: str) -> Dict[str, Any]:
        """解析RRULE字符串为字典"""
        # 移除RRULE:前缀（如果存在）
        if rrule_string.startswith('RRULE:'):
            rrule_string = rrule_string[6:]

        rule_dict = {}

        # 分割各个参数
        for part in rrule_string.split(';'):
            if '=' in part:
                key, value = part.split('=', 1)
                key = key.upper()

                # 处理不同类型的值
                if key == 'FREQ':
                    rule_dict[key] = value.upper()
                elif key in ['INTERVAL', 'COUNT']:
                    rule_dict[key] = int(value)
                elif key == 'UNTIL':
                    rule_dict[key] = dateutil_parse(value)
                elif key in ['BYMONTH', 'BYWEEKNO', 'BYYEARDAY', 'BYMONTHDAY', 
                           'BYHOUR', 'BYMINUTE', 'BYSECOND']:
                    rule_dict[key] = [int(x) for x in value.split(',')]
                elif key == 'BYDAY':
                    rule_dict[key] = self._parse_byday(value)
                elif key == 'BYSETPOS':
                    rule_dict[key] = [int(x) for x in value.split(',')]
                elif key == 'WKST':
                    rule_dict[key] = value.upper()
                else:
                    rule_dict[key] = value

        return rule_dict

    def _parse_byday(self, byday_value: str) -> List[Any]:
        """解析BYDAY参数"""
        byday_list = []

        # 星期几的映射
        weekday_map = {
            'MO': rrule.MO, 'TU': rrule.TU, 'WE': rrule.WE, 'TH': rrule.TH,
            'FR': rrule.FR, 'SA': rrule.SA, 'SU': rrule.SU
        }

        for item in byday_value.split(','):
            # 匹配数字+星期 格式，如 "1MO", "-1FR"
            match = re.match(r'^([+-]?\d+)([A-Z]{2})$', item)
            if match:
                num, day = match.groups()
                if day in weekday_map:
                    byday_list.append(weekday_map[day](int(num)))
            else:
                # 只是星期几，如 "MO", "FR"
                if item in weekday_map:
                    byday_list.append(weekday_map[item])

        return byday_list

    def _validate_rule(self, rule_dict: Dict[str, Any]) -> List[str]:
        """验证RRULE规则"""
        errors = []

        # 检查必需的FREQ参数
        if 'FREQ' not in rule_dict:
            errors.append("缺少必需的FREQ参数")
            return errors

        # 检查FREQ是否支持
        freq = rule_dict['FREQ']
        if freq not in self.SUPPORTED_FREQUENCIES:
            errors.append(f"不支持的频率类型: {freq}")

        # 检查INTERVAL范围
        if 'INTERVAL' in rule_dict:
            interval = rule_dict['INTERVAL']
            if interval < 1 or interval > 999:
                errors.append(f"INTERVAL值超出范围 (1-999): {interval}")

        # 检查COUNT范围
        if 'COUNT' in rule_dict:
            count = rule_dict['COUNT']
            if count < 1:
                errors.append(f"COUNT必须大于0: {count}")
            elif count > self.max_occurrences:
                errors.append(f"COUNT超过最大限制 ({self.max_occurrences}): {count}")

        # 检查UNTIL和COUNT冲突
        if 'COUNT' in rule_dict and 'UNTIL' in rule_dict:
            errors.append("COUNT和UNTIL不能同时使用")

        return errors

    def _assess_complexity(self, rule_dict: Dict[str, Any]) -> RRuleComplexity:
        """评估RRULE复杂度"""
        complexity_score = 0

        for key, value in rule_dict.items():
            if key in self.COMPLEXITY_WEIGHTS:
                weight = self.COMPLEXITY_WEIGHTS[key]

                if isinstance(value, list):
                    # 列表类型的参数，复杂度与长度成正比
                    complexity_score += weight * len(value)
                else:
                    complexity_score += weight

        # 特殊情况检查
        if 'BYSETPOS' in rule_dict:
            complexity_score += 3  # BYSETPOS增加额外复杂度

        # 根据分数确定复杂度等级
        if complexity_score <= 2:
            return RRuleComplexity.SIMPLE
        elif complexity_score <= 5:
            return RRuleComplexity.MODERATE
        elif complexity_score <= 8:
            return RRuleComplexity.COMPLEX
        elif complexity_score <= 12:
            return RRuleComplexity.VERY_COMPLEX
        else:
            return RRuleComplexity.EXTREME

    def _create_rrule_object(self, rule_dict: Dict[str, Any], dtstart: datetime,
                           timezone_handling: TimeZoneHandling) -> rrule.rrule:
        """创建dateutil.rrule对象"""
        # 处理时区 - 确保dtstart有正确的时区信息
        if timezone_handling == TimeZoneHandling.LOCAL:
            if dtstart.tzinfo is None:
                dtstart = dtstart.replace(tzinfo=tz.tzlocal())
        elif timezone_handling == TimeZoneHandling.UTC:
            if dtstart.tzinfo is None:
                dtstart = dtstart.replace(tzinfo=UTC)
            else:
                # 转换到UTC
                dtstart = dtstart.astimezone(UTC)
        elif timezone_handling == TimeZoneHandling.FLOATING:
            # 移除时区信息
            dtstart = dtstart.replace(tzinfo=None)
        # 对于SPECIFIC情况，假设dtstart已经有正确的时区

        # 构建rrule参数
        rrule_kwargs: Dict[str, Any] = {'dtstart': dtstart}

        # 频率
        freq = rule_dict.get('FREQ')
        if freq in self.SUPPORTED_FREQUENCIES:
            rrule_kwargs['freq'] = self.SUPPORTED_FREQUENCIES[freq]

        # 其他参数
        for key, value in rule_dict.items():
            if key == 'FREQ':
                continue
            elif key == 'INTERVAL':
                rrule_kwargs['interval'] = value
            elif key == 'COUNT':
                rrule_kwargs['count'] = min(value, self.max_occurrences)
            elif key == 'UNTIL':
                rrule_kwargs['until'] = value
            elif key == 'BYDAY':
                rrule_kwargs['byweekday'] = value
            elif key == 'BYMONTH':
                rrule_kwargs['bymonth'] = value
            elif key == 'BYMONTHDAY':
                rrule_kwargs['bymonthday'] = value
            elif key == 'BYHOUR':
                rrule_kwargs['byhour'] = value
            elif key == 'BYMINUTE':
                rrule_kwargs['byminute'] = value
            elif key == 'BYSECOND':
                rrule_kwargs['bysecond'] = value
            elif key == 'BYSETPOS':
                rrule_kwargs['bysetpos'] = value
            elif key == 'WKST':
                weekday_map = {
                    'MO': 0, 'TU': 1, 'WE': 2, 'TH': 3, 'FR': 4, 'SA': 5, 'SU': 6
                }
                if value in weekday_map:
                    rrule_kwargs['wkst'] = weekday_map[value]

        return rrule.rrule(**rrule_kwargs)

    def _calculate_next_occurrences(self, rrule_obj: rrule.rrule, 
                                  dtstart: datetime, count: int = 100) -> List[datetime]:
        """计算未来的触发时间"""
        try:
            # 获取未来的重复时间
            occurrences = []
            current_time = datetime.now(UTC)
            end_time = current_time + timedelta(days=self.lookahead_days)

            # 从rrule对象获取第一个occurrence来确定时区处理方式
            first_occurrence = None
            try:
                first_occurrence = next(iter(rrule_obj))
            except StopIteration:
                return []

            # 确保current_time的时区与rrule生成的时间一致
            if first_occurrence.tzinfo is not None:
                # rrule生成带时区的时间，current_time也需要时区
                if current_time.tzinfo is None:
                    current_time = current_time.replace(tzinfo=UTC)
                end_time = current_time + timedelta(days=self.lookahead_days)
            else:
                # rrule生成无时区的时间，current_time也要去掉时区
                if current_time.tzinfo is not None:
                    current_time = current_time.replace(tzinfo=None)
                end_time = current_time + timedelta(days=self.lookahead_days)

            # 重新创建rrule迭代器，因为上面已经消耗了一个
            for occurrence in rrule_obj:
                if occurrence > current_time:
                    if occurrence > end_time:
                        break
                    # 确保返回的时间都转换为UTC
                    if occurrence.tzinfo is not None:
                        occurrences.append(occurrence.astimezone(UTC))
                    else:
                        occurrences.append(occurrence.replace(tzinfo=UTC))
                    if len(occurrences) >= count:
                        break

            return occurrences

        except Exception as e:
            logger.error(f"计算重复时间失败: {e}")
            return []

    def _estimate_total_occurrences(self, rule_dict: Dict[str, Any], 
                                  rrule_obj: rrule.rrule) -> Optional[int]:
        """估算总重复次数"""
        # 如果有COUNT参数，直接使用
        if 'COUNT' in rule_dict:
            return min(rule_dict['COUNT'], self.max_occurrences)

        # 如果有UNTIL参数，尝试估算
        if 'UNTIL' in rule_dict:
            try:
                until_date = rule_dict['UNTIL']
                # 使用传入的dtstart参数而不是访问私有属性
                # 从rrule_kwargs中获取dtstart会更安全，但这里我们无法直接访问
                # 暂时跳过这个估算，返回None表示无限重复
                pass

            except Exception:
                pass

        # 无限重复的情况
        return None

    def get_next_occurrence(self, rrule_string: str, dtstart: datetime, 
                          after: Optional[datetime] = None) -> Optional[datetime]:
        """获取下一次重复时间"""
        try:
            if after is None:
                after = datetime.now(UTC)

            rule_dict = self._parse_rrule_string(rrule_string)
            rrule_obj = self._create_rrule_object(rule_dict, dtstart, TimeZoneHandling.LOCAL)

            # 获取指定时间之后的第一个重复时间
            for occurrence in rrule_obj:
                if occurrence > after:
                    return occurrence

            return None

        except Exception as e:
            logger.error(f"获取下次重复时间失败: {e}")
            return None

    def validate_rrule_string(self, rrule_string: str) -> Tuple[bool, List[str]]:
        """验证RRULE字符串是否有效"""
        try:
            rule_dict = self._parse_rrule_string(rrule_string)
            errors = self._validate_rule(rule_dict)

            if not errors:
                # 尝试创建rrule对象进行进一步验证
                test_start = datetime(2024, 1, 1, 9, 0, 0)
                self._create_rrule_object(rule_dict, test_start, TimeZoneHandling.LOCAL)

            return len(errors) == 0, errors

        except Exception as e:
            return False, [f"RRULE解析错误: {str(e)}"]


class RRuleBuilder:
    """RRULE 构建器，提供友好的API来构建RRULE字符串"""

    def __init__(self):
        self.parts = {}

    def daily(self, interval: int = 1):
        """每日重复"""
        self.parts['FREQ'] = 'DAILY'
        if interval > 1:
            self.parts['INTERVAL'] = str(interval)
        return self

    def weekly(self, interval: int = 1, weekdays: Optional[List[str]] = None):
        """每周重复"""
        self.parts['FREQ'] = 'WEEKLY'
        if interval > 1:
            self.parts['INTERVAL'] = str(interval)
        if weekdays:
            self.parts['BYDAY'] = ','.join(weekdays)
        return self

    def monthly(self, interval: int = 1):
        """每月重复"""
        self.parts['FREQ'] = 'MONTHLY'
        if interval > 1:
            self.parts['INTERVAL'] = str(interval)
        return self

    def yearly(self, interval: int = 1):
        """每年重复"""
        self.parts['FREQ'] = 'YEARLY'
        if interval > 1:
            self.parts['INTERVAL'] = str(interval)
        return self

    def on_weekdays(self, weekdays: List[str]):
        """指定星期几"""
        self.parts['BYDAY'] = ','.join(weekdays)
        return self

    def on_month_day(self, days: List[int]):
        """指定每月的日期"""
        self.parts['BYMONTHDAY'] = ','.join(str(d) for d in days)
        return self

    def count(self, count: int):
        """限制重复次数"""
        self.parts['COUNT'] = str(count)
        return self

    def until(self, until_date: datetime):
        """设置截止时间"""
        self.parts['UNTIL'] = until_date.strftime('%Y%m%dT%H%M%S')
        return self

    def build(self) -> str:
        """构建RRULE字符串"""
        if 'FREQ' not in self.parts:
            raise ValueError("必须指定频率 (daily/weekly/monthly/yearly)")

        return ';'.join(f"{k}={v}" for k, v in self.parts.items())


# 便捷的构建函数
def daily(interval: int = 1) -> RRuleBuilder:
    """创建每日重复的构建器"""
    return RRuleBuilder().daily(interval)

def weekly(interval: int = 1, weekdays: Optional[List[str]] = None) -> RRuleBuilder:
    """创建每周重复的构建器"""
    return RRuleBuilder().weekly(interval, weekdays)

def monthly(interval: int = 1) -> RRuleBuilder:
    """创建每月重复的构建器"""
    return RRuleBuilder().monthly(interval)

def yearly(interval: int = 1) -> RRuleBuilder:
    """创建每年重复的构建器"""
    return RRuleBuilder().yearly(interval)

# 常用RRULE模板
COMMON_RRULES = {
    'workdays': 'FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR',
    'weekends': 'FREQ=WEEKLY;BYDAY=SA,SU',
    'first_monday': 'FREQ=MONTHLY;BYDAY=1MO',
    'last_friday': 'FREQ=MONTHLY;BYDAY=-1FR',
    'every_other_week': 'FREQ=WEEKLY;INTERVAL=2',
    'quarterly': 'FREQ=MONTHLY;INTERVAL=3',
    'twice_daily': 'FREQ=DAILY;INTERVAL=1',  # 需要配合多个时间点
}
