# 通知过滤器配置持久化修复报告

## 问题描述

用户通过CLI命令设置通知过滤等级时，虽然命令执行成功并提示设置完成，但配置没有写入到 `config.yaml` 文件中，导致重启应用后设置丢失。

## 问题根本原因

**配置只更新内存，未保存到文件**

在 `NotificationLevelFilter` 类中：

1. `update_filter_level()` 方法只更新了 `self.config.min_level`
2. `set_filtered_behavior()` 方法只更新了 `self.config.filtered_behavior`
3. **两个方法都没有调用保存配置到文件的功能**

这导致：
- ✅ 内存中的配置立即生效（当前会话有效）
- ❌ 配置文件没有更新，重启后丢失
- ❌ CLI命令看起来成功但实际没有持久化

## 修复方案

### 1. 添加配置保存方法

在 `NotificationLevelFilter` 类中添加 `_save_config()` 方法：

```python
def _save_config(self):
    """保存过滤配置到文件"""
    try:
        # 读取现有配置文件
        with open(self.config_path, 'r', encoding='utf-8') as f:
            config_data = yaml.safe_load(f)
        
        # 确保notifications和level_filter部分存在
        if 'notifications' not in config_data:
            config_data['notifications'] = {}
        if 'level_filter' not in config_data['notifications']:
            config_data['notifications']['level_filter'] = {}
        
        # 更新过滤配置
        config_data['notifications']['level_filter'].update({
            'enabled': self.config.enabled,
            'min_level': self.config.min_level.name,
            'filtered_behavior': self.config.filtered_behavior.value,
            'queue_max_age_hours': self.config.queue_max_age_hours
        })
        
        # 写回文件
        with open(self.config_path, 'w', encoding='utf-8') as f:
            yaml.dump(config_data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
        
        logger.info(f"过滤配置已保存到: {self.config_path}")
        
    except Exception as e:
        logger.error(f"保存过滤配置失败: {e}")
```

### 2. 修改配置更新方法

在 `update_filter_level()` 和 `set_filtered_behavior()` 方法中调用 `_save_config()`：

```python
def update_filter_level(self, new_min_level: NotificationLevel) -> int:
    old_level = self.config.min_level
    self.config.min_level = new_min_level
    
    # 🆕 保存配置到文件
    self._save_config()
    
    logger.info(f"更新通知过滤等级: {old_level.name} -> {new_min_level.name}")
    # ...rest of method

def set_filtered_behavior(self, behavior: FilteredBehavior):
    old_behavior = self.config.filtered_behavior
    self.config.filtered_behavior = behavior
    
    # 🆕 保存配置到文件
    self._save_config()
    
    logger.info(f"更新过滤行为: {old_behavior.value} -> {behavior.value}")
    # ...rest of method
```

## 修复验证

### 1. 单元测试验证

- ✅ 配置更新立即写入文件
- ✅ YAML文件格式正确保持
- ✅ 重新加载配置正确读取新值

### 2. CLI命令验证

- ✅ `python main.py filter level low` - 等级设置持久化
- ✅ `python main.py filter behavior queue` - 行为设置持久化
- ✅ `python main.py filter status` - 重启后状态正确显示

### 3. 真实场景验证

**测试步骤**：
1. CLI设置过滤等级：`CRITICAL → LOW`
2. 立即检查配置文件：`min_level: LOW` ✅
3. CLI设置过滤行为：`silent → queue`
4. 立即检查配置文件：`filtered_behavior: queue` ✅
5. 模拟重启，查看状态：显示 `LOW` 和 `queue` ✅

## 修复影响

### 正面影响
- ✅ **配置持久化**：CLI设置的过滤配置永久保存
- ✅ **用户体验**：设置后重启应用，配置保持有效
- ✅ **一致性**：内存配置和文件配置同步
- ✅ **可靠性**：避免配置丢失导致的意外行为

### 安全考虑
- ✅ **异常处理**：文件写入失败时有错误日志，不影响应用运行
- ✅ **数据完整性**：更新前先读取原配置，只修改相关字段
- ✅ **向后兼容**：保持YAML文件结构和格式

## 相关文件

- `reminder/notification_filter.py` - 核心修复
- `reminder/cli.py` - CLI命令接口（无需修改）
- `reminder/scheduler.py` - 调度器接口（无需修改）
- `config.yaml` - 配置文件（自动更新）

## 总结

这个修复解决了CLI设置不持久化的问题，确保用户通过命令行设置的通知过滤配置能够正确保存到配置文件中，重启应用后配置保持有效。修复简单而有效，符合单一职责原则，并且有完整的错误处理机制。

**用户现在可以放心地使用以下CLI命令**：
- `python main.py filter level <LEVEL>` - 设置最低通知等级
- `python main.py filter behavior <BEHAVIOR>` - 设置过滤行为
- `python main.py filter status` - 查看当前过滤状态

所有设置都会立即生效并永久保存。
