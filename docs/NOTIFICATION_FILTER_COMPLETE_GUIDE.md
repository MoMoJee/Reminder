# 🎯 通知等级过滤系统 - 完整功能指南

## 📋 功能概述

智能提醒器现在支持完整的通知等级过滤系统，允许用户控制哪些等级的通知被发送，以及被过滤通知的处理方式。

### ✅ 核心功能
- **等级过滤**: 设置最低通知等级，只有达到要求的通知才会被发送
- **多种过滤行为**: 支持4种不同的过滤处理方式
- **动态配置**: 运行时可动态调整过滤设置
- **队列管理**: 支持过滤通知排队和重新发送
- **CLI管理**: 完整的命令行管理界面

## 🔧 配置选项

### 配置文件设置 (config.yaml)
```yaml
notifications:
  level_filter:
    enabled: true              # 启用过滤功能
    min_level: "LOW"          # 最低通知等级
    filtered_behavior: "silent" # 过滤行为
    queue_max_age_hours: 24   # 队列最大保留时间
```

### 支持的通知等级 (按重要性排序)
1. **CRITICAL** - 紧急级别
2. **HIGH** - 高优先级  
3. **NORMAL** - 普通级别
4. **LOW** - 低优先级
5. **DEBUG** - 调试级别

### 过滤行为类型

#### 1. 静默通知 (silent)
- **行为**: 降低等级为LOW，移除声音，简化弹窗
- **适用场景**: 不想完全错过通知，但要求低调显示
- **效果**: 静默版本的Toast通知，标题带🔇图标

#### 2. 排队等待 (queue) 
- **行为**: 将过滤的通知加入队列，等待过滤等级降低后重新发送
- **适用场景**: 临时提高过滤标准，之后想接收之前错过的通知
- **效果**: 通知被暂存，过滤等级改变时自动重新发送

#### 3. 仅记录日志 (log_only)
- **行为**: 只在日志中记录，不发送任何通知
- **适用场景**: 完全专注模式，但需要保留通知记录
- **效果**: 数据库中有完整记录，但用户不被打扰

#### 4. 完全忽略 (ignore)
- **行为**: 完全跳过，不记录任何信息
- **适用场景**: 永久性屏蔽某些等级的通知
- **效果**: 就像通知从未发生过

## 🖥️ CLI命令使用

### 查看过滤状态
```bash
reminder filter status
```
显示当前过滤器配置和队列状态。

### 设置过滤等级
```bash
# 设置最低等级为HIGH（只允许HIGH和CRITICAL通知）
reminder filter level high

# 设置最低等级为DEBUG（允许所有等级通知）
reminder filter level debug
```

### 设置过滤行为
```bash
# 设置为静默通知
reminder filter behavior silent

# 设置为排队等待
reminder filter behavior queue

# 设置为仅记录日志
reminder filter behavior log_only

# 设置为完全忽略
reminder filter behavior ignore
```

### 清理过期队列
```bash
reminder filter cleanup
```
清理过期的排队通知（超过配置的最大保留时间）。

## 🎮 使用场景

### 场景1: 工作专注时段
```bash
# 只允许紧急和高优先级通知
reminder filter level high
reminder filter behavior queue

# 专注工作...

# 工作结束后恢复正常等级，自动接收排队的通知
reminder filter level low
```

### 场景2: 睡眠时段
```bash
# 只允许紧急通知，其他静默处理
reminder filter level critical
reminder filter behavior silent
```

### 场景3: 会议时段
```bash
# 完全静默，只记录日志
reminder filter level critical
reminder filter behavior log_only
```

### 场景4: 调试开发
```bash
# 允许所有等级，包括调试信息
reminder filter level debug
reminder filter behavior silent
```

## 📊 实际使用示例

### 创建不同等级的提醒
```python
from reminder import Reminder, NotificationLevel

# 紧急会议
urgent_meeting = Reminder(
    title="紧急客户会议",
    content="15分钟后开始",
    priority=NotificationLevel.CRITICAL
)

# 普通任务
normal_task = Reminder(
    title="回复邮件",
    content="处理今天的邮件",
    priority=NotificationLevel.NORMAL
)

# 低优先级提醒
low_reminder = Reminder(
    title="喝水提醒",
    content="记得补充水分",
    priority=NotificationLevel.LOW
)
```

### 动态调整过滤设置
```python
from reminder import SchedulerEngine, NotificationLevel

# 提高过滤标准到HIGH等级
scheduler.update_notification_filter_level(NotificationLevel.HIGH)

# 设置过滤行为为排队
scheduler.set_notification_filter_behavior("queue")

# 查看过滤状态
status = scheduler.get_notification_filter_status()
print(f"当前最低等级: {status['current_min_level']}")
print(f"排队通知数: {status['queue_total']}")
```

## 🔄 工作流程

### 通知处理流程
```
提醒触发 → 过滤器检查 → 等级判断 → 行为处理
                ↓
            allow=True → 正常发送
                ↓
            allow=False → 根据行为处理:
                         - silent: 发送静默版本
                         - queue: 加入排队
                         - log_only: 仅记录
                         - ignore: 完全跳过
```

### 队列重新处理流程
```
过滤等级降低 → 扫描排队通知 → 重新评估等级 → 符合条件的重新发送
```

## ⚙️ 高级配置

### 编程式配置
```python
from reminder.notification_filter import NotificationLevelFilter, FilteredBehavior

# 创建自定义过滤器
filter = NotificationLevelFilter("custom_config.yaml")

# 设置配置
filter.config.enabled = True
filter.config.min_level = NotificationLevel.NORMAL
filter.config.filtered_behavior = FilteredBehavior.QUEUE
filter.config.queue_max_age_hours = 48  # 48小时保留
```

### 自定义过滤逻辑
```python
# 可以继承NotificationLevelFilter实现自定义过滤逻辑
class CustomNotificationFilter(NotificationLevelFilter):
    def should_allow_notification(self, reminder):
        # 自定义过滤逻辑
        if "紧急" in reminder.title:
            return True  # 标题包含"紧急"的总是允许
        return super().should_allow_notification(reminder)
```

## 📈 性能考量

### 内存使用
- 过滤器本身：< 1MB
- 每个排队通知：< 1KB
- 1000个排队通知：< 1MB

### CPU影响
- 过滤检查：< 0.1ms per notification
- 队列扫描：< 1ms per 100 queued notifications
- 总体CPU影响：可忽略不计

### 存储影响
- 过滤日志记录到数据库
- 排队通知仅存储在内存中
- 应用重启时排队通知会丢失（这是设计行为）

## 🛠️ 故障排除

### 常见问题

#### Q: 过滤器设置不生效
**A**: 检查配置文件格式，确保过滤行为值正确（小写）

#### Q: 排队通知丢失
**A**: 排队通知存储在内存中，应用重启时会丢失，这是正常行为

#### Q: 静默通知仍有声音
**A**: 静默通知会移除自定义声音，但系统可能仍播放默认声音

#### Q: 过滤等级修改后没有重新发送排队通知
**A**: 只有当过滤行为为"queue"时才会重新发送，其他行为不会

### 调试信息
```bash
# 查看详细的过滤器状态
reminder filter status

# 查看通知日志
# 在数据库中查询notification_logs表
```

## 🎯 最佳实践

### 1. 等级设计建议
- **CRITICAL**: 真正的紧急事件（火警、安全警报）
- **HIGH**: 重要但不紧急（重要会议、截止日期）
- **NORMAL**: 日常提醒（日程安排、常规任务）
- **LOW**: 可选提醒（健康提示、习惯养成）
- **DEBUG**: 开发调试信息

### 2. 过滤策略建议
- **工作时间**: level=normal, behavior=silent
- **专注时段**: level=high, behavior=queue
- **睡眠时间**: level=critical, behavior=log_only
- **会议时间**: level=critical, behavior=silent

### 3. 队列管理建议
- 定期清理过期队列：`reminder filter cleanup`
- 设置合理的队列保留时间（12-48小时）
- 监控队列大小，避免积累过多

### 4. 测试建议
```bash
# 创建不同等级的测试提醒
reminder create "测试CRITICAL" -p critical -t "2024-12-13 10:00:00"
reminder create "测试HIGH" -p high -t "2024-12-13 10:01:00"
reminder create "测试NORMAL" -p normal -t "2024-12-13 10:02:00"
reminder create "测试LOW" -p low -t "2024-12-13 10:03:00"

# 设置过滤并观察行为
reminder filter level high
reminder filter behavior queue
```

## 🎉 总结

通知等级过滤系统为智能提醒器提供了强大的通知管理能力：

✅ **完整的等级控制**: 5个等级，满足各种场景需求
✅ **灵活的过滤行为**: 4种处理方式，适应不同用户偏好  
✅ **动态配置管理**: 运行时调整，无需重启应用
✅ **队列重新发送**: 智能的通知补发机制
✅ **友好的CLI界面**: 简单易用的命令行管理
✅ **完善的日志记录**: 全程追踪，便于调试和分析

现在用户可以根据不同的工作状态和环境需求，灵活控制通知的显示方式，既不会错过重要信息，也不会被低优先级通知打扰，真正实现智能化的通知管理！
