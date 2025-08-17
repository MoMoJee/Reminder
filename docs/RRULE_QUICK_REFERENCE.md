# RRule 快速参考卡

## 🚀 常用格式速查

### 基础频率
```bash
FREQ=DAILY                    # 每天
FREQ=WEEKLY                   # 每周
FREQ=MONTHLY                  # 每月  
FREQ=YEARLY                   # 每年
```

### 带间隔
```bash
FREQ=DAILY;INTERVAL=2         # 每隔一天
FREQ=WEEKLY;INTERVAL=2        # 每隔一周
FREQ=MONTHLY;INTERVAL=3       # 每季度
```

### 工作日模式
```bash
FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR           # 工作日每天
FREQ=WEEKLY;BYDAY=MO,WE,FR                # 每周一三五
FREQ=WEEKLY;BYDAY=SA,SU                   # 每个周末
```

### 特定日期
```bash
FREQ=MONTHLY;BYMONTHDAY=1                 # 每月1号
FREQ=MONTHLY;BYMONTHDAY=15,30             # 每月15号和30号
FREQ=MONTHLY;BYMONTHDAY=-1                # 每月最后一天
```

### 特定时间
```bash
FREQ=DAILY;BYHOUR=9                       # 每天9点
FREQ=DAILY;BYHOUR=9;BYMINUTE=30           # 每天9:30
FREQ=WEEKLY;BYDAY=MO;BYHOUR=14            # 每周一下午2点
```

### 相对日期
```bash
FREQ=MONTHLY;BYDAY=1MO                    # 每月第一个周一
FREQ=MONTHLY;BYDAY=-1FR                   # 每月最后一个周五
FREQ=YEARLY;BYDAY=2SU;BYMONTH=5           # 每年5月第二个周日
```

### 限制次数
```bash
FREQ=DAILY;COUNT=10                       # 每天，共10次
FREQ=WEEKLY;BYDAY=MO;COUNT=4              # 每周一，共4次
```

### 截止时间
```bash
FREQ=DAILY;UNTIL=20251231T235959          # 每天到2025年底
```

## 📋 星期代码
| 代码 | 星期 | 代码 | 星期 |
|------|------|------|------|
| MO   | 周一 | FR   | 周五 |
| TU   | 周二 | SA   | 周六 |
| WE   | 周三 | SU   | 周日 |
| TH   | 周四 |      |      |

## 🎯 实用模板

### 会议提醒
```bash
# 每周例会
FREQ=WEEKLY;BYDAY=MO;BYHOUR=10;BYMINUTE=0

# 双周汇报
FREQ=WEEKLY;INTERVAL=2;BYDAY=FR;BYHOUR=16

# 月度总结
FREQ=MONTHLY;BYMONTHDAY=-1;BYHOUR=17
```

### 生活提醒
```bash
# 每日吃药
FREQ=DAILY;BYHOUR=8,20

# 每周运动
FREQ=WEEKLY;BYDAY=MO,WE,FR;BYHOUR=18

# 月度账单
FREQ=MONTHLY;BYMONTHDAY=1;BYHOUR=9
```

### 节日纪念
```bash
# 生日提醒
FREQ=YEARLY;BYMONTH=3;BYMONTHDAY=15

# 结婚纪念日
FREQ=YEARLY;BYMONTH=6;BYMONTHDAY=20

# 季度检查
FREQ=MONTHLY;INTERVAL=3;BYMONTHDAY=1
```

## ⚡ CLI 使用示例

```bash
# 创建重复提醒（即将支持）
python main.py add-recurring "每日站会" "FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=9"

# 预览重复时间
python main.py preview-rrule "FREQ=WEEKLY;BYDAY=MO,WE,FR" --count 5

# 验证规则
python main.py validate-rrule "FREQ=MONTHLY;BYMONTHDAY=1"
```

## 🔧 调试技巧

1. **从简单开始**：先用 `FREQ=DAILY` 测试
2. **逐步添加条件**：一次添加一个BY参数
3. **使用预览**：查看前几次触发时间
4. **检查复杂度**：避免过于复杂的规则

## ❌ 常见错误

```bash
# ❌ 错误：COUNT和UNTIL同时使用
FREQ=DAILY;COUNT=10;UNTIL=20251231T000000

# ✅ 正确：只用其中一个
FREQ=DAILY;COUNT=10
FREQ=DAILY;UNTIL=20251231T000000

# ❌ 错误：无效的频率
FREQ=HOURLY

# ✅ 正确：使用支持的频率
FREQ=DAILY;BYHOUR=9,13,17
```
