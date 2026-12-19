# docpack

**100% 本地离线、零 PyTorch 依赖的文档清洗与 AI 喂料打包工具（CLI + 拖拽网页端 + MCP Server 三合一）。**

[English](README.md) | [简体中文](README.zh-CN.md) | [llms.txt](llms.txt)


<p align="center">
  <img src="assets/before-after.png" alt="docpack 清洗前后对比" width="100%" />
</p>

<p align="center">
  <strong>基于 <code>assets/sample_dirty.pdf</code> 的真实实测：</strong>
  原始 <code>1213</code> tokens → 清洗后 <code>775</code> tokens
  · <strong>节省 438（36.11%）</strong>
</p>

<p align="center">
  <img src="assets/demo.gif" alt="docpack CLI 与网页端演示" width="80%" />
</p>

<details>
<summary>CLI + 网页端静态图（PNG）</summary>
<p align="center"><img src="assets/cli-and-ui.png" alt="docpack CLI 与 UI" width="90%" /></p>
</details>

别再把充满页眉页脚、中文断行、乱码和空行的 PDF / Word / Excel / PPT 直接塞进大模型或 Obsidian 了。`docpack` 可以把单个文件或整个文件夹，离线清洗成**干净、省 Token、结构规范**的 Markdown、JSON 或 XML。

## 核心特点

- **极度轻量，秒装秒开**：无需下载几个 GB 的 PyTorch 或 OCR 模型，纯轻量解析器组合。
- **专治文档脏数据**：自动识别并删除 PDF 多页重复页眉页脚与页码、智能修复中英文断行与连字符断词、规整 Excel/Word/PPT 表格。
- **Token 预算管理**：离线估算中英文 Token 数，支持按 `--max-tokens` 自动语义切分，实时展示清洗节省的 Token 比例。
- **人和 AI 都能直接用**：同时提供命令行（支持 `--json`）、本地拖拽 Web 界面（`docpack ui`）和零依赖标准 **MCP Server**（`docpack mcp`）。

## 快速开始

```bash
# 安装核心 CLI + MCP Server
pip install docpack-ai

# 安装完整版（包含本地拖拽 Web 界面）
pip install "docpack-ai[web]"
```

### 命令行用法

```bash
# 清洗单个文件并保存
docpack convert 合同.pdf -o 合同.md

# 打包整个文件夹，并按 32000 Token 自动切分
docpack pack ./工作资料 --format markdown --max-tokens 32000 -o ./输出目录

# 导出 Claude 偏好的 XML 格式
docpack pack ./工作资料 --format xml -o context.xml

# 仅统计清洗前后的 Token 数量
docpack inspect ./工作资料
```

### 启动本地拖拽网页版

```bash
docpack ui --port 8765
# 浏览器打开 http://127.0.0.1:8765 拖入文件即可
```

### 接入 AI 助手（MCP Server）

在 Claude Desktop、Cursor、Claude Code 或 Gemini CLI 的 MCP 配置中加入：

```json
{
  "mcpServers": {
    "docpack": {
      "command": "docpack",
      "args": ["mcp"]
    }
  }
}
```

如果已安装 uv，也可以让 MCP 客户端用 `uvx` 启动，无需单独安装 docpack。若桌面客户端找不到 `uvx`，请在 `command` 中填入它的绝对路径：

```json
{
  "mcpServers": {
    "docpack": {
      "command": "uvx",
      "args": [
        "--from",
        "docpack-ai",
        "docpack",
        "mcp"
      ]
    }
  }
}
```

PyPI 包名是 `docpack-ai`，可执行命令是 `docpack`。首次启动可能需要下载软件包，文档处理仍在本地进行。

## 开源协议

MIT License
