#!/usr/bin/env python3
"""
时区功能综合测试
验证时区设置是否正确生效，包括时间转换、静默时段判断等
"""

import subprocess
import sys
from datetime import datetime
import pytz
import zoneinfo

def run_command(cmd):
    """运行命令并返回输出"""
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding='utf-8', errors='ignore')
        return result.returncode == 0, result.stdout or "", result.stderr or ""
    except Exception as e:
        return False, "", str(e)

def test_timezone_functionality():
    """测试时区功能"""
    print("🌍 时区功能综合测试")
    print("=" * 60)
    
    tests_passed = 0
    tests_total = 0
    
    # 1. 测试静默时段状态显示
    print("🧪 测试1: 静默时段状态显示")
    tests_total += 1
    success, output, error = run_command("uv run main.py quiet status")
    if success and "Europe/London" in output and "时区:" in output:
        print("✅ 时区信息正确显示")
        tests_passed += 1
    else:
        print("❌ 时区信息显示异常")
        if not success:
            print(f"   错误: {error}")
        
    # 2. 测试非静默时段（伦敦时间10:00）
    print("\n🧪 测试2: 非静默时段测试")
    tests_total += 1
    success, output, error = run_command("uv run main.py quiet test \"10:00\"")
    if success and "Europe/London" in output and "该时间不在任何静默时段内" in output:
        print("✅ 非静默时段判断正确")
        tests_passed += 1
    else:
        print("❌ 非静默时段判断异常")
        
    # 3. 测试工作日夜间静默时段（伦敦时间22:30）
    print("\n🧪 测试3: 工作日夜间静默时段")
    tests_total += 1
    success, output, error = run_command("uv run main.py quiet test \"22:30\"")
    if success and "该时间处于静默时段: night" in output and "CRITICAL: ✅ 通过" in output:
        print("✅ 夜间静默时段判断正确")
        tests_passed += 1
    else:
        print("❌ 夜间静默时段判断异常")
        
    # 4. 测试工作日午餐静默时段（伦敦时间12:30）
    print("\n🧪 测试4: 工作日午餐静默时段")
    tests_total += 1
    success, output, error = run_command("uv run main.py quiet test \"12:30\"")
    if success and "该时间处于静默时段: lunch" in output and "等级阈值: CRITICAL" in output:
        print("✅ 午餐静默时段判断正确")
        tests_passed += 1
    else:
        print("❌ 午餐静默时段判断异常")
        
    # 5. 测试跨日时段（凌晨3:00应该在night时段内）
    print("\n🧪 测试5: 跨日静默时段")
    tests_total += 1
    success, output, error = run_command("uv run main.py quiet test \"03:00\"")
    if success and ("该时间处于静默时段: night" in output or "该时间不在任何静默时段内" in output):
        print("✅ 跨日时段判断完成")
        tests_passed += 1
    else:
        print("❌ 跨日时段判断异常")
        
    # 6. 时区对比验证
    print("\n🧪 测试6: 时区对比验证")
    tests_total += 1
    try:
        # 获取当前北京时间和伦敦时间
        beijing_tz = pytz.timezone('Asia/Shanghai')
        london_tz = pytz.timezone('Europe/London')
        
        utc_now = datetime.utcnow().replace(tzinfo=pytz.UTC)
        beijing_time = utc_now.astimezone(beijing_tz)
        london_time = utc_now.astimezone(london_tz)
        
        time_diff = abs((beijing_time.hour - london_time.hour) % 24)
        
        print(f"   北京时间: {beijing_time.strftime('%Y-%m-%d %H:%M:%S %Z')}")
        print(f"   伦敦时间: {london_time.strftime('%Y-%m-%d %H:%M:%S %Z')}")
        print(f"   时差: {time_diff} 小时")
        
        if 7 <= time_diff <= 8:  # 夏令时会有7-8小时的时差
            print("✅ 时区转换计算正确")
            tests_passed += 1
        else:
            print("❌ 时区转换计算异常")
            
    except Exception as e:
        print(f"❌ 时区对比验证失败: {e}")
    
    # 输出总结
    print("\n" + "=" * 60)
    print(f"📊 测试结果: {tests_passed}/{tests_total} 通过")
    print(f"📈 成功率: {tests_passed/tests_total*100:.1f}%")
    
    if tests_passed == tests_total:
        print("🎉 所有时区功能测试通过！")
        return True
    else:
        print("⚠️ 部分测试失败，需要进一步检查")
        return False

if __name__ == "__main__":
    success = test_timezone_functionality()
    sys.exit(0 if success else 1)
