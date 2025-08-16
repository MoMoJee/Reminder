#!/usr/bin/env python3
"""
快速Python代码统计 - 简化版本
仅显示核心统计数据，用于快速了解项目规模
"""

import os
from pathlib import Path
from typing import Dict

def quick_count(project_path: str = ".") -> None:
    """快速统计Python代码行数"""
    
    project_root = Path(project_path)
    
    # 排除目录
    exclude_dirs = {
        '__pycache__', '.git', 'venv', '.venv', 'env', '.env', 
        'site-packages', 'build', 'dist', '.pytest_cache', 
        '.idea', '.vscode', 'node_modules'
    }
    
    # 统计变量
    stats = {
        'total_files': 0,
        'total_lines': 0,
        'code_lines': 0,
        'comment_lines': 0,
        'blank_lines': 0,
        'core_files': 0,
        'core_lines': 0,
        'test_files': 0,
        'test_lines': 0
    }
    
    def is_excluded_dir(dir_path: Path) -> bool:
        return dir_path.name.lower() in exclude_dirs
    
    def count_file_lines(file_path: Path) -> Dict:
        """统计单个文件的行数"""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()
        except:
            return {'total': 0, 'code': 0, 'comment': 0, 'blank': 0}
        
        total = len(lines)
        code = 0
        comment = 0
        blank = 0
        
        for line in lines:
            stripped = line.strip()
            if not stripped:
                blank += 1
            elif stripped.startswith('#'):
                comment += 1
            else:
                code += 1
        
        return {'total': total, 'code': code, 'comment': comment, 'blank': blank}
    
    def is_core_file(file_path: Path) -> bool:
        """判断是否为核心文件"""
        relative_path = file_path.relative_to(project_root)
        path_str = str(relative_path).lower()
        
        # 核心包目录或主要文件
        if (relative_path.parts[0] == 'reminder' or 
            file_path.name in ['main.py', 'logger.py', 'config_check.py']):
            return True
        return False
    
    def is_test_file(file_path: Path) -> bool:
        """判断是否为测试文件"""
        path_str = str(file_path).lower()
        return 'test' in path_str
    
    print(f"🔍 快速扫描: {project_root.absolute()}")
    
    # 扫描所有Python文件
    for root, dirs, files in os.walk(project_root):
        root_path = Path(root)
        
        # 过滤排除目录
        dirs[:] = [d for d in dirs if not is_excluded_dir(root_path / d)]
        
        for file in files:
            if not file.endswith('.py'):
                continue
                
            file_path = root_path / file
            file_stats = count_file_lines(file_path)
            
            if file_stats['total'] == 0:
                continue
            
            # 更新总体统计
            stats['total_files'] += 1
            stats['total_lines'] += file_stats['total']
            stats['code_lines'] += file_stats['code']
            stats['comment_lines'] += file_stats['comment']
            stats['blank_lines'] += file_stats['blank']
            
            # 分类统计
            if is_core_file(file_path):
                stats['core_files'] += 1
                stats['core_lines'] += file_stats['code']
            elif is_test_file(file_path):
                stats['test_files'] += 1
                stats['test_lines'] += file_stats['code']
    
    # 打印结果
    print("\n" + "="*50)
    print("📊 快速统计结果")
    print("="*50)
    print(f"📄 总文件数: {stats['total_files']}")
    print(f"📏 总行数: {stats['total_lines']:,}")
    print(f"💻 代码行数: {stats['code_lines']:,}")
    print(f"📝 注释行数: {stats['comment_lines']:,}")
    print(f"🔳 空白行数: {stats['blank_lines']:,}")
    
    if stats['total_lines'] > 0:
        code_pct = (stats['code_lines'] / stats['total_lines']) * 100
        print(f"📈 代码占比: {code_pct:.1f}%")
    
    print("\n" + "-"*50)
    print("🎯 核心代码统计")
    print("-"*50)
    print(f"🏗️ 核心文件数: {stats['core_files']}")
    print(f"💻 核心代码行: {stats['core_lines']:,}")
    print(f"🧪 测试文件数: {stats['test_files']}")
    print(f"🧪 测试代码行: {stats['test_lines']:,}")
    
    if stats['core_lines'] > 0:
        test_ratio = stats['test_lines'] / stats['core_lines']
        print(f"📊 测试覆盖比: {test_ratio:.2f} (测试行/核心行)")
        
        if test_ratio >= 1.0:
            print("✅ 测试覆盖充分 (>=100%)")
        elif test_ratio >= 0.5:
            print("⚠️ 测试覆盖一般 (50-100%)")
        else:
            print("❌ 测试覆盖不足 (<50%)")
    
    print("\n✅ 快速统计完成!")


if __name__ == "__main__":
    import sys
    
    # 支持命令行参数
    if len(sys.argv) > 1:
        project_path = sys.argv[1]
    else:
        project_path = ".."
    
    quick_count(project_path)
