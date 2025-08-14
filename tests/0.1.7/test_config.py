#!/usr/bin/env python3
"""
测试配置文件是否正确
"""

import yaml
import sys

def test_config():
    try:
        with open('../../config.yaml', 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        print('✅ 配置文件语法正确')
        print(f'加载的配置节：{list(config.keys())}')
        print(f'静默时段启用状态：{config.get("quiet_hours", {}).get("enabled")}')
        print(f'日志级别：{config.get("logging", {}).get("level")}')
        
        # 测试静默时段配置结构
        quiet_hours = config.get("quiet_hours", {})
        if quiet_hours.get("enabled"):
            weekdays = quiet_hours.get("weekdays", {})
            weekends = quiet_hours.get("weekends", {})
            print(f'工作日静默时段：{list(weekdays.keys())}')
            print(f'周末静默时段：{list(weekends.keys())}')
        
        return True
        
    except Exception as e:
        print(f'❌ 配置文件错误：{e}')
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_config()
    sys.exit(0 if success else 1)
