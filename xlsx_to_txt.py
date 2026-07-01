#!/usr/bin/env python3
"""
扫描目录下所有 .xlsx 文件，生成文件树并提取内容输出到文本文件。
默认提取单元格计算后的值（需文件已保存计算结果），可通过 --raw-formulas 获取公式原文。
自动过滤完全为空的行和列，避免输出大量空白占位符。

使用前需安装依赖：pip install openpyxl

用法示例：
    python xlsx_to_txt.py                          # 扫描当前目录，输出计算后的值
    python xlsx_to_txt.py -d /path/to/data         # 指定目录
    python xlsx_to_txt.py -o report.txt            # 自定义输出文件
    python xlsx_to_txt.py --raw-formulas           # 提取公式原文而非计算结果
    python xlsx_to_txt.py --max-rows 50            # 每个sheet最多读取50行

自动跳过 .venv 目录及 .gitignore 中忽略的内容。
"""

import os
import sys
import argparse
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

# 默认忽略的目录名称
IGNORE_DIRS = {".venv", "__pycache__", ".git", ".idea", ".vscode", "node_modules"}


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
                if not line or line.startswith("#"):
                    continue
                if line.endswith("/"):
                    line = line.rstrip("/")
                if "/" in line or line.startswith("*"):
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
    for pattern in gitignore_patterns:
        if pattern.startswith("*"):
            if name.endswith(pattern[1:]):
                return True
        elif name == pattern:
            return True
    return False

# ======================== 文件树生成 ========================

def collect_xlsx_files(root_dir):
    """遍历目录，返回所有 .xlsx 文件的相对路径（相对于 root_dir）列表，已排序"""
    xlsx_files = []
    gitignore_patterns = load_gitignore_patterns(root_dir)
    for dirpath, dirnames, filenames in os.walk(root_dir):
        # 跳过 .venv、__pycache__ 等 IGNORE_DIRS 及 .gitignore 中忽略的目录
        dirnames[:] = [d for d in dirnames if not is_ignored(d, gitignore_patterns)]
        for f in filenames:
            if f.lower().endswith('.xlsx') and not f.startswith('~$'):
                full_path = os.path.join(dirpath, f)
                rel_path = os.path.relpath(full_path, root_dir)
                xlsx_files.append(rel_path)
    xlsx_files.sort(key=lambda p: p.lower())
    return xlsx_files

def build_tree_dict(relative_paths):
    """根据文件相对路径列表构建嵌套字典树"""
    tree = {}
    for path in relative_paths:
        parts = path.replace('\\', '/').split('/')
        node = tree
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = None
    return tree

def render_tree(tree, prefix="", name=None):
    """递归将字典树渲染为字符串列表"""
    lines = []
    if name is not None:
        lines.append(prefix + name)
        prefix += "    "
    if isinstance(tree, dict):
        entries = sorted(tree.items(), key=lambda x: (isinstance(x[1], dict), x[0].lower()))
        for i, (child_name, child_tree) in enumerate(entries):
            is_last = (i == len(entries) - 1)
            connector = "└── " if is_last else "├── "
            child_prefix = prefix + connector
            if isinstance(child_tree, dict):
                lines.append(child_prefix + child_name + "/")
                next_prefix = prefix + ("    " if is_last else "│   ")
                lines.extend(render_tree(child_tree, next_prefix, None))
            else:
                lines.append(child_prefix + child_name)
    return lines

def generate_xlsx_tree(root_dir):
    """生成只包含 .xlsx 文件的目录树字符串"""
    xlsx_files = collect_xlsx_files(root_dir)
    if not xlsx_files:
        return "未找到任何 .xlsx 文件。"
    tree_dict = build_tree_dict(xlsx_files)
    root_path = os.path.abspath(root_dir)
    lines = [f"目录: {root_path}"]
    lines.extend(render_tree(tree_dict))
    return "\n".join(lines)

# ======================== Excel 内容读取 ========================

def remove_empty_columns(rows):
    """移除全为空字符串的列"""
    if not rows:
        return rows
    keep = [i for i in range(len(rows[0]))
            if any(str(rows[j][i]).strip() != '' for j in range(len(rows)))]
    if not keep:
        keep = [0]  # 保留一列，避免表格消失
    return [[row[i] for i in keep] for row in rows]

def remove_empty_rows(rows):
    """移除数据区域的全空行，保留表头"""
    if not rows:
        return rows
    header = rows[:1]
    data = rows[1:]
    data = [row for row in data if any(str(cell).strip() != '' for cell in row)]
    return header + data

def format_table(rows, max_col_width=50):
    """将二维列表 rows 转换为 Markdown 表格字符串，自动去除全空列和全空行"""
    if not rows:
        return "（无数据）"
    rows = remove_empty_columns(rows)
    rows = remove_empty_rows(rows)
    # 如果整个表只有表头且表头为空，返回无数据
    if len(rows) == 1 and all(str(cell).strip() == '' for cell in rows[0]):
        return "（无数据）"
    # 计算列宽
    col_widths = [max(3, min(max_col_width, max(len(str(cell)) for cell in col))) for col in zip(*rows)]
    header = "| " + " | ".join(str(cell).ljust(col_widths[i]) for i, cell in enumerate(rows[0])) + " |"
    separator = "|-" + "-|-".join("-" * w for w in col_widths) + "-|"
    body = []
    for row in rows[1:]:
        body.append("| " + " | ".join(
            str(cell).ljust(col_widths[i]) if len(str(cell)) <= max_col_width
            else str(cell)[:max_col_width-3] + "..."
            for i, cell in enumerate(row)
        ) + " |")
    return "\n".join([header, separator] + body)

def read_xlsx_content(file_path, raw_formulas=False, max_rows=None):
    """
    读取 xlsx 文件的所有 sheet，返回格式化文本。
    raw_formulas=False: 提取计算后的值（默认）；True: 提取公式原文。
    """
    data_only = not raw_formulas  # True 表示只读取值，False 表示读取公式
    try:
        wb = load_workbook(file_path, data_only=data_only, read_only=True)
    except InvalidFileException:
        return "（文件无效或损坏）"
    except Exception as e:
        return f"（无法打开文件: {e}）"

    output_parts = []
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows = []
        row_count = 0
        for row in ws.iter_rows(values_only=True):
            rows.append([cell if cell is not None else "" for cell in row])
            row_count += 1
            if max_rows and row_count >= max_rows:
                rows.append(["（达到最大行数限制，截断）"] * len(rows[-1]))
                break
        if not rows:
            rows.append(["（空表格）"])
        table_str = format_table(rows)
        output_parts.append(f"Sheet: {sheet_name}\n{table_str}")
    wb.close()
    return "\n\n".join(output_parts)

# ======================== 主程序 ========================

def main():
    parser = argparse.ArgumentParser(
        description="扫描目录下所有 .xlsx 文件，生成文件树并提取内容输出到文本文件。"
                    "默认提取计算后的值（需文件已保存计算结果）。"
    )
    parser.add_argument(
        "-d", "--directory",
        default=".",
        help="要扫描的目录路径，默认为当前目录 (.)。例如：-d /path/to/excels"
    )
    parser.add_argument(
        "-o", "--output",
        default="xlsx_contents.txt",
        help="输出的文本文件路径，默认为 ./xlsx_contents.txt"
    )
    parser.add_argument(
        "--raw-formulas",
        action="store_true",
        help="提取单元格原始公式文本，而不是计算后的值（默认提取值）"
    )
    parser.add_argument(
        "--max-rows",
        type=int,
        default=None,
        help="每个 sheet 最多读取的行数，不指定则读取全部"
    )
    args = parser.parse_args()

    root_dir = args.directory
    if not os.path.isdir(root_dir):
        print(f"错误：目录不存在 - {root_dir}", file=sys.stderr)
        sys.exit(1)

    print("正在扫描目录...")
    tree_str = generate_xlsx_tree(root_dir)
    xlsx_files = [os.path.join(root_dir, p) for p in collect_xlsx_files(root_dir)]

    content_sections = []
    for fp in xlsx_files:
        rel = os.path.relpath(fp, root_dir)
        print(f"正在处理: {rel}")
        content = read_xlsx_content(fp, raw_formulas=args.raw_formulas, max_rows=args.max_rows)
        content_sections.append(f"========================================\n文件: {rel}\n{content}")

    final_output = f"{tree_str}\n\n" + "\n\n".join(content_sections)

    try:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(final_output)
        print(f"内容已保存到 {os.path.abspath(args.output)}")
    except Exception as e:
        print(f"写入文件失败: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()