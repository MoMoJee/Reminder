"""
智能提醒器 - 主程序入口
TODO 弹出框的格式，包括标题、内容、时间、按钮等等。这些如何控制？为何每次我都会看到一条"提示：如果您看到这条通知，请点击确认收到"。此外不同级别的通知图标有何区别？以及那些被置入队列的通知显示的时间怎么一直是当前时间？不应该是设定时间吗？而且也没有提示说这是被置入，应该加上。此外在守护进程停止期间新增的提示、新增在当前时间之前的提示（尽管这个操作很没用）也是类似的道理
TODO stats 命令希望可以更加详尽
TODO 时区，logger 等级，quiet 设定等，热重载仍旧有些困难（或根本没有）。感觉可以加一些命令来修改这些配置而不是手动，然后加回调通知守护。不然检查文件更改比较麻烦（或者察觉到文件更改自动重启也行）
TODO RRule 怎么用
TODO 配置
  # 不同优先级通知的显示时长（秒）
  duration_by_priority:
    CRITICAL: 30                      # 关键通知显示30秒
    HIGH: 20                          # 高优先级通知显示20秒
    NORMAL: 10                        # 普通通知显示10秒
    LOW: 8                            # 低优先级通知显示8秒
    DEBUG: 5                          # 调试通知显示5秒
  中，CRITICAL 一直不消失，其他的会消失但是时间略长于这里的设定。不知道是巧合还是这个设置根本没有生效
TODO 貌似每新增一次提醒就会增加一些（约0.2mb）内存占用。虽然问题不大但是挺烦的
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

            # 初始化全局时区管理器
            from reminder.global_timezone import get_global_timezone_manager
            timezone_manager = get_global_timezone_manager()
            timezone_manager.initialize(config_manager)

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
            self.scheduler = SchedulerEngine(self.database, self.notifier, config_manager=config_manager)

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
            from logger import reload_logger_config
            
            # 重新加载全局配置
            reload_global_config()
            config_manager = get_config_manager()
            
            # 重新加载logger配置
            reload_logger_config()
            logger.info("日志配置已重新加载")
            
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
