"""
智能提醒器完整使用演示
包含所有功能的实际使用场景
"""

import os
import time
import subprocess
from datetime import datetime, timedelta

def demo_scenario_1_work_reminders():
    """场景1: 工作日提醒设置"""
    print("=== 场景1: 工作日提醒设置 ===")

    # 创建工作相关提醒
    commands = [
        # 会议提醒
        ['python', 'main.py', 'create', '团队晨会', 
         '-t', '2024-12-16 09:00:00', 
         '-c', '每周一团队晨会，讨论本周计划', 
         '-p', 'high', 
         '--tags', '工作,会议'],

        # 午休提醒
        ['python', 'main.py', 'create', '午休时间', 
         '-t', '2024-12-16 12:00:00', 
         '-c', '该吃午饭和休息了', 
         '-p', 'normal'],

        # 下班前提醒
        ['python', 'main.py', 'create', '工作总结', 
         '-t', '2024-12-16 17:30:00', 
         '-c', '整理今天的工作，准备下班', 
         '-p', 'normal', 
         '--tags', '工作,总结'],
    ]

    for cmd in commands:
        print(f"执行: {' '.join(cmd[2:])}")
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            print("✓ 创建成功")
        else:
            print(f"✗ 创建失败: {result.stderr}")
        print()

def demo_scenario_2_health_reminders():
    """场景2: 健康提醒设置"""
    print("=== 场景2: 健康提醒设置 ===")

    commands = [
        # 喝水提醒 - 倒计时
        ['python', 'main.py', 'create', '喝水提醒', 
         '-d', '30m', 
         '-c', '该喝水了，保持身体水分', 
         '-p', 'low', 
         '--tags', '健康'],

        # 眼睛休息 - 倒计时
        ['python', 'main.py', 'create', '眼睛休息', 
         '-d', '25m', 
         '-c', '看远处放松眼睛，遵循20-20-20原则', 
         '-p', 'normal', 
         '--tags', '健康,眼睛'],

        # 站立活动
        ['python', 'main.py', 'create', '站立活动', 
         '-d', '1h', 
         '-c', '站起来活动活动，避免久坐', 
         '-p', 'normal', 
         '--tags', '健康,运动'],
    ]

    for cmd in commands:
        print(f"执行: {' '.join(cmd[2:])}")
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            print("✓ 创建成功")
        else:
            print(f"✗ 创建失败: {result.stderr}")
        print()

def demo_scenario_3_study_reminders():
    """场景3: 学习计划提醒"""
    print("=== 场景3: 学习计划提醒 ===")

    commands = [
        # 番茄工作法
        ['python', 'main.py', 'create', '番茄工作法 - 学习时间', 
         '-d', '25m', 
         '-c', '25分钟专注学习时间结束，休息5分钟', 
         '-p', 'high', 
         '--tags', '学习,番茄工作法'],

        # 复习提醒
        ['python', 'main.py', 'create', '每日复习', 
         '-t', '2024-12-16 20:00:00', 
         '-c', '回顾今天学习的内容', 
         '-p', 'normal', 
         '--tags', '学习,复习'],
    ]

    for cmd in commands:
        print(f"执行: {' '.join(cmd[2:])}")
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            print("✓ 创建成功")
        else:
            print(f"✗ 创建失败: {result.stderr}")
        print()

def demo_management_operations():
    """演示管理操作"""
    print("=== 提醒管理操作演示 ===")

    # 查看所有提醒
    print("1. 查看所有活跃提醒:")
    result = subprocess.run(['python', 'main.py', 'list'], capture_output=True, text=True)
    print(result.stdout)

    # 查看统计信息
    print("2. 查看统计信息:")
    result = subprocess.run(['python', 'main.py', 'stats'], capture_output=True, text=True)
    print(result.stdout)

    # 测试通知
    print("3. 测试通知功能:")
    result = subprocess.run(['python', 'main.py', 'test'], capture_output=True, text=True)
    print(result.stdout)

def demo_live_testing():
    """现场测试演示"""
    print("=== 现场测试演示 ===")

    # 创建一个5秒后的测试提醒
    future_time = datetime.now() + timedelta(seconds=5)
    time_str = future_time.strftime('%Y-%m-%d %H:%M:%S')

    print(f"创建一个5秒后({time_str})的测试提醒...")
    cmd = ['python', 'main.py', 'create', '测试提醒', 
           '-t', time_str, 
           '-c', '这是一个测试通知，验证系统是否正常工作', 
           '-p', 'high']

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        print("✓ 测试提醒创建成功")
        reminder_id = result.stdout.split(':')[1].strip().split('\n')[0]
        print(f"提醒ID: {reminder_id}")

        # 启动守护进程（后台模式）
        print("\n启动守护进程处理提醒...")
        print("请注意观察5秒后的通知弹出")
        print("按Ctrl+C可以停止守护进程\n")

        try:
            # 启动守护进程
            subprocess.run(['python', 'main.py'], timeout=10)
        except subprocess.TimeoutExpired:
            print("演示完成")
        except KeyboardInterrupt:
            print("用户停止演示")
    else:
        print(f"✗ 创建失败: {result.stderr}")

def demo_countdown_and_reset():
    """倒计时和重置演示"""
    print("=== 倒计时和重置演示 ===")

    # 创建倒计时提醒
    print("1. 创建10秒倒计时提醒...")
    cmd = ['python', 'main.py', 'create', '倒计时测试', 
           '-d', '10s', 
           '-c', '10秒倒计时结束', 
           '-p', 'normal']

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        reminder_id = result.stdout.split(':')[1].strip().split('\n')[0]
        print(f"✓ 创建成功，ID: {reminder_id}")

        # 等待5秒
        print("等待5秒...")
        time.sleep(5)

        # 重置倒计时
        print("2. 重置倒计时...")
        reset_cmd = ['python', 'main.py', 'reset', reminder_id]
        result = subprocess.run(reset_cmd, capture_output=True, text=True)
        print(result.stdout)

        # 暂停提醒
        print("3. 暂停提醒...")
        pause_cmd = ['python', 'main.py', 'pause', reminder_id]
        result = subprocess.run(pause_cmd, capture_output=True, text=True)
        print(result.stdout)

        # 查看状态
        print("4. 查看提醒详情...")
        show_cmd = ['python', 'main.py', 'show', reminder_id]
        result = subprocess.run(show_cmd, capture_output=True, text=True)
        print(result.stdout)

        # 恢复提醒
        print("5. 恢复提醒...")
        resume_cmd = ['python', 'main.py', 'resume', reminder_id]
        result = subprocess.run(resume_cmd, capture_output=True, text=True)
        print(result.stdout)

        # 立即触发
        print("6. 立即触发提醒...")
        trigger_cmd = ['python', 'main.py', 'trigger', reminder_id]
        result = subprocess.run(trigger_cmd, capture_output=True, text=True)
        print(result.stdout)
    else:
        print(f"✗ 创建失败: {result.stderr}")

def main():
    """主函数"""
    print("智能提醒器完整使用演示")
    print("=" * 50)
    print()

    while True:
        print("请选择演示场景:")
        print("1. 工作日提醒设置")
        print("2. 健康提醒设置") 
        print("3. 学习计划提醒")
        print("4. 提醒管理操作")
        print("5. 现场测试演示")
        print("6. 倒计时和重置演示")
        print("0. 退出")
        print()

        choice = input("请输入选择 (0-6): ").strip()

        if choice == '1':
            demo_scenario_1_work_reminders()
        elif choice == '2':
            demo_scenario_2_health_reminders()
        elif choice == '3':
            demo_scenario_3_study_reminders()
        elif choice == '4':
            demo_management_operations()
        elif choice == '5':
            demo_live_testing()
        elif choice == '6':
            demo_countdown_and_reset()
        elif choice == '0':
            print("演示结束，再见！")
            break
        else:
            print("无效选择，请重新输入")

        input("\n按回车继续...")
        print("\n" + "="*50 + "\n")

if __name__ == "__main__":
    main()
