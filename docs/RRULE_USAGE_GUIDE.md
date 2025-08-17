# RRule (重复规则) 完整使用指南

## 📋 概述

RRule (Recurrence Rule) 是基于 RFC 5545 标准的重复规则格式，用于定义提醒的重复模式。本系统完全支持iCal RRULE标准，让您可以创建复杂的重复提醒。

## 📅 时间概念说明

### ⚠️ 重要：起始时间 vs 触发时间

**RRule的时间参数与普通提醒不同：**

#### 普通提醒
```bash
# --time 指定确切的触发时间
main.py create "会议提醒" --time "2025-08-18 14:30:00"
# ↑ 将在 14:30:00 精确触发
```

#### RRule重复提醒  
```bash
# --time 指定RRule计算的起始时间(dtstart)
main.py rrule create "每日晨会" "FREQ=DAILY;BYHOUR=9;BYMINUTE=30" --time "2025-08-18 08:00:00"
# ↑ 从 08:00:00 开始计算，实际触发时间为 09:30:00
```

**核心区别：**
- **普通提醒**: `--time` = 触发时间
- **RRule提醒**: `--time` = 计算起点，实际触发时间由RRule规则决定

### 实际例子

```bash
# 起始时间是 08:00，但实际每天 09:30 触发
main.py rrule create "晨会" "FREQ=DAILY;BYHOUR=9;BYMINUTE=30" --time "2025-08-18 08:00:00"

# 起始时间是 00:00，但实际在 00:05、00:10、00:15 触发  
main.py rrule create "测试" "FREQ=DAILY;BYMINUTE=5,10,15" --time "2025-08-18 00:00:00"
```

RRule的基本格式为：`FREQ=频率;参数1=值1;参数2=值2`

**示例**：
```
FREQ=DAILY                           # 每天重复
FREQ=WEEKLY;BYDAY=MO,WE,FR          # 每周一、三、五重复
FREQ=MONTHLY;BYMONTHDAY=15           # 每月15日重复
```

## 📊 支持的频率类型 (FREQ)

| 频率 | 说明 | 示例 |
|------|------|------|
| `DAILY` | 每日重复 | `FREQ=DAILY` |
| `WEEKLY` | 每周重复 | `FREQ=WEEKLY` |
| `MONTHLY` | 每月重复 | `FREQ=MONTHLY` |
| `YEARLY` | 每年重复 | `FREQ=YEARLY` |

## ⚙️ 主要参数详解

### 1. INTERVAL - 间隔

指定重复的间隔。

**语法**：`INTERVAL=数字`
**默认值**：1

```
FREQ=DAILY;INTERVAL=2                # 每隔一天（每两天一次）
FREQ=WEEKLY;INTERVAL=3               # 每隔两周（每三周一次）
FREQ=MONTHLY;INTERVAL=6              # 每隔五个月（每六个月一次）
```

### 2. COUNT - 重复次数

限制总的重复次数。

**语法**：`COUNT=数字`

```
FREQ=DAILY;COUNT=10                  # 每天重复，总共10次
FREQ=WEEKLY;BYDAY=MO;COUNT=4         # 每周一重复，总共4次
```

### 3. UNTIL - 截止时间

指定重复的结束时间。

**语法**：`UNTIL=YYYYMMDDTHHMMSS`

```
FREQ=DAILY;UNTIL=20251231T235959     # 每天重复到2025年12月31日23:59:59
FREQ=WEEKLY;UNTIL=20250601T000000    # 每周重复到2025年6月1日
```

⚠️ **注意**：COUNT和UNTIL不能同时使用

### 4. BYDAY - 指定星期几

**语法**：`BYDAY=星期代码[,星期代码...]`

**星期代码**：
- `MO` = 周一
- `TU` = 周二  
- `WE` = 周三
- `TH` = 周四
- `FR` = 周五
- `SA` = 周六
- `SU` = 周日

```
FREQ=WEEKLY;BYDAY=MO,WE,FR           # 每周一、三、五
FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR      # 工作日每天
FREQ=WEEKLY;BYDAY=SA,SU              # 每个周末
```

**高级用法**：使用数字前缀指定第几个

```
FREQ=MONTHLY;BYDAY=1MO               # 每月第一个周一
FREQ=MONTHLY;BYDAY=-1FR              # 每月最后一个周五
FREQ=YEARLY;BYDAY=2TU;BYMONTH=11     # 每年11月第二个周二
```

### 5. BYMONTHDAY - 指定月中的日期

**语法**：`BYMONTHDAY=日期[,日期...]`

```
FREQ=MONTHLY;BYMONTHDAY=1            # 每月1日
FREQ=MONTHLY;BYMONTHDAY=15,30        # 每月15日和30日
FREQ=MONTHLY;BYMONTHDAY=-1           # 每月最后一天
FREQ=YEARLY;BYMONTHDAY=25;BYMONTH=12 # 每年12月25日（圣诞节）
```

### 6. BYMONTH - 指定月份

**语法**：`BYMONTH=月份[,月份...]`

```
FREQ=YEARLY;BYMONTH=1,7              # 每年1月和7月
FREQ=MONTHLY;BYMONTH=3,6,9,12        # 每个季度末月
FREQ=YEARLY;BYMONTH=12;BYMONTHDAY=25 # 每年圣诞节
```

### 7. BYHOUR/BYMINUTE/BYSECOND - 指定时间

**语法**：
- `BYHOUR=小时[,小时...]` (0-23)
- `BYMINUTE=分钟[,分钟...]` (0-59)  
- `BYSECOND=秒[,秒...]` (0-59)

```
FREQ=DAILY;BYHOUR=9                  # 每天上午9点
FREQ=DAILY;BYHOUR=9,14,18            # 每天9点、14点、18点
FREQ=DAILY;BYHOUR=9;BYMINUTE=30      # 每天上午9:30
FREQ=WEEKLY;BYDAY=MO;BYHOUR=9;BYMINUTE=0  # 每周一上午9:00
```

### 8. BYSETPOS - 位置过滤

选择符合其他条件的第几个结果。

**语法**：`BYSETPOS=位置[,位置...]`

```
# 每月第三个工作日
FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=3

# 每年最后一个工作日
FREQ=YEARLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1
```

### 9. WKST - 一周开始日

指定一周从星期几开始计算。

**语法**：`WKST=星期代码`
**默认值**：MO (周一)

```
FREQ=WEEKLY;BYDAY=SU;WKST=SU         # 以周日为一周开始的每周日
```

## 🎨 常用模板和示例

### 日常使用模板

```bash
# 基础重复
FREQ=DAILY                           # 每天
FREQ=WEEKLY                          # 每周（相同星期几）
FREQ=MONTHLY                         # 每月（相同日期）
FREQ=YEARLY                          # 每年（相同月日）

# 工作时间
FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR      # 工作日每天
FREQ=WEEKLY;BYDAY=MO;BYHOUR=9        # 每周一上午9点
FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=9,14  # 工作日上午9点和下午2点

# 会议和约会
FREQ=WEEKLY;BYDAY=TU;BYHOUR=14;BYMINUTE=30   # 每周二下午2:30
FREQ=MONTHLY;BYDAY=1FR;BYHOUR=15             # 每月第一个周五下午3点

# 提醒和检查
FREQ=MONTHLY;BYMONTHDAY=1                    # 每月1号
FREQ=MONTHLY;BYMONTHDAY=-1                   # 每月最后一天
FREQ=YEARLY;BYMONTH=1,4,7,10;BYMONTHDAY=1    # 每季度第一天

# 特殊节日
FREQ=YEARLY;BYMONTH=12;BYMONTHDAY=25         # 每年圣诞节
FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=14          # 每年情人节
FREQ=MONTHLY;BYDAY=2SU;BYMONTH=5             # 每年5月第二个周日（母亲节）
```

### 复杂场景示例

```bash
# 双周工作模式
FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,TU,WE,TH,FR

# 季度会议
FREQ=MONTHLY;INTERVAL=3;BYMONTHDAY=1;BYHOUR=10

# 半年度体检
FREQ=MONTHLY;INTERVAL=6;BYMONTHDAY=15

# 工作日早会（排除节假日需要额外处理）
FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=9;BYMINUTE=30

# 每月第二和第四个周三
FREQ=MONTHLY;BYDAY=2WE,4WE

# 每年春分前后（3月20日左右）
FREQ=YEARLY;BYMONTH=3;BYMONTHDAY=20
```

## 🔧 系统集成的构建器API

我们的系统提供了友好的构建器API，无需手写复杂的RRULE字符串：

### Python构建器示例

```python
from reminder.rrule_parser import RRuleBuilder, daily, weekly, monthly

# 使用构建器
builder = RRuleBuilder()
rrule = builder.daily(2).count(10).build()  # 每隔一天，共10次

# 使用便捷函数
rrule = daily().build()                      # 每天
rrule = weekly(weekdays=['MO', 'WE', 'FR']).count(12).build()  # 工作日部分
rrule = monthly().on_month_day([1, 15]).build()              # 每月1日和15日
```

### 常用预设模板

```python
from reminder.rrule_parser import COMMON_RRULES

# 使用预设模板
workdays = COMMON_RRULES['workdays']        # 工作日
weekends = COMMON_RRULES['weekends']        # 周末
first_monday = COMMON_RRULES['first_monday'] # 每月第一个周一
```

## ⚠️ 使用注意事项

### 复杂度管理
- **简单** (1-2分): `FREQ=DAILY`, `FREQ=WEEKLY;BYDAY=MO`
- **中等** (3-5分): `FREQ=MONTHLY;BYMONTHDAY=15`
- **复杂** (6-8分): `FREQ=WEEKLY;BYDAY=MO,WE,FR;BYHOUR=9`
- **极复杂** (9+分): 多个BY规则组合

### 性能考虑
- 避免创建过于复杂的规则
- 使用COUNT限制重复次数
- 大量BY条件会影响计算性能

### 时区处理
- 系统自动处理时区转换
- 所有时间最终存储为UTC
- 显示时转换为本地时区

### 边界情况
- 2月29日：闰年处理
- 月末日期：智能调整
- 夏令时：自动转换

## 🛠️ 验证和调试

### 验证RRule
```python
from reminder.rrule_parser import RRuleParser

parser = RRuleParser()
is_valid, errors = parser.validate_rrule_string("FREQ=DAILY;COUNT=10")
```

### 预览触发时间
```python
rrule_info = parser.parse_rrule("FREQ=WEEKLY;BYDAY=MO", datetime.now())
print(rrule_info.next_occurrences_cache[:5])  # 查看前5次触发时间
```

## 📚 更多资源

- [RFC 5545 - iCal规范](https://tools.ietf.org/html/rfc5545)
- [dateutil.rrule文档](https://dateutil.readthedocs.io/en/stable/rrule.html)
- 系统内置的测试用例：`test_rrule_functionality.py`

---

💡 **提示**：从简单的规则开始，逐步增加复杂性。大多数日常需求可以用简单的规则满足。
