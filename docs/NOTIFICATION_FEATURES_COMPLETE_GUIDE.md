# 智能提醒器通知系统功能详解

## 🔔 不同等级的提醒差异

智能提醒器支持4个等级的提醒，每个等级都有不同的弹出方式、提示音和视觉效果：

### 1. 低优先级 (LOW)
```
优先级: 4
弹出方式: 标准Toast通知
显示时长: 短时显示 (short)
提示音: 默认通知音 (ms-winsoundevent:Notification.Default)
按钮样式: 简单按钮 ["确定", "关闭"]
```

### 2. 普通优先级 (NORMAL)  
```
优先级: 3
弹出方式: 增强Toast通知
显示时长: 较长显示 (long)
提示音: 默认通知音 (ms-winsoundevent:Notification.Default)
按钮样式: 标准按钮 ["确定", "关闭"]
增强特性: 时间戳、增强文本格式
```

### 3. 高优先级 (HIGH)
```
优先级: 2
弹出方式: 持久化Toast通知 + 预播特殊声音
显示时长: 长时间显示 (long)
提示音: 提醒音 (ms-winsoundevent:Notification.Reminder)
按钮样式: 醒目按钮 ["✅ 确定", "🔕 稍后提醒"]
增强特性: 
  - 🔔 图标前缀
  - 详细时间戳
  - 更醒目的视觉效果
  - 预先播放系统声音
```

### 4. 紧急优先级 (CRITICAL)
```
优先级: 1
弹出方式: 多重通知组合
  1. 特殊声音预播 (critical级别系统音)
  2. 持久化Toast (scenario="alarm")
  3. 系统对话框 (MessageBox) 备选
  4. 控制台高亮提醒
显示时长: 长时间 + 警报模式
提示音: 警报音 (ms-winsoundevent:Notification.Looping.Alarm)
按钮样式: 紧急按钮 ["我知道了", "稍后提醒"]
增强特性:
  - 🚨 紧急图标
  - scenario="alarm" 确保最高可见性
  - 多重通知保障机制
  - 控制台彩色输出提醒
```

## 🔘 自定义按钮功能

### 按钮内容自定义
✅ **完全支持** - 可以自定义任意按钮文本和图标：

```xml
<actions>
    <action content="✅ 参加会议" arguments="join_meeting" activationType="background"/>
    <action content="⏰ 延迟5分钟" arguments="snooze_5" activationType="background"/>
    <action content="❌ 取消" arguments="cancel" activationType="background"/>
</actions>
```

### 按钮样式自定义
支持的自定义选项：
- 📝 按钮文本（支持emoji和特殊字符）
- 🎨 按钮参数（用于标识不同操作）
- 🎯 激活类型（background/foreground）

### 实际示例
系统已实现多种按钮模板：

**会议提醒:** ["✅ 参加会议", "⏰ 延迟5分钟", "❌ 取消"]

**用药提醒:** ["✅ 已服用", "⏰ 稍后提醒", "ℹ️ 查看说明"]

**运动提醒:** ["🏃 开始运动", "⏰ 延后1小时", "🚫 今天跳过"]

## 🔄 按钮回调机制

### 当前实现状态
❌ **直接Python回调**: 不支持
✅ **通知关闭**: 完全支持

### 技术原因
由于采用PowerShell + WinRT的实现方案，所有按钮都使用 `activationType="background"`：
- ✅ 优点: 点击按钮只关闭通知，不会启动其他应用程序
- ❌ 限制: 无法直接在Python层捕获按钮点击事件

### 回调替代方案
如果需要按钮回调功能，可以考虑以下方案：

#### 方案1: 本地HTTP服务监听
```python
# 在应用中启动HTTP服务监听按钮事件
# Toast XML中使用 activationType="protocol" 和自定义URL协议
<action content="确定" arguments="http://localhost:8080/reminder/ok" activationType="protocol"/>
```

#### 方案2: 文件系统监听
```python
# Toast按钮写入文件，Python监听文件变化
# 使用watchdog库监听特定目录
```

#### 方案3: 本地WinRT服务
```python
# 开发本地Windows运行时组件
# 直接集成到Toast通知系统
```

## 🎵 声音系统详解

### 支持的声音类型
系统支持多种Windows系统声音：

```
默认通知音: ms-winsoundevent:Notification.Default
提醒音: ms-winsoundevent:Notification.Reminder  
警报音: ms-winsoundevent:Notification.Looping.Alarm
系统音: ms-winsoundevent:Notification.System
短信音: ms-winsoundevent:Notification.SMS
邮件音: ms-winsoundevent:Notification.Mail
```

### 不同等级对应的声音策略
| 等级 | 声音选择 | 循环播放 | 播放时机 |
|------|----------|----------|----------|
| LOW | Default | ❌ | Toast显示时 |
| NORMAL | Default | ❌ | Toast显示时 |
| HIGH | Reminder + 预播 | ❌ | 预播 + Toast |
| CRITICAL | Alarm + 预播 | ❌ | 预播 + Toast |

### 自定义声音文件
虽然当前主要使用系统声音，但架构支持扩展为自定义音频文件：

```python
# 未来可扩展
custom_sound: Optional[str] = None  # 自定义声音文件路径
```

## ⚡ 通知可见性保障

### Toast弹出确保机制
1. **自定义AppId**: 使用"智能提醒器"专用ID，避免与系统应用冲突
2. **Background Activation**: 防止点击启动其他应用程序
3. **高优先级设置**: `Priority = High` + `SuppressPopup = false`
4. **Scenario设置**: 根据等级选择appropriate scenario (default/reminder/alarm)

### 多重通知保障
对于高优先级和紧急提醒：
- 🍞 **Toast通知** (主要)
- 🎈 **气球通知** (备选)
- 📟 **系统对话框** (紧急备选)
- 💬 **控制台提醒** (最后保障)

## 📊 功能完整性总结

| 功能 | 支持状态 | 详细说明 |
|------|----------|----------|
| 不同等级弹出效果 | ✅ 完全支持 | 4个等级，不同弹出方式和持久性 |
| 不同等级提示音 | ✅ 完全支持 | 4种不同的系统声音 |
| 按钮内容自定义 | ✅ 完全支持 | 任意文本、emoji、图标 |
| 按钮样式自定义 | ✅ 部分支持 | 文本、参数可定制，外观受系统限制 |
| 按钮点击回调 | ❌ 不支持 | 受限于WinRT/PowerShell实现方案 |
| 通知可见性 | ✅ 完全支持 | 多重保障机制，确保用户看到 |
| 点击行为控制 | ✅ 完全支持 | 避免启动其他应用，只关闭通知 |

## 🚀 使用建议

### 适用场景
当前实现非常适合以下使用场景：
- ✅ 定时提醒和通知
- ✅ 不同重要程度的分级提醒  
- ✅ 美观的用户界面交互
- ✅ 丰富的视觉和听觉反馈
- ✅ 多重提醒保障

### 不适用场景
如果需要以下功能，当前实现有限制：
- ❌ 复杂的按钮交互逻辑
- ❌ 按钮点击的程序化响应
- ❌ 深度集成的工作流自动化

### 扩展建议
如需按钮回调功能，建议：
1. 评估是否真的需要按钮回调（大部分场景下通知+关闭就足够）
2. 如确实需要，可考虑本地HTTP服务或文件监听方案
3. 对于复杂交互，可考虑开发专门的桌面应用界面

## 🎯 总结

智能提醒器的通知系统在以下方面表现出色：
- **分级通知**: 4个优先级，不同的弹出和声音效果
- **视觉定制**: 完全自定义的按钮内容和样式
- **可见性保障**: 多重机制确保重要提醒不被错过
- **用户体验**: 避免意外应用启动，操作简洁明了

对于大多数提醒和通知使用场景，当前实现已经提供了完整且优雅的解决方案。
