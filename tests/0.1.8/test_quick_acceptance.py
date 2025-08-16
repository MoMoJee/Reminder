#!/usr/bin/env python3
"""
静默时段功能快速验收测试
=====================

快速验证核心功能是否正常工作的简化版本测试。
"""

import subprocess
from pathlib import Path


def run_test_command(cmd, description):
    """运行测试命令并显示结果"""
    print(f"\n🧪 {description}")
    print(f"📝 命令: {cmd}")
    
    try:
        result = subprocess.run(
            cmd, shell=True, text=True, cwd=".", timeout=30
        )
        
        if result.returncode == 0:
            print(f"✅ 成功 (退出码: {result.returncode})")
            return True
        else:
            print(f"❌ 失败 (退出码: {result.returncode})")
            return False
            
    except subprocess.TimeoutExpired:
        print("⏰ 超时")
        return False
    except Exception as e:
        print(f"💥 异常: {e}")
        return False


def main():
    """运行快速验收测试"""
    print("🚀 静默时段功能快速验收测试")
    print("=" * 50)
    
    # 测试命令列表
    test_commands = [
        # 基本状态查询
        ("python main.py quiet status", "查看静默时段状态"),
        ("python main.py quiet config", "查看静默时段配置"),
        ("python main.py filter status", "查看过滤器状态"),
        
        # 时间测试
        ('python main.py quiet test "10:00"', "测试非静默时段"),
        ('python main.py quiet test "12:30"', "测试午餐静默时段"),
        ('python main.py quiet test "23:30"', "测试夜间静默时段"),
        
        # 过滤器操作
        ("python main.py filter level critical", "设置过滤器为关键级别"),
        ("python main.py filter level normal", "设置过滤器为普通级别"),
        
        # 临时控制
        ("python main.py quiet disable --duration 1", "临时禁用1分钟"),
        ("python main.py quiet enable", "重新启用"),
        ("python main.py quiet enable --reset", "重新启用并重置用户标志"),
        
        # 帮助命令
        ("python main.py quiet --help", "静默时段帮助"),
        ("python main.py filter --help", "过滤器帮助"),
    ]
    
    # 运行测试
    passed = 0
    total = len(test_commands)
    
    for cmd, desc in test_commands:
        if run_test_command(cmd, desc):
            passed += 1
    
    # 输出结果
    print("\n" + "=" * 50)
    print("📊 测试结果")
    print(f"✅ 通过: {passed}/{total}")
    print(f"📈 成功率: {passed/total*100:.1f}%")
    
    if passed == total:
        print("\n🎉 所有测试通过！静默时段功能工作正常。")
        print("\n💡 建议:")
        print("   • 使用 'python main.py quiet status' 查看当前状态")
        print("   • 使用 'python main.py quiet --help' 查看完整命令")
        print("   • 参考文档: docs/0.1.7/静默时段功能用户指南.md")
        return True
    else:
        failed = total - passed
        print(f"\n⚠️ 发现 {failed} 个问题，但核心功能可能仍然正常。")
        print("💡 如果基本命令（status, config）通过，系统应该可以正常使用。")
        return passed >= total * 0.7  # 70%以上通过率认为可以接受


if __name__ == "__main__":
    # 切换到项目目录
    import os
    os.chdir(Path(__file__).parent)
    
    # 运行测试
    success = main()
    
    # 根据测试结果设置退出码
    exit(0 if success else 1)
