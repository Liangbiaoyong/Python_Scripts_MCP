#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
text_to_txt.py - 遍历当前目录下所有文本文件，合并输出到一个 txt 文件中。
格式：【文件名】
【内容】

输出文件：merged_texts.txt

自动跳过 .venv 目录及 .gitignore 中忽略的内容。
"""
import os

OUTPUT_FILENAME = "merged_texts.txt"

# 默认忽略的目录名称
IGNORE_DIRS = {".venv", "__pycache__", ".git", ".idea", ".vscode", "node_modules",
               ".egg-info", "dist", "build"}


def load_gitignore_patterns(root_dir):
    """读取 .gitignore 文件，返回要忽略的条目名称集合。"""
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

def is_text_file(filepath):
    try:
        with open(filepath, 'rb') as f:
            data = f.read(4096)
    except Exception:
        return False
    if len(data) == 0:
        return True
    if data[:2] == b'\xff\xfe' or data[:2] == b'\xfe\xff':
        return True
    if data[:4] == b'\x00\x00\xfe\xff' or data[:4] == b'\xff\xfe\x00\x00':
        return True
    if b'\x00' in data:
        return False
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
    text_chars = bytearray(
        {9, 10, 13} | set(range(0x20, 0x7F)) | set(range(0x80, 0x100))
    )
    non_text = sum(1 for b in data if b not in text_chars)
    ratio = non_text / len(data)
    return ratio < 0.10

def read_text_content(filepath):
    encodings = ['utf-8-sig', 'utf-16', 'gbk', 'latin-1']
    for enc in encodings:
        try:
            with open(filepath, 'r', encoding=enc) as f:
                return f.read(), enc
        except (UnicodeDecodeError, UnicodeError):
            continue
    return None, None

def main():
    script_path = os.path.normcase(os.path.abspath(__file__))
    output_path = os.path.normcase(os.path.abspath(OUTPUT_FILENAME))
    gitignore_patterns = load_gitignore_patterns(".")

    text_files = []
    for root, dirs, files in os.walk('.'):
        # 跳过 .venv、__pycache__ 等 IGNORE_DIRS 及 .gitignore 中忽略的目录
        dirs[:] = [d for d in dirs if not is_ignored(d, gitignore_patterns)]
        for fname in files:
            fullpath = os.path.normcase(os.path.abspath(os.path.join(root, fname)))
            if fullpath == output_path:
                continue
            if is_text_file(fullpath):
                relpath = os.path.relpath(fullpath, '.')
                text_files.append(relpath)

    with open(OUTPUT_FILENAME, 'w', encoding='utf-8') as out:
        for relpath in text_files:
            content, encoding = read_text_content(relpath)
            if content is None:
                out.write(f"{relpath}\n[无法读取，可能是未知编码或读取错误]\n\n")
                continue
            out.write(f"【{relpath}】\n")
            out.write(content)
            if not content.endswith('\n'):
                out.write('\n')
            out.write('\n')

    print(f"✅ 完成！共提取 {len(text_files)} 个文本文件")
    print(f"📄 输出文件：{output_path}")

if __name__ == '__main__':
    main()