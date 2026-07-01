"""
python_to_txt
将本目录下所有 .py 文件（递归）提取为纯文本格式：
    【标题】：
    【代码】

输出文件：output_py_files.txt

使用方法（命令）：
    python python_to_txt

自动跳过 .venv、__pycache__ 等目录及 .gitignore 中忽略的内容。
"""

import os

ROOT = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FILE = os.path.join(ROOT, "output_py_files.txt")
IGNORE_DIRS = {".venv", "__pycache__", ".git", ".idea", ".vscode", "node_modules",
               "checkpoints", "demo_clips", "logs", "dist", "build", ".egg-info"}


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


def main():
    py_files = []

    gitignore_patterns = load_gitignore_patterns(ROOT)

    for dirpath, dirnames, filenames in os.walk(ROOT):
        # 跳过 .venv、__pycache__ 等 IGNORE_DIRS 及 .gitignore 中忽略的目录
        dirnames[:] = [d for d in dirnames if not is_ignored(d, gitignore_patterns)]
        for f in filenames:
            if f.endswith(".py"):
                full_path = os.path.join(dirpath, f)
                rel_path = os.path.relpath(full_path, ROOT)
                py_files.append((rel_path, full_path))

    py_files.sort()  # 按文件名排序

    lines = []
    for rel_path, full_path in py_files:
        with open(full_path, "r", encoding="utf-8") as fh:
            code = fh.read()
        lines.append(f"【{rel_path}】：")
        lines.append("【代码】")
        lines.append(code)
        lines.append("")  # 空行分隔

    content = "\n".join(lines)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as out:
        out.write(content)

    print(f"✅ 完成！共提取 {len(py_files)} 个 .py 文件")
    print(f"📄 输出文件：{OUTPUT_FILE}")

if __name__ == "__main__":
    main()