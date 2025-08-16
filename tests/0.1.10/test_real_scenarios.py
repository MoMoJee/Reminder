#!/usr/bin/env python3
"""
测试实际应用场景 - 模拟离线新增、队列恢复、手动触发
"""

def test_real_scenarios():
    """测试真实场景"""
    print("🧪 测试实际应用场景")
    print("=" * 50)
    
    print("\n步骤说明:")
    print("1. 先运行守护进程: python main.py daemon")
    print("2. 在另一个终端创建提醒，观察状态标签")
    print("3. 测试不同场景")
    
    print("\n测试命令:")
    
    print("\n📝 场景1: 普通新增（守护进程运行中）")
    print("python main.py create \"正常测试\" -c \"守护进程运行时创建\" -t \"2025-08-16 22:10:00\" -p normal")
    
    print("\n🔇 场景2: 创建DEBUG级别通知（会被过滤到队列）")  
    print("python main.py create \"调试测试\" -c \"这是debug级别通知\" -t \"2025-08-16 22:05:00\" -p debug")
    
    print("\n🎯 场景3: 立即触发现有提醒")
    print("python main.py list  # 找到提醒ID")
    print("python main.py trigger <提醒ID>")
    
    print("\n🔧 场景4: 切换过滤级别让队列恢复")
    print("python main.py filter level debug  # 允许debug通知")
    
    print("\n⚡ 场景5: 停止守护进程后创建提醒")
    print("# 首先停止守护进程: Ctrl+C 或 python main.py stop")
    print("python main.py create \"离线测试\" -c \"守护进程停止时创建\" -t \"2025-08-16 22:15:00\" -p high")
    print("# 然后重启守护进程，观察通知")
    
    print("\n💡 观察要点:")
    print("- 正常创建的提醒应该没有状态标签")
    print("- 队列恢复的通知应该显示 [队列恢复]") 
    print("- 手动触发的通知应该显示正确的原始时间")
    print("- 离线创建的通知应该显示 [离线新增]")
    
    print("\n🔍 检查方法:")
    print("观察Windows通知弹窗的标题部分，查看:")
    print("1. 时间是否显示正确（原始设定时间）")
    print("2. 状态标签是否准确")
    print("3. 图标是否对应优先级")

if __name__ == "__main__":
    test_real_scenarios()
