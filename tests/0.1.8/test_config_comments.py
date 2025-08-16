#!/usr/bin/env python3
"""
配置注释完整性测试
验证配置文件的注释和格式是否正确保留
"""

import yaml
from ruamel.yaml import YAML
from pathlib import Path
import tempfile
import shutil

def test_config_comments():
    """测试配置文件注释保留功能"""
    config_path = Path("../../config.yaml")
    
    print("🧪 配置注释完整性测试")
    print("=" * 50)
    
    # 1. 检查原始文件是否有注释
    with open(config_path, 'r', encoding='utf-8') as f:
        original_content = f.read()
    
    comment_count = original_content.count('#')
    print(f"📊 原始文件注释数量: {comment_count}")
    
    # 2. 测试 ruamel.yaml 加载/保存
    yaml_processor = YAML()
    yaml_processor.preserve_quotes = True
    yaml_processor.default_flow_style = False
    yaml_processor.width = 4096
    
    with open(config_path, 'r', encoding='utf-8') as f:
        config_data = yaml_processor.load(f)
    
    # 3. 保存到临时文件
    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as temp_file:
        temp_path = Path(temp_file.name)
        yaml_processor.dump(config_data, temp_file)
    
    # 4. 检查保存后的注释
    with open(temp_path, 'r', encoding='utf-8') as f:
        saved_content = f.read()
    
    saved_comment_count = saved_content.count('#')
    print(f"📊 保存后注释数量: {saved_comment_count}")
    
    # 5. 检查关键配置项
    key_sections = [
        "# 应用基本信息",
        "# 数据库配置", 
        "# 通知系统配置",
        "# 静默时段配置",
        "# 重复规则引擎配置",
        "timezone: 'Asia/Shanghai'",
        "start: '22:00'",
        "end: '07:00'"
    ]
    
    missing_sections = []
    for section in key_sections:
        if section not in saved_content:
            missing_sections.append(section)
    
    # 6. 输出结果
    print(f"✅ 注释保留率: {saved_comment_count/comment_count*100:.1f}%")
    
    if missing_sections:
        print("❌ 缺失的关键配置项:")
        for section in missing_sections:
            print(f"   - {section}")
    else:
        print("✅ 所有关键配置项都已保留")
    
    # 7. 检查时间格式
    if "'22:00'" in saved_content and "'07:00'" in saved_content:
        print("✅ 时间字段格式正确（字符串格式）")
    else:
        print("❌ 时间字段格式异常")
    
    # 8. 检查时区配置
    if "'Asia/Shanghai'" in saved_content:
        print("✅ 时区配置正确")
    else:
        print("❌ 时区配置缺失")
    
    # 清理临时文件
    temp_path.unlink()
    
    print("\n🎯 测试总结:")
    if saved_comment_count >= comment_count * 0.9 and not missing_sections:
        print("🟢 配置注释完整性测试 PASSED")
        return True
    else:
        print("🔴 配置注释完整性测试 FAILED")
        return False

if __name__ == "__main__":
    test_config_comments()
