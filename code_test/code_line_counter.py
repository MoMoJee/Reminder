#!/usr/bin/env python3
"""
Python代码行数统计工具
统计项目中的Python代码行数，自动排除库代码和缓存文件
"""

import os
import sys
from pathlib import Path
from typing import Dict, List, Tuple, Set, Optional
import re

class CodeLineCounter:
    """Python代码行数统计器"""
    
    def __init__(self, project_root: Optional[str] = None):
        """
        初始化统计器
        
        Args:
            project_root: 项目根目录，默认为当前目录
        """
        self.project_root = Path(project_root or os.getcwd())
        
        # 需要排除的目录（库代码、缓存等）
        self.exclude_dirs = {
            '__pycache__',
            '.git', 
            '.svn',
            '.hg',
            'node_modules',
            'venv',
            '.venv',
            'env',
            '.env',
            'site-packages',
            'lib',
            'build',
            'dist',
            '.pytest_cache',
            '.mypy_cache',
            '.idea',
            '.vscode',
            'htmlcov',
            'coverage',
        }
        
        # 需要排除的文件模式
        self.exclude_file_patterns = {
            '*.pyc',
            '*.pyo', 
            '*.pyd',
            '__pycache__',
            '.DS_Store',
            'Thumbs.db',
        }
        
        # 统计结果
        self.stats = {
            'total_files': 0,
            'total_lines': 0,
            'code_lines': 0,
            'comment_lines': 0,
            'blank_lines': 0,
            'files_by_category': {},
            'detailed_files': []
        }
    
    def is_excluded_dir(self, dir_path: Path) -> bool:
        """检查目录是否应该被排除"""
        dir_name = dir_path.name.lower()
        return dir_name in self.exclude_dirs
    
    def is_excluded_file(self, file_path: Path) -> bool:
        """检查文件是否应该被排除"""
        file_name = file_path.name.lower()
        
        # 检查文件扩展名
        if not file_name.endswith('.py'):
            return True
            
        # 检查排除模式
        for pattern in self.exclude_file_patterns:
            if file_name.endswith(pattern.replace('*', '')):
                return True
                
        return False
    
    def classify_file(self, file_path: Path) -> str:
        """对文件进行分类"""
        relative_path = file_path.relative_to(self.project_root)
        path_parts = relative_path.parts
        
        # 根据路径分类
        if 'test' in str(relative_path).lower() or path_parts[0].startswith('test'):
            return 'tests'
        elif 'example' in str(relative_path).lower():
            return 'examples'
        elif 'doc' in str(relative_path).lower():
            return 'docs'
        elif path_parts[0] == 'reminder':  # 主要的包目录
            return 'core'
        elif file_path.name in ['main.py', 'logger.py', 'config_check.py']:
            return 'main'
        else:
            return 'others'
    
    def analyze_file(self, file_path: Path) -> Dict:
        """分析单个Python文件"""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
        except Exception as e:
            print(f"警告: 无法读取文件 {file_path}: {e}")
            return {
                'total_lines': 0,
                'code_lines': 0, 
                'comment_lines': 0,
                'blank_lines': 0,
                'error': str(e)
            }
        
        lines = content.split('\n')
        total_lines = len(lines)
        code_lines = 0
        comment_lines = 0
        blank_lines = 0
        
        in_multiline_string = False
        multiline_quote: Optional[str] = None
        
        for line in lines:
            stripped = line.strip()
            
            if not stripped:
                blank_lines += 1
                continue
            
            # 处理多行字符串
            if in_multiline_string and multiline_quote:
                if multiline_quote in line:
                    # 可能结束多行字符串
                    quote_count = line.count(multiline_quote)
                    if quote_count % 2 == 1:  # 奇数个引号，结束多行字符串
                        in_multiline_string = False
                        multiline_quote = None
                # 多行字符串内的行暂时按注释计算（文档字符串）
                comment_lines += 1
                continue
            
            # 检查是否开始多行字符串
            for quote in ['"""', "'''"]:
                if quote in stripped:
                    quote_count = stripped.count(quote)
                    if quote_count % 2 == 1:  # 奇数个引号，开始多行字符串
                        in_multiline_string = True
                        multiline_quote = quote
                        break
            
            if in_multiline_string:
                comment_lines += 1
                continue
            
            # 检查单行注释
            if stripped.startswith('#'):
                comment_lines += 1
            else:
                # 这是代码行（可能包含行尾注释）
                code_lines += 1
        
        return {
            'total_lines': total_lines,
            'code_lines': code_lines,
            'comment_lines': comment_lines, 
            'blank_lines': blank_lines
        }
    
    def scan_directory(self, directory: Optional[Path] = None) -> None:
        """扫描目录中的所有Python文件"""
        if directory is None:
            directory = self.project_root
            
        print(f"🔍 扫描目录: {directory}")
        
        for root, dirs, files in os.walk(directory):
            root_path = Path(root)
            
            # 过滤排除的目录
            dirs[:] = [d for d in dirs if not self.is_excluded_dir(root_path / d)]
            
            for file in files:
                file_path = root_path / file
                
                if self.is_excluded_file(file_path):
                    continue
                
                # 分析文件
                file_stats = self.analyze_file(file_path)
                
                if 'error' in file_stats:
                    continue
                
                # 分类文件
                category = self.classify_file(file_path)
                
                # 更新统计
                self.stats['total_files'] += 1
                self.stats['total_lines'] += file_stats['total_lines']
                self.stats['code_lines'] += file_stats['code_lines']
                self.stats['comment_lines'] += file_stats['comment_lines']
                self.stats['blank_lines'] += file_stats['blank_lines']
                
                # 按分类统计
                if category not in self.stats['files_by_category']:
                    self.stats['files_by_category'][category] = {
                        'files': 0,
                        'total_lines': 0,
                        'code_lines': 0,
                        'comment_lines': 0,
                        'blank_lines': 0
                    }
                
                cat_stats = self.stats['files_by_category'][category]
                cat_stats['files'] += 1
                cat_stats['total_lines'] += file_stats['total_lines']
                cat_stats['code_lines'] += file_stats['code_lines']
                cat_stats['comment_lines'] += file_stats['comment_lines']
                cat_stats['blank_lines'] += file_stats['blank_lines']
                
                # 保存详细信息
                relative_path = file_path.relative_to(self.project_root)
                self.stats['detailed_files'].append({
                    'path': str(relative_path),
                    'category': category,
                    **file_stats
                })
    
    def print_summary(self) -> None:
        """打印统计摘要"""
        print("\n" + "="*60)
        print("📊 Python代码统计结果")
        print("="*60)
        
        print(f"📁 项目路径: {self.project_root}")
        print(f"📄 Python文件总数: {self.stats['total_files']}")
        print(f"📏 总行数: {self.stats['total_lines']:,}")
        print(f"💻 代码行数: {self.stats['code_lines']:,}")
        print(f"📝 注释行数: {self.stats['comment_lines']:,}")
        print(f"🔳 空白行数: {self.stats['blank_lines']:,}")
        
        if self.stats['total_lines'] > 0:
            code_percentage = (self.stats['code_lines'] / self.stats['total_lines']) * 100
            comment_percentage = (self.stats['comment_lines'] / self.stats['total_lines']) * 100
            blank_percentage = (self.stats['blank_lines'] / self.stats['total_lines']) * 100
            print(f"📈 代码行占比: {code_percentage:.1f}%")
            print(f"📈 注释行占比: {comment_percentage:.1f}%")
            print(f"📈 空白行占比: {blank_percentage:.1f}%")
        
        # 计算代码质量指标
        if self.stats['code_lines'] > 0:
            comment_ratio = self.stats['comment_lines'] / self.stats['code_lines']
            print(f"📝 注释覆盖率: {comment_ratio:.2f} (注释行/代码行)")
            
            if comment_ratio >= 0.2:
                print("✅ 注释覆盖率良好 (>=20%)")
            elif comment_ratio >= 0.1:
                print("⚠️ 注释覆盖率一般 (10-20%)")
            else:
                print("❌ 注释覆盖率偏低 (<10%)")
    
    def print_category_breakdown(self) -> None:
        """打印分类统计"""
        if not self.stats['files_by_category']:
            return
            
        print("\n" + "-"*60)
        print("📂 按分类统计")
        print("-"*60)
        
        # 定义分类显示名称
        category_names = {
            'core': '核心功能',
            'main': '主程序',
            'tests': '测试代码',
            'examples': '示例代码',
            'docs': '文档代码',
            'others': '其他代码'
        }
        
        # 按代码行数排序
        sorted_categories = sorted(
            self.stats['files_by_category'].items(),
            key=lambda x: x[1]['code_lines'],
            reverse=True
        )
        
        for category, stats in sorted_categories:
            display_name = category_names.get(category, category)
            print(f"\n📦 {display_name} ({category})")
            print(f"   文件数: {stats['files']}")
            print(f"   总行数: {stats['total_lines']:,}")
            print(f"   代码行: {stats['code_lines']:,}")
            print(f"   注释行: {stats['comment_lines']:,}")
            print(f"   空白行: {stats['blank_lines']:,}")
    
    def print_top_files(self, top_n: int = 10) -> None:
        """打印代码行数最多的文件"""
        if not self.stats['detailed_files']:
            return
            
        print(f"\n" + "-"*60)
        print(f"🏆 代码行数最多的 {top_n} 个文件")
        print("-"*60)
        
        # 按代码行数排序
        sorted_files = sorted(
            self.stats['detailed_files'],
            key=lambda x: x['code_lines'],
            reverse=True
        )
        
        for i, file_info in enumerate(sorted_files[:top_n], 1):
            print(f"{i:2d}. {file_info['path']}")
            print(f"     类别: {file_info['category']}")
            print(f"     代码行: {file_info['code_lines']:,}")
            print(f"     总行数: {file_info['total_lines']:,}")
    
    def save_detailed_report(self, output_file: str = 'code_stats_report.txt') -> None:
        """保存详细报告到文件"""
        output_path = self.project_root / output_file
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("Python代码统计详细报告\n")
            f.write("="*60 + "\n\n")
            
            f.write(f"项目路径: {self.project_root}\n")
            f.write(f"统计时间: {self._get_current_time()}\n\n")
            
            # 总体统计
            f.write("总体统计:\n")
            f.write(f"  Python文件总数: {self.stats['total_files']}\n")
            f.write(f"  总行数: {self.stats['total_lines']:,}\n")
            f.write(f"  代码行数: {self.stats['code_lines']:,}\n")
            f.write(f"  注释行数: {self.stats['comment_lines']:,}\n")
            f.write(f"  空白行数: {self.stats['blank_lines']:,}\n\n")
            
            # 分类统计
            f.write("分类统计:\n")
            for category, stats in self.stats['files_by_category'].items():
                f.write(f"  {category}:\n")
                f.write(f"    文件数: {stats['files']}\n")
                f.write(f"    代码行: {stats['code_lines']:,}\n")
                f.write(f"    总行数: {stats['total_lines']:,}\n\n")
            
            # 详细文件列表
            f.write("详细文件列表:\n")
            f.write("-"*60 + "\n")
            
            sorted_files = sorted(
                self.stats['detailed_files'],
                key=lambda x: x['code_lines'],
                reverse=True
            )
            
            for file_info in sorted_files:
                f.write(f"文件: {file_info['path']}\n")
                f.write(f"  类别: {file_info['category']}\n")
                f.write(f"  总行数: {file_info['total_lines']}\n")
                f.write(f"  代码行: {file_info['code_lines']}\n")
                f.write(f"  注释行: {file_info['comment_lines']}\n")
                f.write(f"  空白行: {file_info['blank_lines']}\n")
                f.write("\n")
        
        print(f"\n💾 详细报告已保存到: {output_path}")
    
    def _get_current_time(self) -> str:
        """获取当前时间字符串"""
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    def run_analysis(self, save_report: bool = True, top_files: int = 10, output_file: str = 'code_stats_report.txt') -> None:
        """运行完整的分析"""
        print("🚀 开始Python代码统计分析...")
        
        # 扫描文件
        self.scan_directory()
        
        # 打印结果
        self.print_summary()
        self.print_category_breakdown()
        self.print_top_files(top_files)
        
        # 保存报告
        if save_report:
            self.save_detailed_report(output_file)
        
        print("\n✅ 分析完成!")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Python代码行数统计工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python code_line_counter.py                    # 统计当前目录
  python code_line_counter.py -p /path/to/project # 统计指定项目
  python code_line_counter.py --top 20           # 显示前20个文件
  python code_line_counter.py --no-report        # 不保存报告文件
  python code_line_counter.py --only-core        # 只统计核心代码
        """
    )
    
    parser.add_argument('--path', '-p', default='.', 
                       help="要统计的项目路径 (默认: 当前目录)")
    parser.add_argument('--no-report', action='store_true',
                       help="不保存详细报告文件")
    parser.add_argument('--top', '-t', type=int, default=10,
                       help="显示代码行数最多的文件数量 (默认: 10)")
    parser.add_argument('--only-core', action='store_true',
                       help="只统计核心代码 (排除测试和示例)")
    parser.add_argument('--include-tests', action='store_true',
                       help="包含测试代码统计")
    parser.add_argument('--output', '-o', default='code_stats_report.txt',
                       help="输出报告文件名 (默认: code_stats_report.txt)")
    
    args = parser.parse_args()
    
    # 创建统计器
    counter = CodeLineCounter(args.path)
    
    # 如果只统计核心代码，调整排除规则
    if args.only_core:
        counter.exclude_dirs.update(['tests', 'test', 'examples', 'example'])
        print("🎯 只统计核心代码 (排除测试和示例)")
    
    # 运行分析
    counter.run_analysis(
        save_report=not args.no_report, 
        top_files=args.top,
        output_file=args.output
    )


if __name__ == "__main__":
    main()
