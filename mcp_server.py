#!/usr/bin/env python3
"""
MCP 服务器：将指定目录下的所有 .py 文件暴露为工具（支持带空格参数）。
"""
import os
import subprocess
import sys
import shlex
from pathlib import Path
from mcp.server.fastmcp import FastMCP

# Windows: avoid hanging when spawning child processes from a headless parent
if sys.platform == "win32":
    _CREATE_NO_WINDOW = subprocess.CREATE_NO_WINDOW  # type: ignore
else:
    _CREATE_NO_WINDOW = 0

SCRIPTS_DIR = Path(__file__).parent
mcp = FastMCP("Python Script Runner")

# 每个脚本工具的描述，AI 通过这些描述决定调用哪个工具
TOOL_DESCRIPTIONS = {
    "tree_to_txt": (
        "扫描指定目录（默认为当前目录）生成完整目录文件树，保存到文本文件中。"
        "适用于：项目结构概览、文档编写、了解目录层级关系。"
        "参数: -d <目录路径> 指定扫描目录（默认当前目录）；"
        "-o <文件名> 指定输出文件（默认 file_tree.txt）。"
        "自动跳过 .venv、__pycache__、.git 目录及 .gitignore 中忽略的内容。"
    ),
    "xlsx_to_txt": (
        "扫描指定目录下所有 .xlsx Excel 文件，生成文件树并提取每个文件的所有 Sheet 内容，"
        "以表格格式输出到文本文件。自动过滤全空行/列。"
        "适用于：将 Excel 数据转换为 AI 可读的纯文本格式、批量提取表格数据。"
        "参数: -d <目录路径> 指定扫描目录（默认当前目录）；"
        "-o <文件名> 指定输出文件（默认 xlsx_contents.txt）；"
        "--raw-formulas 提取公式原文（默认提取计算后的值）；"
        "--max-rows <行数> 限制每个 Sheet 最大读取行数。"
        "自动跳过 .venv 目录及 .gitignore 中忽略的内容。"
    ),
    "python_to_txt": (
        "扫描当前目录下所有 .py 文件（递归），提取每个文件的代码内容，合并输出到一个文本文件中。"
        "格式：每个文件以【相对路径】和【代码】标记分隔。"
        "适用于：代码审查、准备 AI 上下文输入、代码汇总存档。"
        "无参数，默认扫描当前目录，输出到 output_py_files.txt。"
        "自动跳过 .venv、__pycache__、.git 目录及 .gitignore 中忽略的内容。"
    ),
    "text_to_txt": (
        "扫描当前目录下所有文本文件（自动检测 UTF-8/UTF-16/GBK/Latin-1 编码），"
        "将文件内容合并输出到一个文本文件中。格式：每个文件以【文件名】标记分隔。"
        "适用于：文档汇总、语料准备、文本分析、合并散落的文本资料。"
        "无参数，默认扫描当前目录，跳过自身输出文件，输出到 merged_texts.txt。"
        "自动跳过 .venv 目录及 .gitignore 中忽略的内容。"
    ),
    "main": (
        "简单的 Hello World 测试脚本。输出欢迎信息，用于验证 Python 环境是否正常工作。"
        "无需参数。"
    ),
}

for py_file in SCRIPTS_DIR.glob("*.py"):
    # 跳过自身和 .venv 目录下的脚本
    if py_file.name == os.path.basename(__file__):
        continue
    if ".venv" in py_file.parts:
        continue

    script_path = str(py_file)

    def make_tool(script, name, description):
        async def tool_func(args: str = ""):
            """执行该 Python 脚本，并返回输出。
            :param args: 命令行参数字符串（可用引号包裹含空格的参数）
            """
            try:
                argv = shlex.split(args) if args.strip() else []
            except ValueError as e:
                return f"[参数错误] 无法解析参数字符串: {e}"

            cmd = [sys.executable, script] + argv
            try:
                result = subprocess.run(
                    cmd,
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=120,
                    cwd=str(SCRIPTS_DIR),
                    creationflags=_CREATE_NO_WINDOW,
                    close_fds=True,
                )
                output = result.stdout
                if result.returncode != 0:
                    output += f"\n[错误] 返回码 {result.returncode}\n{result.stderr}"
                return output
            except subprocess.TimeoutExpired:
                return "[错误] 脚本执行超时"
            except FileNotFoundError as e:
                return f"[错误] 找不到可执行文件: {e}"
            except Exception as e:
                return f"[错误] 脚本执行失败: {e}"
        return tool_func

    tool_name = py_file.stem
    description = TOOL_DESCRIPTIONS.get(
        tool_name,
        f"执行 Python 脚本: {py_file.name}。可通过 args 传递命令行参数（含空格时用引号包裹）。"
    )
    mcp.tool(name=tool_name, description=description)(make_tool(script_path, tool_name, description))

if __name__ == "__main__":
    mcp.run()