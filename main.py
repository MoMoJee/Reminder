"""
智能提醒器 - 主程序入口
M1版本：基础调度引擎 + SQLite存储 + Windows Toast通知 + CLI管理
TODO config 中的 log 等配置不生效，确认一下究竟哪些是有效的
✅ FIXED: CLI模式现在不会启动调度器，只用于管理数据
✅ FIXED: 进程锁机制防止多个守护进程运行，数据库变化监听让守护进程能检测到外部变化
"""

import signal
import sys
import time
import threading
from typing import Optional
from pathlib import Path

from reminder import ReminderDatabase, WindowsNotifier, SchedulerEngine, ReminderCLI
from reminder.process_manager import ProcessManager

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

            # 初始化数据库
            self.database = ReminderDatabase("data/reminders.sqlite")

            # 创建数据目录
            Path("data").mkdir(exist_ok=True)

            # 初始化通知器
            self.notifier = WindowsNotifier()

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
