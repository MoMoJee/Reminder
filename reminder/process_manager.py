"""
进程管理器 - 处理守护进程锁和状态管理
"""

import os
import time
import psutil
from pathlib import Path
from typing import Optional, Dict, Any
import json

from logger import logger

class ProcessManager:
    """进程管理器 - 防止重复启动守护进程"""

    def __init__(self, lock_dir: str = "data"):
        self.lock_dir = Path(lock_dir)
        self.lock_file = self.lock_dir / "reminder_daemon.lock"
        self.lock_dir.mkdir(exist_ok=True)

    def acquire_lock(self) -> bool:
        """获取进程锁"""
        try:
            # 检查锁文件是否存在
            if self.lock_file.exists():
                if self._is_process_running():
                    logger.warning("检测到守护进程已在运行")
                    return False
                else:
                    logger.info("清理过时的锁文件")
                    self.lock_file.unlink()

            # 创建新的锁文件
            lock_data = {
                "pid": os.getpid(),
                "start_time": time.time(),
                "hostname": os.environ.get("COMPUTERNAME", "unknown")
            }

            with open(self.lock_file, 'w', encoding='utf-8') as f:
                json.dump(lock_data, f, indent=2)

            logger.info(f"成功获取进程锁: PID {os.getpid()}")
            return True

        except Exception as e:
            logger.error(f"获取进程锁失败: {e}")
            return False

    def release_lock(self):
        """释放进程锁"""
        try:
            if self.lock_file.exists():
                self.lock_file.unlink()
                logger.info("进程锁已释放")
        except Exception as e:
            logger.error(f"释放进程锁失败: {e}")

    def _is_process_running(self) -> bool:
        """检查锁文件对应的进程是否还在运行"""
        try:
            with open(self.lock_file, 'r', encoding='utf-8') as f:
                lock_data = json.load(f)

            pid = lock_data.get("pid")
            if not pid:
                return False

            # 检查进程是否存在
            return psutil.pid_exists(pid)

        except (FileNotFoundError, json.JSONDecodeError, Exception):
            return False

    def get_daemon_status(self) -> Dict[str, Any]:
        """获取守护进程状态"""
        if not self.lock_file.exists():
            return {"running": False, "message": "守护进程未运行"}

        try:
            with open(self.lock_file, 'r', encoding='utf-8') as f:
                lock_data = json.load(f)

            if self._is_process_running():
                pid = lock_data.get("pid")
                start_time = lock_data.get("start_time", 0)
                uptime = time.time() - start_time

                return {
                    "running": True,
                    "pid": pid,
                    "uptime_seconds": int(uptime),
                    "start_time": time.ctime(start_time)
                }
            else:
                return {
                    "running": False,
                    "message": "锁文件存在但进程已停止",
                    "stale_lock": True
                }

        except Exception as e:
            return {
                "running": False,
                "message": f"状态检查失败: {e}",
                "error": True
            }

    def stop_daemon(self) -> bool:
        """停止守护进程"""
        try:
            if not self.lock_file.exists():
                logger.info("守护进程未运行")
                return True

            with open(self.lock_file, 'r', encoding='utf-8') as f:
                lock_data = json.load(f)

            pid = lock_data.get("pid")
            if not pid:
                logger.warning("锁文件中没有PID信息")
                self.lock_file.unlink()
                return True

            if not psutil.pid_exists(pid):
                logger.info("进程已不存在，清理锁文件")
                self.lock_file.unlink()
                return True

            # 尝试优雅地终止进程
            try:
                process = psutil.Process(pid)
                process.terminate()
                
                # 等待进程退出
                try:
                    process.wait(timeout=10)
                    logger.info(f"成功停止守护进程: PID {pid}")
                except psutil.TimeoutExpired:
                    logger.warning(f"进程 {pid} 未在超时时间内退出，强制终止")
                    process.kill()
                    process.wait()

                # 清理锁文件
                if self.lock_file.exists():
                    self.lock_file.unlink()

                return True

            except psutil.NoSuchProcess:
                logger.info("进程已不存在")
                self.lock_file.unlink()
                return True

        except Exception as e:
            logger.error(f"停止守护进程失败: {e}")
            return False
