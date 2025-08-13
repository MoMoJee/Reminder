"""
智能提醒器 - 主程序入口
M1版本：基础调度引擎 + SQLite存储 + Windows Toast通知 + CLI管理
TODO config 中的 log 等配置不生效，确认一下究竟哪些是有效的
TODO 运行 CIL 的时候，不管是不是运行守护进程，都会运行一次。
TODO 守护进程的检查很玄学。我开启一个守护，那我就没法在这个命令行中create。但是我在另一个命令行中向数据库写入提醒，守护程序察觉不到，得重启。
"""

import signal
import sys
import time
import threading
from pathlib import Path

from reminder import ReminderDatabase, WindowsNotifier, SchedulerEngine, ReminderCLI

# 设置日志
from logger import logger

class ReminderApp:
    """提醒器应用主类"""

    def __init__(self):
        self.database = None
        self.notifier = None
        self.scheduler = None
        self.cli = None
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
        if not self.initialize():
            return False

        logger.info("启动提醒器守护进程...")

        # 启动调度器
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

        return True

    def start_cli(self, args=None):
        """启动CLI模式"""
        if not self.initialize():
            return False

        # 启动调度器（后台模式）
        self.scheduler.start()

        try:
            # 运行CLI命令
            self.cli.run(args)
        finally:
            # 停止调度器
            self.scheduler.stop()

        return True

    def stop(self):
        """停止应用"""
        logger.info("停止提醒器应用...")
        self.running = False

        if self.scheduler:
            self.scheduler.stop()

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
    else:
        # 有参数时启动CLI模式
        success = app.start_cli()

    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
