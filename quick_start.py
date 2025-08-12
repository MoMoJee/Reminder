"""
智能提醒器 - 快速开始脚本
一键体验所有功能
"""

import subprocess
import sys
import time
from datetime import datetime, timedelta

def check_dependencies():
    """检查依赖"""
    print("检查依赖...")
    try:
        import win10toast
        print("✓ win10toast 已安装")
        return True
    except ImportError:
        print("✗ win10toast 未安装")
        print("请运行: pip install win10toast")
        return False

def create_sample_reminders():
    """创建示例提醒"""
    print("\n创建示例提醒...")

    # 示例提醒列表
    reminders = [
        {
            'title': '欢迎使用提醒器',
            'type': 'countdown',
            'duration': '10s',
            'content': '这是您的第一个提醒！',
            'priority': 'high'
        },
        {
            'title': '喝水提醒',
            'type': 'countdown', 
            'duration': '30s',
            'content': '记得多喝水，保持身体健康',
            'priority': 'normal'
        },
        {
            'title': '明天的会议',
            'type': 'fixed',
            'time': (datetime.now() + timedelta(days=1)).replace(hour=9, minute=0, second=0),
            'content': '团队周会 - 会议室A',
            'priority': 'high'
        }
    ]

    created_ids = []

    for reminder in reminders:
        cmd = ['python', 'main.py', 'create', reminder['title']]

        if reminder['type'] == 'countdown':
            cmd.extend(['-d', reminder['duration']])
        else:
            cmd.extend(['-t', reminder['time'].strftime('%Y-%m-%d %H:%M:%S')])

        cmd.extend([
            '-c', reminder['content'],
            '-p', reminder['priority']
        ])

        print(f"创建: {reminder['title']}")
        result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')

        if result.returncode == 0:
            # 从输出中提取提醒ID
            if "创建提醒成功:" in result.stdout:
                reminder_id = result.stdout.split("创建提醒成功:")[1].split('\n')[0].strip()
                created_ids.append(reminder_id)
                print(f"  ✓ 成功 (ID: {reminder_id[:8]})")
            else:
                print("  ✓ 成功")
        else:
            print(f"  ✗ 失败: {result.stderr}")

    return created_ids

def show_current_reminders():
    """显示当前提醒列表"""
    print("\n当前提醒列表:")
    result = subprocess.run(['python', 'main.py', 'list'], capture_output=True, text=True, encoding='utf-8')
    print(result.stdout)

def test_notification():
    """测试通知功能"""
    print("\n测试通知功能...")
    result = subprocess.run(['python', 'main.py', 'test'], capture_output=True, text=True, encoding='utf-8')
    print(result.stdout)

def start_daemon_demo():
    """启动守护进程演示"""
    print("\n启动守护进程演示...")
    print("守护进程将运行30秒，请观察通知弹出")
    print("(实际使用时可以让它持续运行)")
    print()

    try:
        # 运行守护进程30秒
        process = subprocess.Popen(['python', 'main.py'], 
                                 stdout=subprocess.PIPE, 
                                 stderr=subprocess.PIPE,
                                 text=True, encoding='utf-8')

        # 等待30秒或用户中断
        try:
            stdout, stderr = process.communicate(timeout=30)
            print("守护进程正常结束")
        except subprocess.TimeoutExpired:
            print("演示时间结束，停止守护进程")
            process.terminate()
            try:
                stdout, stderr = process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                stdout, stderr = process.communicate()

        if stdout:
            print("输出:", stdout)
        if stderr:
            print("错误:", stderr)

    except KeyboardInterrupt:
        print("\n用户中断演示")
        if 'process' in locals():
            process.terminate()

def show_statistics():
    """显示统计信息"""
    print("\n统计信息:")
    result = subprocess.run(['python', 'main.py', 'stats'], capture_output=True, text=True, encoding='utf-8')
    print(result.stdout)

def interactive_demo():
    """交互式演示"""
    print("\n=== 交互式功能演示 ===")

    while True:
        print("\n可用操作:")
        print("1. 创建新提醒")
        print("2. 查看提醒列表")
        print("3. 立即触发提醒")
        print("4. 暂停/恢复提醒")
        print("5. 查看统计信息")
        print("0. 返回主菜单")

        choice = input("\n请选择 (0-5): ").strip()

        if choice == '1':
            title = input("提醒标题: ").strip()
            content = input("提醒内容: ").strip()
            duration = input("倒计时 (如: 5m, 30s): ").strip()

            if title and duration:
                cmd = ['python', 'main.py', 'create', title, '-d', duration]
                if content:
                    cmd.extend(['-c', content])

                result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
                print(result.stdout if result.returncode == 0 else result.stderr)
            else:
                print("标题和倒计时不能为空")

        elif choice == '2':
            show_current_reminders()

        elif choice == '3':
            reminder_id = input("请输入提醒ID (前8位即可): ").strip()
            if reminder_id:
                result = subprocess.run(['python', 'main.py', 'trigger', reminder_id], 
                                      capture_output=True, text=True, encoding='utf-8')
                print(result.stdout if result.returncode == 0 else result.stderr)

        elif choice == '4':
            reminder_id = input("请输入提醒ID: ").strip()
            action = input("操作 (pause/resume): ").strip().lower()

            if reminder_id and action in ['pause', 'resume']:
                result = subprocess.run(['python', 'main.py', action, reminder_id],
                                      capture_output=True, text=True, encoding='utf-8')
                print(result.stdout if result.returncode == 0 else result.stderr)

        elif choice == '5':
            show_statistics()

        elif choice == '0':
            break
        else:
            print("无效选择")

def main():
    """主函数"""
    print("智能提醒器 - 快速开始")
    print("=" * 40)

    # 检查依赖
    if not check_dependencies():
        sys.exit(1)

    # 测试通知
    test_notification()

    # 创建示例提醒
    created_ids = create_sample_reminders()

    # 显示提醒列表
    show_current_reminders()

    while True:
        print("\n下一步操作:")
        print("1. 启动守护进程演示 (观察提醒触发)")
        print("2. 交互式功能演示")
        print("3. 查看统计信息")
        print("4. 重新创建示例提醒")
        print("0. 退出")

        choice = input("\n请选择 (0-4): ").strip()

        if choice == '1':
            start_daemon_demo()
        elif choice == '2':
            interactive_demo()
        elif choice == '3':
            show_statistics()
        elif choice == '4':
            create_sample_reminders()
            show_current_reminders()
        elif choice == '0':
            print("\n感谢使用智能提醒器！")
            print("提示:")
            print("- 运行 'python main.py' 启动后台服务")
            print("- 运行 'python main.py list' 查看所有提醒")
            print("- 运行 'python main.py create --help' 查看创建帮助")
            break
        else:
            print("无效选择，请重新输入")

if __name__ == "__main__":
    main()
