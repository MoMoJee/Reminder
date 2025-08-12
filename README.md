# 智能提醒器 (Smart Reminder)

一个基于Python开发的智能提醒系统，支持Windows原生通知、时区处理、灵活的调度规则和命令行管理。

## 📋 目录

- [特性](#特性)
- [系统要求](#系统要求)
- [安装配置](#安装配置)
- [快速开始](#快速开始)
- [系统架构](#系统架构)
- [模块详解](#模块详解)
- [API接口](#api接口)
- [命令行工具](#命令行工具)
- [配置说明](#配置说明)
- [时区处理](#时区处理)
- [开发指南](#开发指南)
- [故障排除](#故障排除)

## ✨ 特性

- 🔔 **Windows原生通知**：支持Windows 10/11 Toast通知
- 🌍 **智能时区处理**：自动UTC转换，支持多时区输入显示
- 📅 **灵活调度规则**：支持一次性、重复和RRULE规则
- 💾 **SQLite存储**：轻量级本地数据库，支持并发访问
- 🖥️ **命令行界面**：完整的CLI工具，支持批量操作
- 🔧 **守护进程模式**：后台运行，持续监控提醒
- 📊 **统计分析**：提醒执行统计和性能监控
- 🛡️ **错误恢复**：自动重试机制和异常处理

## 🖥️ 系统要求

### 基础要求
- **操作系统**: Windows 10 1903+ 或 Windows 11
- **Python版本**: Python 3.13+
- **内存**: 最少 100MB 可用内存
- **存储**: 最少 50MB 可用空间

### 可选增强
- **Windows 11**: 支持更丰富的通知样式
- **pywin32**: Windows系统集成增强功能

## 🚀 安装配置

### 1. 克隆项目
```bash
git clone https://github.com/assistant/smart-reminder.git
cd smart-reminder
```

### 2. 安装依赖

#### 使用pip（推荐）
```bash
# 基础安装
pip install -r requirements.txt

# 或者使用项目配置安装
pip install -e .
```

#### 使用uv（更快）
```bash
# 安装uv
pip install uv

# 安装项目依赖
uv pip install -e .
```

### 3. 核心依赖说明

```toml
# 必需依赖
concurrent-log-handler>=0.9.28  # 并发日志处理
win10toast>=0.9                 # Windows通知
python-dateutil>=2.8.0          # 日期处理
icalendar>=5.0.0                # RRULE支持
pyyaml>=6.0.0                   # 配置文件
pytz>=2023.3                    # 时区处理
psutil>=5.9.0                   # 系统监控
winsdk                          # Windows SDK

# 可选依赖（Windows 11增强）
pywin32>=306                    # Windows API
```

### 4. 初始化项目
```bash
# 创建必要目录
mkdir -p data logs

# 运行快速测试
python quick_start.py
```

## 🏃‍♂️ 快速开始

### 一键体验
```bash
# 运行快速开始脚本，体验所有功能
python quick_start.py
```

### 基础使用

#### 1. 创建提醒
```bash
# 5分钟后提醒
python main.py create "开会提醒" -d 5m

# 指定具体时间
python main.py create "重要会议" -at "2024-01-15 14:30"

# 每日重复提醒
python main.py create "喝水提醒" -d 2h --repeat daily
```

#### 2. 查看提醒
```bash
# 查看所有提醒
python main.py list

# 查看今日提醒
python main.py list --today

# 查看统计信息
python main.py stats
```

#### 3. 启动守护进程
```bash
# 后台运行监控
python main.py
```

## 🏗️ 系统架构

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   命令行界面     │    │   快速开始脚本   │    │   配置文件       │
│   (CLI)         │    │   (Quick Start) │    │   (Config)      │
└─────────────────┘    └─────────────────┘    └─────────────────┘
          │                       │                       │
          └───────────────────────┼───────────────────────┘
                                  │
┌─────────────────────────────────┼─────────────────────────────────┐
│                            主应用程序                                │
│                         (ReminderApp)                            │
└─────────────────────────────────┼─────────────────────────────────┘
                                  │
          ┌───────────────────────┼───────────────────────┐
          │                       │                       │
┌─────────▼──────┐    ┌──────────▼──────────┐    ┌───────▼────────┐
│   数据库层      │    │     调度引擎         │    │   通知系统      │
│ (Database)     │    │  (Scheduler)        │    │ (Notifier)     │
│                │    │                     │    │                │
│ ├─ 提醒存储     │    │ ├─ 任务调度          │    │ ├─ Toast通知    │
│ ├─ 状态管理     │    │ ├─ 时间计算          │    │ ├─ 声音提醒     │
│ └─ 数据迁移     │    │ └─ 重复规则          │    │ └─ 错误处理     │
└────────────────┘    └─────────────────────┘    └────────────────┘
          │                       │                       │
┌─────────▼──────┐    ┌──────────▼──────────┐    ┌───────▼────────┐
│   模型层        │    │     时区工具         │    │   日志系统      │
│  (Models)      │    │ (TimeZone Utils)    │    │  (Logger)      │
│                │    │                     │    │                │
│ ├─ 提醒模型     │    │ ├─ UTC转换          │    │ ├─ 结构化日志    │
│ ├─ 状态枚举     │    │ ├─ 本地时区          │    │ ├─ 并发安全     │
│ └─ 验证规则     │    │ └─ 格式化显示        │    │ └─ 文件轮转     │
└────────────────┘    └─────────────────────┘    └────────────────┘
```

## 📦 模块详解

### 核心模块

#### 1. 数据库层 (`reminder/database.py`)
- **功能**: SQLite数据库操作，提醒数据的CRUD
- **特性**: 并发安全、自动迁移、事务支持
- **接口**: `ReminderDatabase`类

#### 2. 调度引擎 (`reminder/scheduler.py`)
- **功能**: 提醒任务的调度和执行
- **特性**: 多线程安全、自动重试、性能监控
- **接口**: `SchedulerEngine`类

#### 3. 通知系统 (`reminder/windows_notifier.py`)
- **功能**: Windows系统通知的发送
- **特性**: Toast通知、声音提醒、错误处理
- **接口**: `WindowsNotifier`类

#### 4. 模型层 (`reminder/models.py`)
- **功能**: 数据模型定义和验证
- **特性**: 类型安全、数据验证、序列化支持
- **接口**: `Reminder`、`NotificationLevel`等

### 工具模块

#### 5. 时区工具 (`reminder/timezone_utils.py`)
- **功能**: 时区转换和格式化
- **特性**: UTC标准化、多时区支持、自动检测
- **接口**: `TimeZoneUtils`类

#### 6. 日志系统 (`logger.py`)
- **功能**: 结构化日志记录
- **特性**: 并发安全、自动轮转、多进程支持
- **接口**: 全局`logger`实例

#### 7. 命令行界面 (`reminder/cli.py`)
- **功能**: 完整的CLI工具
- **特性**: 参数验证、帮助文档、批量操作
- **接口**: `ReminderCLI`类

## 🔌 API接口

### 数据库操作

```python
from reminder import ReminderDatabase, Reminder, NotificationLevel

# 初始化数据库
db = ReminderDatabase("data/reminders.sqlite")

# 创建提醒
reminder = Reminder(
    title="测试提醒",
    content="这是一个测试",
    trigger_time=datetime.now() + timedelta(minutes=5),
    notification_level=NotificationLevel.NORMAL
)
reminder_id = db.create_reminder(reminder)

# 查询提醒
reminders = db.get_active_reminders()
reminder = db.get_reminder(reminder_id)

# 更新状态
db.update_reminder_status(reminder_id, ReminderStatus.COMPLETED)

# 删除提醒
db.delete_reminder(reminder_id)
```

### 调度器操作

```python
from reminder import SchedulerEngine, WindowsNotifier

# 初始化调度器
notifier = WindowsNotifier()
scheduler = SchedulerEngine(db, notifier)

# 启动调度器
scheduler.start()

# 添加任务
scheduler.schedule_reminder(reminder)

# 停止调度器
scheduler.stop()
```

### 时区处理

```python
from reminder import TimeZoneUtils
from datetime import datetime

# 获取当前UTC时间
utc_now = TimeZoneUtils.now_utc()

# 本地时间转UTC
local_time = datetime.now()
utc_time = TimeZoneUtils.to_utc(local_time)

# UTC转本地时间
local_time = TimeZoneUtils.to_local(utc_time)

# 格式化显示
display_time = TimeZoneUtils.format_for_display(utc_time)

# 时区转换
beijing_time = TimeZoneUtils.to_timezone(utc_time, 'Asia/Shanghai')
```

### 通知发送

```python
from reminder import WindowsNotifier, NotificationLevel

notifier = WindowsNotifier()

# 发送通知
success = notifier.send_notification(
    title="提醒标题",
    message="提醒内容",
    level=NotificationLevel.HIGH,
    duration="long"
)

# 检查通知功能
if notifier.is_available():
    print("通知系统可用")
```

## 🖥️ 命令行工具

### 基础命令

```bash
# 创建提醒
python main.py create <title> [options]
  -d, --duration     倒计时 (如: 5m, 2h, 1d)
  -at, --at-time     指定时间 (如: "2024-01-15 14:30")
  -c, --content      提醒内容
  --repeat           重复类型 (daily, weekly, monthly)
  --timezone         输入时区 (如: Asia/Shanghai)
  --level            通知级别 (low, normal, high, critical)

# 查看提醒
python main.py list [options]
  --today            只显示今日提醒
  --status           按状态过滤 (active, completed, failed)
  --limit            限制显示数量

# 管理提醒
python main.py update <id> [options]
python main.py delete <id>
python main.py trigger <id>     # 立即触发
python main.py pause <id>       # 暂停
python main.py resume <id>      # 恢复

# 系统操作
python main.py stats            # 统计信息
python main.py cleanup          # 清理过期提醒
python main.py test-notification # 测试通知
```

### 高级用法

```bash
# 批量创建
python main.py create "每日站会" -at "09:30" --repeat daily
python main.py create "周报提醒" -at "Friday 17:00" --repeat weekly

# 时区指定
python main.py create "国际会议" -at "2024-01-15 14:30" --timezone "America/New_York"

# 导入导出
python main.py export --format json > reminders.json
python main.py import --file reminders.json

# 守护进程
python main.py daemon           # 前台运行
python main.py daemon --background  # 后台运行
```

## ⚙️ 配置说明

### 配置文件 (`config.yaml`)

```yaml
# 数据库配置
database:
  file: "data/reminders.sqlite"
  backup_interval: 86400  # 24小时
  
# 通知配置
notifications:
  enabled: true
  default_duration: "short"  # short, long
  sound_enabled: true
  
# 调度器配置
scheduler:
  check_interval: 30  # 秒
  max_retries: 3
  retry_delay: 60
  
# 日志配置
logging:
  level: "INFO"  # DEBUG, INFO, WARNING, ERROR
  file_size: 10485760  # 10MB
  backup_count: 5
  
# 时区配置
timezone:
  default: "local"  # 或具体时区如 "Asia/Shanghai"
  display_format: "%Y-%m-%d %H:%M:%S %Z"
```

### 环境变量

```bash
# 设置数据目录
export REMINDER_DATA_DIR="/path/to/data"

# 设置日志级别
export REMINDER_LOG_LEVEL="DEBUG"

# 禁用通知（用于测试）
export REMINDER_DISABLE_NOTIFICATIONS="true"
```

## 🌍 时区处理

### 设计原则
- **存储标准化**: 数据库中统一存储UTC时间
- **输入灵活**: 支持本地时间和指定时区输入
- **显示本地化**: 自动转换为用户本地时区显示

### 使用示例

```python
# 不同时区的提醒创建
from reminder import TimeZoneUtils

# 使用本地时间
local_time = "2024-01-15 14:30"
utc_time = TimeZoneUtils.parse_time(local_time, timezone='local')

# 使用指定时区
beijing_time = "2024-01-15 14:30"
utc_time = TimeZoneUtils.parse_time(beijing_time, timezone='Asia/Shanghai')

# 使用UTC时间
utc_time = TimeZoneUtils.parse_time("2024-01-15 06:30", timezone='UTC')
```

### CLI时区支持

```bash
# 本地时间输入（默认）
python main.py create "本地会议" -at "14:30"

# 指定时区输入
python main.py create "北京会议" -at "14:30" --timezone "Asia/Shanghai"
python main.py create "纽约会议" -at "14:30" --timezone "America/New_York"

# UTC时间输入
python main.py create "UTC会议" -at "06:30" --timezone "UTC"
```

## 🛠️ 开发指南

### 开发环境搭建

```bash
# 克隆仓库
git clone https://github.com/assistant/smart-reminder.git
cd smart-reminder

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装开发依赖
pip install -e ".[dev]"

# 安装pre-commit钩子
pre-commit install
```

### 代码风格

```bash
# 格式化代码
black .
isort .

# 类型检查
mypy reminder/

# 运行测试
pytest tests/ -v
```

### 项目结构

```
smart-reminder/
├── reminder/              # 核心包
│   ├── __init__.py       # 包初始化，导出公共接口
│   ├── models.py         # 数据模型
│   ├── database.py       # 数据库操作
│   ├── scheduler.py      # 调度引擎
│   ├── windows_notifier.py  # 通知系统
│   ├── timezone_utils.py # 时区工具
│   └── cli.py           # 命令行界面
├── main.py              # 主程序入口
├── logger.py            # 日志系统
├── config.yaml          # 配置文件
├── quick_start.py       # 快速开始脚本
├── data/               # 数据目录
├── logs/               # 日志目录
├── tests/              # 测试目录
└── examples/           # 示例脚本
```

### 扩展开发

#### 添加新的通知方式

```python
# 继承基础通知器类
class EmailNotifier:
    def send_notification(self, title, message, level):
        # 实现邮件发送逻辑
        pass
    
    def is_available(self):
        # 检查邮件配置
        return True
```

#### 添加新的调度规则

```python
# 扩展调度器
class CustomScheduler(SchedulerEngine):
    def calculate_next_run(self, reminder):
        # 实现自定义调度逻辑
        pass
```

## 🔧 故障排除

### 常见问题

#### 1. 依赖安装失败

```bash
# 问题：concurrent-log-handler安装失败
# 解决：使用fallback方案
pip install --no-deps concurrent-log-handler

# 或者修改logger.py使用标准库
USE_CONCURRENT_HANDLER = False
```

#### 2. 通知不显示

```bash
# 检查Windows通知设置
python main.py test

# 测试通知器状态
python -c "from reminder import WindowsNotifier; notifier = WindowsNotifier(); print(notifier.get_status())"

# 手动测试通知
python -c "from reminder import WindowsNotifier; notifier = WindowsNotifier(); print(notifier.test_notification())"
```

**注意**：本系统已经完全解决了以下常见问题：
- ✅ `pkg_resources` 弃用警告（已替换为改进的通知器）
- ✅ `WPARAM TypeError` 错误（已修复参数处理）
- ✅ `win10toast` 兼容性问题（已使用原生Windows API）

#### 3. 通知系统升级说明

系统已升级到更稳定的通知方案：
- **优先使用**：Windows原生Toast通知 (PowerShell + Windows.UI.Notifications)
- **备选方案**：PowerShell气球通知 (System.Windows.Forms)
- **最后保障**：控制台通知 + 系统声音

无需手动配置 `win10toast`，系统会自动选择最佳可用方法。

#### 3. 时区问题

```bash
# 检查时区设置
python -c "from reminder import TimeZoneUtils; print(TimeZoneUtils.get_local_timezone())"

# 重置时区缓存
python -c "from reminder import TimeZoneUtils; TimeZoneUtils.clear_cache()"
```

#### 4. 数据库锁定

```bash
# 检查数据库状态
python -c "from reminder import ReminderDatabase; db = ReminderDatabase(); print(db.get_statistics())"

# 修复数据库
python main.py repair-database
```

### 日志调试

```bash
# 启用调试日志
export REMINDER_LOG_LEVEL="DEBUG"
python main.py

# 查看日志文件
tail -f logs/reminder.log

# 分析错误
python -c "from logger import logger; logger.analyze_errors()"
```

### 性能优化

```bash
# 清理过期数据
python main.py cleanup --days 30

# 优化数据库
python main.py vacuum-database

# 检查内存使用
python -c "from reminder import get_memory_usage; print(get_memory_usage())"
```

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。

## 🤝 贡献

欢迎提交Issue和Pull Request！

1. Fork 项目
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启 Pull Request

## 📞 支持

- 📚 [文档](https://github.com/assistant/smart-reminder/wiki)
- 🐛 [Bug报告](https://github.com/assistant/smart-reminder/issues)
- 💡 [功能请求](https://github.com/assistant/smart-reminder/issues)
- 📧 [邮件支持](mailto:assistant@example.com)

---

**智能提醒器** - 让时间管理更智能 ⏰