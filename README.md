## 开发者接口与集成

### 主入口与初始化
```python
from reminder import ReminderDatabase, WindowsNotifier, SchedulerEngine, ReminderCLI
from reminder.config_manager import get_config_manager

# 加载配置
config_manager = get_config_manager()
db_path = config_manager.database.path
database = ReminderDatabase(db_path)
notifier = WindowsNotifier(config_manager._raw_config.get('notifications', {}))
scheduler = SchedulerEngine(database, notifier, config_manager=config_manager)
cli = ReminderCLI(database, scheduler)
```

### 创建提醒对象
```python
from reminder.models import Reminder, NotificationLevel
reminder = Reminder(
  title="会议",
  content="周例会",
  priority=NotificationLevel.HIGH,
  trigger_at=datetime(2025, 8, 19, 9, 0),
  tags=["工作", "重要"]
)
database.save_reminder(reminder)
```

### 使用RRULE创建重复提醒
```python
from reminder.models import Reminder, NotificationLevel, TimeZoneHandling
from reminder.rrule_parser import RRuleParser
rrule_str = "FREQ=WEEKLY;BYDAY=MO,WE,FR"
parser = RRuleParser()
rrule_info = parser.parse_rrule(rrule_str, datetime(2025,8,19,9,0), TimeZoneHandling.LOCAL)
reminder = Reminder(
  title="工作日提醒",
  priority=NotificationLevel.NORMAL,
  trigger_at=datetime(2025,8,19,9,0),
  rrule=rrule_str,
  rrule_info=rrule_info
)
database.save_reminder(reminder)
```

### 🆕 使用Webhook同步
```python
from reminder import WebhookNotifier, WebhookSyncManager

# 初始化 Webhook
webhook_config = {
    'enabled': True,
    'base_url': 'https://your-api.com',
    'api_key': 'your-key'
}
webhook_notifier = WebhookNotifier(webhook_config)
sync_manager = WebhookSyncManager(database, webhook_notifier)

# 发送提醒到远程服务
webhook_notifier.send_reminder(reminder)

# 同步提醒
stats = sync_manager.sync_reminders()
print(f"上传: {stats['uploaded']}, 下载: {stats['downloaded']}")
```

### 发送通知
```python
notifier.send_notification(reminder)
```

### 调度器用法
```python
scheduler.add_reminder(reminder)
scheduler.start()
# ...自动触发提醒
scheduler.stop()
```

### 查询与管理提醒
```python
reminders = database.get_all_reminders()
for r in reminders:
  print(r.title, r.next_trigger)

reminder = database.get_reminder(reminder_id)
reminder.pause()
database.save_reminder(reminder)
```

### 静默时段与过滤器
```python
from reminder.quiet_hours_filter import QuietHoursFilterManager
from reminder.notification_filter import NotificationLevelFilter
filter = NotificationLevelFilter("config.yaml", database)
quiet_manager = QuietHoursFilterManager(config_manager._raw_config, filter)
quiet_manager.get_status()
```

### 配置管理
```python
from reminder.config_manager import get_config_manager
config_manager = get_config_manager()
print(config_manager.notifications.duration_by_priority)
```

### 数据模型参考
详见 `reminder/models.py`，如 `Reminder`, `NotificationLevel`, `ReminderStatus`, `QuietHoursPeriod`, `RRuleInfo` 等。

### 典型集成流程
1. 初始化配置、数据库、通知器、调度器
2. 创建提醒对象并保存
3. 启动调度器自动触发
4. 可用静默时段、过滤器、RRULE等高级功能
5. 支持自定义集成和扩展
# 智能提醒器 (Reminder)

## 项目简介
智能提醒器是一款面向 Windows 11 的本地提醒管理工具，支持 iCal RRULE 重复规则、原生通知、静默时段过滤、命令行管理、配置热重载等功能。适用于个人任务提醒、定时通知、静默时段自动管理等场景。

## 主要功能
- **守护进程模式**：持续运行，自动调度提醒，支持配置文件热重载。
- **命令行模式 (CLI)**：支持提醒创建、查询、标签、优先级、RRULE 构建与预览、静默时段等操作。
- **iCal RRULE 支持**：可灵活设置重复提醒规则，兼容 RFC 5545 标准。
- **静默时段管理**：支持自动调整和用户自定义静默时段，过滤不需要的通知。
- **多级通知优先级**：支持 CRITICAL/HIGH/NORMAL/LOW/DEBUG 五级优先级及自定义显示时长。
- **🆕 HTTP Webhook 同步**：支持与远程服务双向同步，实现多设备提醒共享。
- **配置热重载**：自动检测 `config.yaml` 变更并应用，无需重启。
- **日志管理**：支持日志等级调整和热重载。
- **SQLite 数据库**：本地持久化提醒数据，安全可靠。

# 智能提醒器 (Reminder)

## 项目简介
本项目是一款面向 Windows 11 的本地智能提醒管理工具，支持 iCal RRULE 重复规则、原生通知、静默时段过滤、命令行管理、配置热重载等功能。

## 主要功能
- 守护进程模式：自动调度提醒，支持配置热重载。
- 命令行模式（CLI）：支持提醒创建、编辑、删除、暂停、恢复、触发、统计、队列管理、过滤器、静默时段、时区、RRULE等操作。
- iCal RRULE支持：可灵活设置复杂重复规则，兼容RFC 5545标准。
- 静默时段管理：支持自动调整和用户自定义，过滤不需要的通知。
- 多级通知优先级：CRITICAL/HIGH/NORMAL/LOW/DEBUG，显示时长可配置。
- SQLite数据库：本地持久化提醒数据。
- 日志管理：支持等级调整和热重载。

## 安装与环境
1. Python 3.13+
2. Windows 10/11
3. 安装依赖：
   ```powershell
   uv sync
   ```
4. 编辑 `config.yaml` 配置文件

## 使用方法
### 守护进程模式
```powershell
python main.py
```
或
```powershell
python main.py daemon
```
支持配置文件热重载。

### 命令行模式（CLI）
```powershell
python main.py [命令] [参数]
```
#### 常用命令
- 创建提醒：
  ```powershell
  python main.py create "会议" -t "2025-08-19 09:00:00" -p high --tags 工作,重要
  ```
- 列出提醒：
  ```powershell
  python main.py list --compact
  ```
- 编辑提醒：
  ```powershell
  python main.py edit <id> -t "2025-08-20 10:00:00" -p normal
  ```
- 删除提醒：
  ```powershell
  python main.py delete <id>
  ```
- 暂停/恢复提醒：
  ```powershell
  python main.py pause <id>
  python main.py resume <id>
  ```
- 立即触发提醒：
  ```powershell
  python main.py trigger <id>
  ```
- 统计信息：
  ```powershell
  python main.py stats
  ```
- 队列管理：
  ```powershell
  python main.py queue status
  python main.py queue restore
  python main.py queue cleanup
  ```
- 通知过滤器：
  ```powershell
  python main.py filter status
  python main.py filter level high
  python main.py filter behavior queue
  ```
- 静默时段管理：
  ```powershell
  python main.py quiet status
  python main.py quiet config
  python main.py quiet disable --duration 120
  python main.py quiet enable --reset
  python main.py quiet test 22:30 --date 2025-08-19
  ```
- 时区管理：
  ```powershell
  python main.py timezone info
  python main.py timezone check
  ```
- 🆕 Webhook 同步管理：
  ```powershell
  python main.py webhook config --url "https://your-api.com" --api-key "your-key" --enable
  python main.py webhook status
  python main.py webhook test
  python main.py webhook sync
  python main.py webhook send <id>
  ```
- RRULE重复规则：
  ```powershell
  python main.py rrule create "早起提醒" "FREQ=DAILY;BYHOUR=7" -t "2025-08-19 07:00:00"
  python main.py rrule template "工作日提醒" workdays -t "2025-08-19 09:00:00"
  python main.py rrule list --compact
  python main.py rrule validate "FREQ=WEEKLY;BYDAY=MO,WE,FR"
  python main.py rrule preview "FREQ=DAILY;INTERVAL=1" -s "2025-08-19 09:00:00" -n 5
  python main.py rrule build
  python main.py rrule edit <id> "FREQ=DAILY;INTERVAL=2"
  python main.py rrule show <id> -n 10
  ```

## 配置说明
`config.yaml` 示例：
```yaml

## 配置说明
`config.yaml` 示例：
```yaml
## 配置说明
`config.yaml` 示例：
```yaml
notifications:
  webhook:
    enabled: true                     # 启用 Webhook
    base_url: "https://your-api.com"  # API 基础 URL
    api_key: "your-api-key"           # API 密钥
    secret_key: "hmac-secret"         # HMAC 签名密钥
    timeout: 30                       # 超时时间（秒）
    device_name: "Windows-Reminder"   # 设备名称
    sync_interval: 300                # 同步间隔（秒）

duration_by_priority:
  CRITICAL: 30
  HIGH: 20
  NORMAL: 10
  LOW: 8
  DEBUG: 5
quiet_hours:
  enabled: true
  periods:
    - start: "22:00"
      end: "07:00"
database:
  path: "data/reminders.sqlite"

## 主要模块说明
- `main.py`：主入口，支持守护进程和CLI模式，自动热重载配置。
- `reminder/cli.py`：命令行接口，支持所有提醒、队列、过滤、静默时段、RRULE等管理。
- `reminder/scheduler.py`：调度器，自动触发提醒，支持队列和静默时段。
- `reminder/database.py`：数据库操作，SQLite持久化。
- `reminder/rrule_parser.py`/`rrule_engine.py`：RRULE解析与计算。
- `reminder/quiet_hours.py`/`quiet_hours_filter.py`：静默时段管理。
- `reminder/config_manager.py`：配置管理，支持热重载。
- `logger.py`：日志管理。

## 测试
测试脚本位于 `tests/` 目录，覆盖静默时段、提醒、配置等核心功能。
运行方法：
```powershell
python tests/0.1.8/test_final_acceptance.py
```

## 常见问题
- 配置热重载异常：请确保 `config.yaml` 格式正确。
- 通知显示时长未生效：请检查 `duration_by_priority` 配置项。
- 静默时段不生效：请检查 `quiet_hours` 配置。
- 内存占用随提醒增加：属正常现象，极大量提醒建议定期清理。

## 参考文档
- `docs/RRULE_USAGE_GUIDE.md`：RRULE完整语法和用法
- `docs/RRULE_QUICK_REFERENCE.md`：常用RRULE模板速查
- `docs/NOTIFICATION_FEATURES_COMPLETE_GUIDE.md`：通知功能说明
- `docs/NOTIFICATION_FILTER_COMPLETE_GUIDE.md`：过滤器说明
- `docs/静默时段快速参考.md`：静默时段命令与配置说明

## License
MIT
logging:
  level: "INFO"
```

## 目录结构
```
Reminder/
├── main.py                # 主入口
├── config.yaml            # 配置文件
├── reminder/              # 核心模块
│   ├── cli.py             # 命令行接口
│   ├── scheduler.py       # 调度器
│   ├── database.py        # 数据库
│   ├── rrule_parser.py    # RRULE解析
│   ├── quiet_hours.py     # 静默时段
│   ├── ...                # 其他功能模块
├── logger.py              # 日志管理
├── data/                  # 数据库文件
├── logs/                  # 日志文件
├── tests/                 # 测试脚本
└── README.md              # 项目说明
```

## 测试
- 测试脚本位于 `tests/` 目录，覆盖静默时段、提醒、配置等核心功能。
- 运行方法：
  ```powershell
  python tests/0.1.8/test_final_acceptance.py
  ```

## 常见问题
- 配置热重载异常：请确保 `config.yaml` 格式正确，日志等级可通过配置调整。
- 通知显示时长未生效：请检查 `duration_by_priority` 配置项。
- 内存占用随提醒增加：属正常现象，提醒数量极大时建议定期清理。

## 贡献与反馈
欢迎提交 Issue 或 PR，或通过邮箱联系作者。

## License
MIT
