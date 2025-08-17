# RRule通知标题时间显示修复

## 🐛 问题描述

在RRule重复提醒的通知弹窗中，标题后面的括号内时间显示问题：

### 问题现象
- **预期**: 括号内显示**本次应该触发的时间**
- **实际**: 括号内显示**固定的起始时间**
- **影响**: 用户无法通过时间差异判断是否为延迟提醒

### 具体例子
```bash
# 创建RRule提醒
main.py rrule create "测试" "FREQ=DAILY;BYMINUTE=24,25,26" --time "2025-08-18 00:24:00"

# 问题：所有触发都显示 (00:24)
# 00:24 触发 → "🔔 测试 (00:24)" ✅ 正确
# 00:25 触发 → "🔔 测试 (00:24)" ❌ 应该是 (00:25)  
# 00:26 触发 → "🔔 测试 (00:24)" ❌ 应该是 (00:26)
```

## 🔍 问题根因

### 代码路径
1. **调度器触发**: `scheduler.py` → `_process_single_reminder`
2. **通知生成**: `improved_notifier.py` → `_get_display_time` 
3. **时间获取**: `models.py` → `get_display_trigger_time`

### 问题链条
```python
# models.py - 错误的时间获取逻辑
def get_display_trigger_time(self) -> Optional[datetime]:
    """获取用于显示的触发时间（优先使用原始时间）"""
    return self.original_trigger_time or self.next_trigger
    #      ↑ 对RRule总是返回起始时间(00:24)，而不是本次触发时间
```

**核心问题**: `original_trigger_time`对于重复提醒是**起始时间**，不是**本次触发时间**。

## 🔧 修复方案

### 1. 调度器设置预期触发时间 ✅

在`scheduler.py`中，触发前保存本次预期触发时间：

```python
def _process_single_reminder(self, reminder: Reminder):
    """处理单个提醒"""
    try:
        # 🆕 在执行前保存本次预期触发时间（用于显示）
        if reminder.rrule and reminder.next_trigger:
            reminder.set_notification_context('expected_trigger_time', reminder.next_trigger.isoformat())
        
        # 执行通知
        result = self._execute_reminder(reminder)
```

### 2. 通知器优先使用预期时间 ✅

在`improved_notifier.py`中修改时间显示逻辑：

```python
def _get_display_time(self, reminder: Reminder, format_config: dict) -> str:
    """获取显示时间"""
    # 🆕 对于重复提醒，优先使用本次预期触发时间
    if reminder.rrule:
        expected_time_str = reminder.get_notification_context('expected_trigger_time')
        if expected_time_str:
            try:
                from dateutil import parser as date_parser
                expected_time = date_parser.parse(expected_time_str)
                # 转换为本地时间显示
                from .timezone_utils import TimeZoneUtils
                local_time = TimeZoneUtils.to_local(expected_time)
                return local_time.strftime(format_config.get('time_format', '%H:%M'))
            except:
                pass  # 解析失败则继续使用下面的逻辑
    
    # 普通提醒仍使用原始逻辑
    display_time = reminder.get_display_trigger_time()
    # ...
```

## 🧪 测试验证

### 测试用例
```bash
# 创建测试提醒
main.py rrule create "时间显示测试" "FREQ=DAILY;BYMINUTE=38,39" --time "2025-08-18 00:37:00"

# 预期结果：
# 00:38 触发 → "🔔 时间显示测试 (00:38)" ✅
# 00:39 触发 → "🔔 时间显示测试 (00:39)" ✅ 
```

### 修复前后对比

| 触发时间 | 修复前显示 | 修复后显示 | 状态 |
|----------|-----------|-----------|------|
| 00:38:00 | (00:37) ❌ | (00:38) ✅ | 正确 |
| 00:39:00 | (00:37) ❌ | (00:39) ✅ | 正确 |
| 明天00:38 | (00:37) ❌ | (00:38) ✅ | 正确 |

## 📊 影响评估

### 正面影响
- ✅ **延迟检测准确**: 用户可通过时间差异准确判断延迟提醒
- ✅ **用户体验提升**: 时间显示更直观、更符合预期
- ✅ **普通提醒不影响**: 修改只影响RRule提醒

### 兼容性
- ✅ **向后兼容**: 不影响现有功能
- ✅ **配置兼容**: 保留原有的时间格式配置
- ✅ **错误处理**: 解析失败时回退到原有逻辑

## 💡 设计原理

### 时间上下文机制
```python
# 触发前设置预期时间
reminder.set_notification_context('expected_trigger_time', next_trigger_time)

# 通知时获取预期时间  
expected_time = reminder.get_notification_context('expected_trigger_time')
```

### 优先级策略
1. **RRule提醒**: `expected_trigger_time` > `original_trigger_time` > `current_time`
2. **普通提醒**: `original_trigger_time` > `current_time`

### 延迟提醒逻辑
- **正常触发**: 括号时间 = 当前时间 → 无延迟感知
- **延迟触发**: 括号时间 ≠ 当前时间 → 用户察觉延迟

## 🎯 预期效果

修复后，用户在收到RRule重复提醒时：
1. **括号内时间准确** → 显示本次应该触发的时间
2. **延迟识别容易** → 通过时间差异快速判断延迟
3. **使用体验提升** → 时间信息更可靠、更直观

**状态**: 🔄 待验证 (00:38测试)
**预期**: ✅ 括号内显示00:38而不是00:37
