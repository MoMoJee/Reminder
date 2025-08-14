"""
智能提醒器 - 主程序入口

TODO CIL 中 list 等命令给出的时间没有处理好时差
TODO queue 模式被置入队列的命令貌似被保存在内存中，数据库中没有明确说明，这导致如果程序中途终止，被按下不表的提醒不会再被触发
TODO 对 filter 行为，以及其他一些对配置文件的修改，不会被已经在运行的守护进程发现，例如我在守护进程的过滤为 debug 时，
    我先写一条 normal 信息，这是会正常触发。但是我在另一个控制台中设过滤器为 critical，再发一条同样的 normal 通知，仍会被正常触发。
    其他 config 配置也一样。我认为主进程不会在运行中检查config的变化，导致了这样的问题。
    可以通过增加检查来实现，或者其实，能否直接在守护进程中输入命令呢，哪种比较简单呢
TODO 删除的提示有点诡异，提示删除失败，但实际好像删除成功了。此外 list 给出的 id 不全，没法复制
TODO queue 管理的命令，手动恢复 uv run main.py queue restore 后，如果当前守护进程以更高过滤等级运行，则这条通知会被直接吃掉。
    不过其他情况都没问题：重启守护后会加载数据库中的队列数据，若仍过滤就继续保留在队列数据库，否则直接触发。
    此外 copilot 删掉了后面几个原有的方法，包括一个类似的队列恢复（它又新写了一个），不知道是为什么，可能和这个问题有关
TODO 时区参数貌似没有效果，命令输出仍旧为本地时间，且也没有呈现时间差。然后数据库存的也是 local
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
        # 配置监控相关
        self.config_last_modified = None
        self.config_check_interval = 5  # 每5秒检查一次配置文件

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

            # 初始化配置文件监控
            self._init_config_monitoring()

            # 主循环
            try:
                while self.running:
                    # 检查配置文件变化
                    self._check_config_changes()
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

    def _init_config_monitoring(self):
        """初始化配置文件监控"""
        try:
            config_path = Path("config.yaml")
            if config_path.exists():
                self.config_last_modified = config_path.stat().st_mtime
                logger.info("配置文件监控已启动")
            else:
                logger.warning("配置文件不存在，跳过监控")
        except Exception as e:
            logger.error(f"初始化配置监控失败: {e}")

    def _check_config_changes(self):
        """检查配置文件是否发生变化"""
        try:
            config_path = Path("config.yaml")
            if not config_path.exists():
                return

            current_modified = config_path.stat().st_mtime
            if (self.config_last_modified and 
                current_modified != self.config_last_modified):
                
                logger.info("检测到配置文件变化，重新加载配置...")
                self._reload_config()
                self.config_last_modified = current_modified
                
        except Exception as e:
            logger.error(f"检查配置变化失败: {e}")

    def _reload_config(self):
        """重新加载配置并应用到各组件"""
        try:
            from reminder.config_manager import reload_global_config
            
            # 重新加载全局配置
            reload_global_config()
            config_manager = get_config_manager()
            
            # 重新初始化通知器配置
            if self.notifier and hasattr(self.notifier, '_load_config'):
                notif_config = {
                    'win11_integration': config_manager.notifications.win11_integration,
                    'windows_toast_enabled': config_manager.notifications.windows_toast_enabled,
                    'powershell_fallback': config_manager.notifications.powershell_fallback,
                    'persistent_critical': config_manager.notifications.persistent_critical,
                    'duration_by_priority': config_manager.notifications.duration_by_priority,
                    'win11_features': config_manager.notifications.win11_features
                }
                self.notifier.config = self.notifier._load_config(notif_config)
                logger.debug("通知器配置已重新加载")
                
            # 通知调度器重新加载过滤器配置
            if (self.scheduler and 
                hasattr(self.scheduler, 'notification_filter') and 
                hasattr(self.scheduler.notification_filter, 'reload_config')):
                self.scheduler.notification_filter.reload_config()
                logger.debug("调度器过滤器配置已重新加载")
            else:
                logger.warning("调度器或其过滤器不支持配置重新加载")
                
            logger.info("配置重新加载完成")
            
        except Exception as e:
            logger.error(f"重新加载配置失败: {e}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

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
