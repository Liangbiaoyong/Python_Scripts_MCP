#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
text_to_txt.py - 遍历指定目录（默认当前目录）下的文本文件，合并输出到一个 txt 文件中。

输出格式：
【相对路径/文件名】
【内容】

输出文件（默认）：merged_texts.txt
自动跳过 .venv 目录及 .gitignore 中忽略的内容。

用法：
    uv run text_to_txt.py [选项]
    python text_to_txt.py [选项]

选项：
    -d, --directory DIR
        指定要扫描的根目录（默认：当前目录）。
        示例：
            uv run text_to_txt.py -d ./src
            uv run text_to_txt.py --directory /path/to/project

    -e, --extensions EXT [EXT ...]
        指定要扫描的文件扩展名（可以指定多个，如 java yml xml）。
        扩展名不区分大小写，可带点或不带点。
        如果未指定，则自动检测所有文本文件（基于内容判断）。
        示例：
            uv run text_to_txt.py -e java yml
            uv run text_to_txt.py --extensions py md txt

    -o, --output FILE
        输出文件名（默认：merged_texts.txt）。
        示例：
            uv run text_to_txt.py -o combined.txt
            uv run text_to_txt.py -d ./backend -e java -o backend_code.txt

    -h, --help
        显示此帮助信息并退出。

使用 uv 运行的完整示例：
    # 扫描当前目录所有文本文件，输出默认文件
    uv run text_to_txt.py

    # 仅扫描 .py 和 .md 文件
    uv run text_to_txt.py -e py md

    # 扫描 ./backend 目录下的 .java 和 .yml 文件，输出到 java_code.txt
    uv run text_to_txt.py -d ./backend -e java yml -o java_code.txt

    # 扫描指定绝对路径下的所有文本文件
    uv run text_to_txt.py -d /home/user/project -o all_text.txt

注意：
    - 扩展名匹配忽略大小写，".Java" 和 "JAVA" 均能匹配。
    - 输出文件路径如果位于扫描目录内，会自动跳过，避免递归包含自身。
    - 脚本自身也会被跳过。
"""
import os
import sys
import argparse

# 默认输出文件名（可通过 -o 覆盖）
DEFAULT_OUTPUT_FILENAME = "merged_texts.txt"

# 默认忽略的目录名称（在任何扫描目录下均会跳过这些名称的文件夹）
IGNORE_DIRS = {".venv", "__pycache__", ".git", ".idea", ".vscode", "node_modules",
               ".egg-info", "dist", "build"}


def load_gitignore_patterns(root_dir):
    """读取 root_dir 下的 .gitignore 文件，返回要忽略的条目名称集合。"""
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
    """检查文件/目录名称是否应被忽略（匹配 IGNORE_DIRS 或 .gitignore 模式）。"""
    if name in IGNORE_DIRS:
        return True
    for pattern in gitignore_patterns:
        if pattern.startswith("*"):
            if name.endswith(pattern[1:]):
                return True
        elif name == pattern:
            return True
    return False


def is_text_file(filepath):
    """通过内容检测判断文件是否为文本文件（未指定扩展名时使用）。"""
    try:
        with open(filepath, 'rb') as f:
            data = f.read(4096)
    except Exception:
        return False
    if len(data) == 0:
        return True
    # UTF-16 BOM 检测
    if data[:2] == b'\xff\xfe' or data[:2] == b'\xfe\xff':
        return True
    if data[:4] == b'\x00\x00\xfe\xff' or data[:4] == b'\xff\xfe\x00\x00':
        return True
    # 包含 null 字节的通常为二进制
    if b'\x00' in data:
        return False
    # 尝试 utf-8 和 gbk 解码
    try:
        data.decode('utf-8')
        return True
    except UnicodeDecodeError:
        pass
    try:
        data.decode('gbk')
        return True
    except UnicodeDecodeError:
        pass
    # 统计不可打印字符比例
    text_chars = bytearray(
        {9, 10, 13} | set(range(0x20, 0x7F)) | set(range(0x80, 0x100))
    )
    non_text = sum(1 for b in data if b not in text_chars)
    ratio = non_text / len(data)
    return ratio < 0.10


def read_text_content(filepath):
    """尝试用多种编码读取文件文本内容，返回 (内容, 编码) 或 (None, None)。"""
    encodings = ['utf-8-sig', 'utf-16', 'gbk', 'latin-1']
    for enc in encodings:
        try:
            with open(filepath, 'r', encoding=enc) as f:
                return f.read(), enc
        except (UnicodeDecodeError, UnicodeError):
            continue
    return None, None


def parse_extensions(raw_exts):
    """将用户输入的后缀列表标准化：去点、转小写、存入集合。"""
    cleaned = set()
    for ext in raw_exts:
        ext = ext.strip().lstrip('.').lower()
        if ext:
            cleaned.add(ext)
    return cleaned


def main():
    parser = argparse.ArgumentParser(
        description="遍历指定目录（默认当前目录）下的文本文件，合并输出到一个 txt 文件中。"
    )
    parser.add_argument(
        '-d', '--directory',
        default='.',
        help='要扫描的根目录（默认：当前目录）。'
    )
    parser.add_argument(
        '-e', '--extensions',
        nargs='+',
        help='要扫描的文件扩展名（多个用空格分隔），默认自动检测所有文本文件。'
    )
    parser.add_argument(
        '-o', '--output',
        default=DEFAULT_OUTPUT_FILENAME,
        help=f'输出文件名（默认：{DEFAULT_OUTPUT_FILENAME}）'
    )
    args = parser.parse_args()

    # 扫描根目录（转为绝对路径）
    base_dir = os.path.abspath(args.directory)
    if not os.path.isdir(base_dir):
        print(f"❌ 错误：目录不存在 - {base_dir}", file=sys.stderr)
        sys.exit(1)

    # 标准化扩展名
    extensions = set()
    if args.extensions:
        extensions = parse_extensions(args.extensions)

    # 输出文件和脚本自身的绝对路径，用于跳过
    script_path = os.path.normcase(os.path.abspath(__file__))
    output_path = os.path.normcase(os.path.abspath(args.output))

    # 加载扫描根目录下的 .gitignore
    gitignore_patterns = load_gitignore_patterns(base_dir)

    text_files = []

    for root, dirs, files in os.walk(base_dir):
        # 跳过 IGNORE_DIRS 及 .gitignore 中忽略的目录
        dirs[:] = [d for d in dirs if not is_ignored(d, gitignore_patterns)]

        for fname in files:
            fullpath = os.path.normcase(os.path.abspath(os.path.join(root, fname)))
            # 跳过输出文件自身和脚本自身
            if fullpath == output_path or fullpath == script_path:
                continue

            # 根据是否指定扩展名决定过滤方式
            if extensions:
                file_ext = os.path.splitext(fname)[1].lstrip('.').lower()
                if file_ext in extensions:
                    relpath = os.path.relpath(fullpath, base_dir)
                    text_files.append(relpath)
            else:
                if is_text_file(fullpath):
                    relpath = os.path.relpath(fullpath, base_dir)
                    text_files.append(relpath)

    with open(args.output, 'w', encoding='utf-8') as out:
        for relpath in text_files:
            content, encoding = read_text_content(os.path.join(base_dir, relpath))
            if content is None:
                out.write(f"{relpath}\n[无法读取，可能是未知编码或读取错误]\n\n")
                continue
            out.write(f"【{relpath}】\n")
            out.write(content)
            if not content.endswith('\n'):
                out.write('\n')
            out.write('\n')

    print(f"✅ 完成！从 '{base_dir}' 共提取 {len(text_files)} 个文件")
    print(f"📄 输出文件：{output_path}")


if __name__ == '__main__':
    main()