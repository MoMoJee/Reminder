#!/usr/bin/env python3
"""
测试通知过滤器CLI功能
"""

import sys
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from reminder import ReminderDatabase, SchedulerEngine, WindowsNotifier, ReminderCLI

def test_filter_cli():
    """测试过滤器CLI功能"""
    print("🖥️ 测试通知过滤器CLI功能")
    print("=" * 50)
    
    # 初始化组件
    db = ReminderDatabase("../../test_filter_cli.sqlite")
    notifier = WindowsNotifier()
    scheduler = SchedulerEngine(db, notifier)
    cli = ReminderCLI(db, scheduler)
    
    print("✅ 组件初始化完成")
    
    # 启动调度器
    scheduler.start()
    
    try:
        # 测试查看过滤状态
        print("\n📊 测试 filter status 命令:")
        cli.run(['filter', 'status'])
        
        # 测试设置过滤等级
        print("\n🔧 测试 filter level 命令:")
        cli.run(['filter', 'level', 'high'])
        
        # 再次查看状态
        print("\n📊 查看更新后的状态:")
        cli.run(['filter', 'status'])
        
        # 测试设置过滤行为
        print("\n🎛️ 测试 filter behavior 命令:")
        cli.run(['filter', 'behavior', 'queue'])
        
        # 查看最终状态
        print("\n📊 查看最终状态:")
        cli.run(['filter', 'status'])
        
        # 测试清理命令
        print("\n🧹 测试 filter cleanup 命令:")
        cli.run(['filter', 'cleanup'])
        
    except Exception as e:
        print(f"❌ CLI测试失败: {e}")
    
    finally:
        # 停止调度器
        scheduler.stop()
        print("\n✅ 调度器已停止")

if __name__ == "__main__":
    test_filter_cli()
