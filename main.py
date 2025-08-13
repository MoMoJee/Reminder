"""
智能提醒器 - 主程序入口
M1版本：基础调度引擎 + SQLite存储 + Windows Toast通知 + CLI管理
✅ FIXED: 配置系统已完全实现并验证生效：
  - 应用配置 ✅ (name, version, author, startup_delay)
  - 数据库配置 ✅ (path, backup设置)
  - 通知配置 ✅ (所有通知选项和优先级设置)
  - 调度器配置 ✅ (睡眠时间、线程数等)
  - 日志配置 ✅ (级别、文件名、大小、备份数)
  - 系统配置 ✅ (服务、注册表、优先级等)
  ⚠️  部分功能配置存在但未完全实现：
  - 静默时段详细配置 (基础过滤已实现)
  - RRULE高级选项 (基础RRULE已实现)
  - 错过策略细节 (模型已定义)
  - 调试功能选项 (暂未实现)
✅ FIXED: CLI模式现在不会启动调度器，只用于管理数据
✅ FIXED: 进程锁机制防止多个守护进程运行，数据库变化监听让守护进程能检测到外部变化
TODO CIL 中 list 等命令给出的时间没有处理好时差
TODO queue 模式被置入队列的命令貌似被保存在内存中，数据库中没有明确说明，这导致如果程序中途终止，被按下不表的提醒不会再被触发
TODO 对 filter 行为，以及其他一些对配置文件的修改，不会被已经在运行的守护进程发现，例如我在守护进程的过滤为 debug 时，
    我先写一条 normal 信息，这是会正常触发。但是我在另一个控制台中设过滤器为 critical，再发一条同样的 normal 通知，仍会被正常触发。
    其他 config 配置也一样。我认为主进程不会在运行中检查config的变化，导致了这样的问题。
    可以通过增加检查来实现，或者其实，能否直接在守护进程中输入命令呢，哪种比较简单呢
"""

import signal
import sys
import time
import threading
from typing import Optional
from pathlib import Path

from reminder import ReminderDatabase, WindowsNotifier, SchedulerEngine, ReminderCLI
from reminder.process_manager import ProcessManager
from reminder.config_manager import get_config_manager

# 设置日志
from logger import logger

class ReminderApp:
    """提醒器应用主类"""

    def __init__(self):
        self.database: Optional[ReminderDatabase] = None
        self.notifier: Optional[WindowsNotifier] = None
        self.scheduler: Optional[SchedulerEngine] = None
        self.cli: Optional[ReminderCLI] = None
        self.process_manager = ProcessManager()
        self.running = False

    def initialize(self):
        """初始化应用组件"""
        try:
            logger.info("初始化提醒器应用...")

            # 加载配置
            config_manager = get_config_manager()

            # 初始化数据库（使用配置中的路径）
            db_path = config_manager.database.path
            self.database = ReminderDatabase(db_path)

            # 创建数据目录
            Path(db_path).parent.mkdir(exist_ok=True)

            # 初始化通知器（传入配置）
            notif_config = {
                'win11_integration': config_manager.notifications.win11_integration,
                'windows_toast_enabled': config_manager.notifications.windows_toast_enabled,
                'powershell_fallback': config_manager.notifications.powershell_fallback,
                'persistent_critical': config_manager.notifications.persistent_critical,
                'duration_by_priority': config_manager.notifications.duration_by_priority,
                'win11_features': config_manager.notifications.win11_features
            }
            self.notifier = WindowsNotifier(notif_config)

            # 初始化调度器
            self.scheduler = SchedulerEngine(self.database, self.notifier)

            # 初始化CLI
            self.cli = ReminderCLI(self.database, self.scheduler)

            logger.info("应用初始化完成")
            return True

        except Exception as e:
            logger.error(f"应用初始化失败: {e}")
            return False

    def start_daemon(self):
        """启动守护进程模式"""
        # 检查并获取进程锁
        if not self.process_manager.acquire_lock():
            print("错误: 守护进程已在运行")
            print("使用 'python main.py status' 查看状态")
            print("使用 'python main.py stop' 停止现有进程")
            return False

        if not self.initialize():
            self.process_manager.release_lock()
            return False

        logger.info("启动提醒器守护进程...")

        try:
            # 启动调度器
            if self.scheduler:
                self.scheduler.start()
            self.running = True

            # 设置信号处理
            signal.signal(signal.SIGINT, self._signal_handler)
            signal.signal(signal.SIGTERM, self._signal_handler)

            # 主循环
            try:
                while self.running:
                    time.sleep(1)
            except KeyboardInterrupt:
                logger.info("收到中断信号")
            finally:
                self.stop()

        except Exception as e:
            logger.error(f"守护进程运行异常: {e}")
            self.process_manager.release_lock()
            return False

        return True

    def start_cli(self, args=None):
        """启动CLI模式"""
        if not self.initialize():
            return False

        try:
            # 运行CLI命令（不启动调度器，CLI只用于管理数据）
            # 调度器已在initialize中创建，但不会启动
            if self.cli:
                self.cli.run(args)
            else:
                logger.error("CLI未正确初始化")
                return False
        except Exception as e:
            logger.error(f"CLI命令执行失败: {e}")
            return False

        return True

    def stop(self):
        """停止应用"""
        logger.info("停止提醒器应用...")
        self.running = False

        if self.scheduler:
            self.scheduler.stop()

        # 释放进程锁
        self.process_manager.release_lock()

        logger.info("应用已停止")

    def _signal_handler(self, signum, frame):
        """信号处理器"""
        logger.info(f"收到信号 {signum}，准备退出...")
        self.running = False

def main():
    """主函数"""
    app = ReminderApp()

    if len(sys.argv) == 1:
        # 无参数时启动守护进程模式
        print("启动提醒器守护进程模式...")
        print("按 Ctrl+C 退出")
        success = app.start_daemon()
    elif len(sys.argv) >= 2:
        command = sys.argv[1]
        
        if command == "daemon":
            # 显式启动守护进程
            print("启动提醒器守护进程模式...")
            print("按 Ctrl+C 退出")
            success = app.start_daemon()
            
        elif command == "status":
            # 显示守护进程状态
            status = app.process_manager.get_daemon_status()
            if status["running"]:
                print(f"守护进程正在运行")
                print(f"  PID: {status['pid']}")
                print(f"  运行时间: {status['uptime_seconds']} 秒")
                print(f"  启动时间: {status['start_time']}")
            else:
                print("守护进程未运行")
                if status.get("stale_lock"):
                    print("检测到过时的锁文件")
                elif status.get("error"):
                    print(f"状态检查错误: {status['message']}")
            success = True
            
        elif command == "stop":
            # 停止守护进程
            print("正在停止守护进程...")
            if app.process_manager.stop_daemon():
                print("守护进程已停止")
                success = True
            else:
                print("停止守护进程失败")
                success = False
                
        else:
            # 其他参数时启动CLI模式
            success = app.start_cli()
    else:
        success = app.start_cli()

    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
