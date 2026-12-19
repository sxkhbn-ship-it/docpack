# docpack

<!-- mcp-name: io.github.sxkhbn-ship-it/docpack -->

**Pack and clean local documents into AI-ready, token-optimized Markdown, JSON, or XML — 100% offline, zero PyTorch.**

[English](README.md) | [简体中文](README.zh-CN.md) | [llms.txt](llms.txt)

[![sxkhbn-ship-it/docpack MCP server](https://glama.ai/mcp/servers/sxkhbn-ship-it/docpack/badges/score.svg)](https://glama.ai/mcp/servers/sxkhbn-ship-it/docpack) [![docpack MCP on mcprush](https://mcprush.com/badge/sxkhbn-ship-it-docpack-mcp/score.svg)](https://mcprush.com/to/sxkhbn-ship-it-docpack-mcp?ref=badge) [![M8ven Score](https://m8ven.ai/badge/mcp/sxkhbn-ship-it-docpack-ymzcy2?v=3bef89e46408699fd61f1e4b7af185ad)](https://m8ven.ai/mcp/sxkhbn-ship-it-docpack-ymzcy2?s=readme) <a href="https://serverdex.io/server/io-github-sxkhbn-ship-it-docpack?utm_source=report-badge"><img src="https://serverdex.io/server/io-github-sxkhbn-ship-it-docpack/report-badge.svg" alt="docpack — Serverdex Report Card A" height="22"></a>


<p align="center">
  <img src="assets/before-after.png" alt="docpack before/after dirty PDF cleaning" width="100%" />
</p>

<p align="center">
  <strong>Real measured run on <code>assets/sample_dirty.pdf</code>:</strong>
  raw <code>1213</code> tokens → clean <code>775</code> tokens
  · <strong>saved 438 (36.11%)</strong>
</p>

<p align="center">
  <img src="assets/demo.gif" alt="docpack CLI and Web UI demo" width="80%" />
</p>

<details>
<summary>CLI + Web UI still (PNG)</summary>
<p align="center"><img src="assets/cli-and-ui.png" alt="docpack CLI and UI" width="90%" /></p>
</details>

Stop feeding messy PDFs, broken line breaks, repeated headers/footers, and bloated Office files to your LLM or Obsidian vault. `docpack` turns single files or entire folders (`.pdf`, `.docx`, `.xlsx`, `.pptx`, `.html`, `.csv`, `.txt`) into clean, structured context—via **CLI**, **local drag-and-drop Web UI**, or a **zero-dependency MCP Server**.

## Why docpack?

| Feature | docpack | Heavy OCR Pipelines (Docling / Marker) | Basic Converters |
| :--- | :--- | :--- | :--- |
| Install footprint | **~15 MB (pure Python + lightweight parsers)** | 2–5 GB (PyTorch / CUDA / models) | Lightweight |
| 100% offline & private | **Yes** | Yes | Varies |
| Auto-strip repeated PDF headers & footers | **Yes** | Partial | No |
| CJK & English broken line-break repair | **Yes** | Partial | No |
| Token counting & auto-chunking (`--max-tokens`) | **Yes** | No | No |
| Built-in MCP Server for AI Agents | **Yes (zero extra deps)** | No | No |
| Local drag-and-drop Web UI | **Yes (`docpack ui`)** | No | No |

## Quick Start

```bash
# Install core CLI + MCP Server
pip install docpack-ai

# Or include the local drag-and-drop Web UI
pip install "docpack-ai[web]"
```

### 1. Convert & Clean a Single File

```bash
# Print clean Markdown to stdout
docpack convert report.pdf

# Save to file and see token savings
docpack convert report.pdf -o report.md

# Structured JSON output for scripts & AI Agents
docpack convert report.pdf --json
```

### 2. Pack an Entire Folder for LLMs (with Token Budgeting)

```bash
# Pack mixed PDF/DOCX/XLSX/PPTX files into Markdown chunks under 32k tokens
docpack pack ./project-docs --format markdown --max-tokens 32000 -o ./packed

# Claude-friendly XML output
docpack pack ./project-docs --format xml -o context.xml

# Inspect token counts & cleaning savings before packing
docpack inspect ./project-docs
```

### 3. Local Drag-and-Drop Web UI (For Everyone)

```bash
docpack ui --port 8765
# Open http://127.0.0.1:8765 in your browser
```

### 4. Use as an MCP Server (Claude Desktop / Cursor / Claude Code / Gemini CLI)

Add `docpack` to your MCP client configuration (zero extra dependencies required):

[![Add to Cursor](https://serverdex.io/brand/install-cursor.svg)](https://serverdex.io/install/cursor/io-github-sxkhbn-ship-it-docpack) [![Add to VS Code](https://serverdex.io/brand/install-vscode.svg)](https://serverdex.io/install/vscode/io-github-sxkhbn-ship-it-docpack) [![Open in Claude Code](https://serverdex.io/brand/install-claude-code.svg)](https://serverdex.io/install/claude-code/io-github-sxkhbn-ship-it-docpack)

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

If you use uv instead, you don't need to install docpack separately. Set `command` to the full path to `uvx` if your desktop client can't find it on PATH:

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

The PyPI package is named `docpack-ai`, but its executable is `docpack`. The first launch may download the package; document processing stays local.

Exposed MCP tools:
- `convert_file`: Convert and clean any supported local file into Markdown + token stats.
- `pack_directory`: Recursively pack a local folder into Markdown, JSON, or XML with optional `max_tokens` chunking.
- `estimate_tokens`: Estimate CJK + English token count offline.

## Python API

```python
from docpack import PackOptions, convert_file, pack_directory

doc = convert_file("quarterly_report.pdf")
print(f"Tokens: {doc.clean_tokens} (saved {doc.reduction_pct}%)")
print(doc.markdown)

result = pack_directory("./docs", options=PackOptions(max_tokens=16000, output_format="xml"))
for chunk in result.chunks:
    print(chunk.index, chunk.tokens, chunk.source_files)
```

## Development

```bash
git clone https://github.com/sxkhbn-ship-it/docpack.git
cd docpack
pip install -e ".[web,dev]"
pytest
```

## License

MIT License — see [LICENSE](LICENSE).
