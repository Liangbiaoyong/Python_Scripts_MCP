#!/usr/bin/env python3
"""
生成目录文件树并保存为文本文件。
可用命令行调用，便于集成到 MCP 工具中。

用法示例：
    python tree_to_txt.py                           # 扫描当前目录，输出 file_tree.txt
    python tree_to_txt.py -d /path/to/project       # 扫描指定目录
    python tree_to_txt.py -o project_tree.txt       # 自定义输出文件名
    python tree_to_txt.py -d src -o trees/src.txt   # 组合使用

自动跳过 .venv、__pycache__、.git 等目录及 .gitignore 中忽略的条目。
"""

import os
import sys
import argparse

# 默认忽略的目录名称
IGNORE_DIRS = {".venv", "__pycache__", ".git", ".idea", ".vscode", "node_modules", ".egg-info", "dist", "build"}


def load_gitignore_patterns(root_dir):
    """读取 .gitignore 文件，返回要忽略的条目名称集合（仅支持简单模式）。"""
    gitignore_path = os.path.join(root_dir, ".gitignore")
    patterns = set()
    if not os.path.isfile(gitignore_path):
        return patterns
    try:
        with open(gitignore_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                # 跳过空行、注释，以及以 / 开头的特定路径模式
                if not line or line.startswith("#"):
                    continue
                # 移除结尾的 /（表示目录）
                if line.endswith("/"):
                    line = line.rstrip("/")
                # 跳过复杂的 glob 模式（包含 /、* 跨目录等），只保留简单名称
                if "/" in line or line.startswith("*"):
                    # 处理 *.ext 模式
                    if line.startswith("*") and "." in line:
                        patterns.add(line)
                    continue
                patterns.add(line)
    except Exception:
        pass
    return patterns


def is_ignored(name, gitignore_patterns):
    """检查条目名称是否应被忽略（匹配 IGNORE_DIRS 或 .gitignore 模式）。"""
    if name in IGNORE_DIRS:
        return True
    # 匹配 *.ext 模式
    for pattern in gitignore_patterns:
        if pattern.startswith("*"):
            if name.endswith(pattern[1:]):
                return True
        elif name == pattern:
            return True
    return False


def get_sorted_entries(dir_path, gitignore_patterns=None):
    """返回指定目录下按字母排序的条目列表，每个条目为 (名称, 是否为目录)"""
    if gitignore_patterns is None:
        gitignore_patterns = set()
    try:
        names = os.listdir(dir_path)
    except PermissionError:
        return []  # 无权限时跳过
    entries = []
    for name in names:
        if is_ignored(name, gitignore_patterns):
            continue
        full_path = os.path.join(dir_path, name)
        is_dir = os.path.isdir(full_path)
        entries.append((name, is_dir))
    # 目录优先，同类型按名称排序
    entries.sort(key=lambda x: (not x[1], x[0].lower()))
    return entries

def tree_body(dir_path, prefix="", gitignore_patterns=None):
    """生成目录内部的树状行（不含根目录名），递归调用"""
    if gitignore_patterns is None:
        gitignore_patterns = set()
    lines = []
    entries = get_sorted_entries(dir_path, gitignore_patterns)
    for i, (name, is_dir) in enumerate(entries):
        is_last = (i == len(entries) - 1)
        connector = "└── " if is_last else "├── "
        lines.append(prefix + connector + name)
        if is_dir:
            next_prefix = "    " if is_last else "│   "
            sub_path = os.path.join(dir_path, name)
            lines.extend(tree_body(sub_path, prefix + next_prefix, gitignore_patterns))
    return lines

def generate_tree(root_dir):
    """生成完整的目录树字符串"""
    gitignore_patterns = load_gitignore_patterns(root_dir)
    root_path = os.path.abspath(root_dir)
    lines = [root_path]
    lines.extend(tree_body(root_path, "", gitignore_patterns))
    return "\n".join(lines)

def main():
    parser = argparse.ArgumentParser(
        description="将目录文件树结构输出到文本文件"
    )

    # -d / --directory 参数：指定要扫描的目录
    parser.add_argument(
        "-d", "--directory",
        default=".",                     # 默认当前工作目录
        help="要扫描的目录路径，默认为当前目录 (.)。"
             "例如：-d /home/user/project"
    )

    # -o / --output 参数：指定输出的文本文件名或路径
    parser.add_argument(
        "-o", "--output",
        default="file_tree.txt",         # 默认保存为 file_tree.txt
        help="输出文本文件的路径，默认为 ./file_tree.txt。"
             "例如：-o project_structure.txt"
    )

    args = parser.parse_args()

    # 检查目录是否存在
    if not os.path.isdir(args.directory):
        print(f"错误：目录不存在 - {args.directory}", file=sys.stderr)
        sys.exit(1)

    try:
        tree_str = generate_tree(args.directory)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(tree_str)
        print(f"目录树已保存到 {os.path.abspath(args.output)}")
    except Exception as e:
        print(f"生成目录树时出错：{e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()