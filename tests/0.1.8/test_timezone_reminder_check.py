#!/usr/bin/env python3
"""
时区静默时段检查功能验证测试
验证创建提醒时的静默时段检查是否使用正确的时区
"""

import subprocess
import sys
from datetime import datetime
import uuid

def run_command(cmd):
    """运行命令并返回输出"""
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding='utf-8', errors='ignore')
        return result.returncode == 0, result.stdout or "", result.stderr or ""
    except Exception as e:
        return False, "", str(e)

def test_timezone_reminder_check():
    """测试创建提醒时的时区静默时段检查"""
    print("🧪 时区静默时段检查功能验证")
    print("=" * 60)
    
    tests_passed = 0
    tests_total = 0
    
    # 测试用例：中国标准时间 -> 伦敦时间 -> 静默时段判断
    test_cases = [
        {
            "name": "午餐时段内",
            "cst_time": "2025-08-15 19:15",  # CST 19:15 -> London 12:15 (lunch时段)
            "expected_london": "12:15",
            "expected_quiet": True,
            "expected_period": "lunch"
        },
        {
            "name": "午餐时段边界",
            "cst_time": "2025-08-15 20:30",  # CST 20:30 -> London 13:30 (lunch边界)
            "expected_london": "13:30", 
            "expected_quiet": True,
            "expected_period": "lunch"
        },
        {
            "name": "非静默时段",
            "cst_time": "2025-08-15 21:00",  # CST 21:00 -> London 14:00 (正常时段)
            "expected_london": "14:00",
            "expected_quiet": False,
            "expected_period": None
        },
        {
            "name": "夜间静默时段",
            "cst_time": "2025-08-15 05:00",  # CST 05:00 -> London 22:00 (night时段)
            "expected_london": "22:00",
            "expected_quiet": True,
            "expected_period": "night"
        }
    ]
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n🧪 测试{i}: {test_case['name']}")
        tests_total += 1
        
        # 生成唯一的提醒标题
        reminder_title = f"测试_{uuid.uuid4().hex[:8]}"
        
        # 创建提醒
        cmd = f'uv run main.py create "{reminder_title}" --time "{test_case["cst_time"]}" --priority normal'
        success, output, error = run_command(cmd)
        
        if not success:
            print(f"   ❌ 命令执行失败: {error}")
            continue
            
        # 检查输出
        passed = True
        
        # 检查时区显示
        if "(Europe/London)" not in output:
            print(f"   ❌ 缺少时区信息显示")
            passed = False
        
        # 检查伦敦时间
        if test_case["expected_london"] not in output:
            print(f"   ❌ 伦敦时间不正确，期望: {test_case['expected_london']}")
            passed = False
            
        # 检查静默时段判断
        if test_case["expected_quiet"]:
            if "静默时段提醒" not in output:
                print(f"   ❌ 应该检测到静默时段但没有")
                passed = False
            elif test_case["expected_period"] and f"静默时段: {test_case['expected_period']}" not in output:
                print(f"   ❌ 静默时段类型不正确，期望: {test_case['expected_period']}")
                passed = False
        else:
            if "该提醒不在静默时段内" not in output:
                print(f"   ❌ 应该不在静默时段但检测错误")
                passed = False
                
        if passed:
            print(f"   ✅ 测试通过")
            tests_passed += 1
        else:
            print(f"   ❌ 测试失败")
            print(f"   输出: {output[:200]}...")
    
    # 输出总结
    print("\n" + "=" * 60)
    print(f"📊 测试结果: {tests_passed}/{tests_total} 通过")
    print(f"📈 成功率: {tests_passed/tests_total*100:.1f}%")
    
    if tests_passed == tests_total:
        print("🎉 所有时区静默时段检查测试通过！")
        print("✅ 创建提醒时的时区处理功能正常工作")
        return True
    else:
        print("⚠️ 部分测试失败，需要进一步检查")
        return False

if __name__ == "__main__":
    success = test_timezone_reminder_check()
    sys.exit(0 if success else 1)
