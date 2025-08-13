"""
数据库变化监听器 - 检测数据库更新并通知调度器
"""

import os
import time
import threading
from pathlib import Path
from typing import Callable, Optional
from queue import Queue

from logger import logger

class DatabaseWatcher:
    """数据库变化监听器"""

    def __init__(self, db_path: str, callback: Callable[[], None]):
        self.db_path = Path(db_path)
        self.callback = callback
        self.running = False
        self.thread: Optional[threading.Thread] = None
        
        # 记录上次修改时间
        self.last_modified = self._get_modification_time()
        
        # 检查间隔（秒）
        self.check_interval = 2.0

    def start(self):
        """开始监听"""
        if self.running:
            return

        self.running = True
        self.thread = threading.Thread(target=self._watch_loop, daemon=True)
        self.thread.start()
        logger.info(f"开始监听数据库变化: {self.db_path}")

    def stop(self):
        """停止监听"""
        self.running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=5.0)
        logger.info("数据库监听已停止")

    def _get_modification_time(self) -> float:
        """获取数据库文件修改时间"""
        try:
            if self.db_path.exists():
                return self.db_path.stat().st_mtime
            return 0.0
        except Exception:
            return 0.0

    def _watch_loop(self):
        """监听循环"""
        while self.running:
            try:
                current_modified = self._get_modification_time()
                
                # 检查是否有变化
                if current_modified > self.last_modified:
                    logger.info("检测到数据库变化，触发重新加载")
                    self.last_modified = current_modified
                    
                    # 调用回调函数
                    try:
                        self.callback()
                    except Exception as e:
                        logger.error(f"处理数据库变化回调时出错: {e}")

                time.sleep(self.check_interval)

            except Exception as e:
                logger.error(f"数据库监听循环异常: {e}")
                time.sleep(self.check_interval)


class DatabaseChangeNotifier:
    """数据库变化通知器 - 用于调度器"""

    def __init__(self):
        self.reload_queue = Queue()
        self.watcher: Optional[DatabaseWatcher] = None

    def setup_watcher(self, db_path: str):
        """设置数据库监听器"""
        self.watcher = DatabaseWatcher(db_path, self._on_database_changed)
        self.watcher.start()

    def stop_watcher(self):
        """停止监听器"""
        if self.watcher:
            self.watcher.stop()

    def _on_database_changed(self):
        """数据库变化回调"""
        # 发送重新加载信号
        self.reload_queue.put("reload")

    def has_reload_request(self) -> bool:
        """检查是否有重新加载请求"""
        try:
            self.reload_queue.get_nowait()
            return True
        except:
            return False

    def clear_reload_requests(self):
        """清空重新加载请求"""
        while not self.reload_queue.empty():
            try:
                self.reload_queue.get_nowait()
            except:
                break
