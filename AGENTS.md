# AGENTS.md

Guidelines for AI coding agents working on or using `docpack`.

## Architecture Overview
- `src/docpack/models.py`: Typed dataclasses (`PackOptions`, `DocumentResult`, `ChunkResult`, `PackResult`).
- `src/docpack/parsers.py`: Lightweight parsers without PyTorch/OCR bloat.
- `src/docpack/cleaner.py`: Pure-Python cleaning pipeline (page header/footer deduplication, CJK/English broken line-break repair, whitespace compression).
- `src/docpack/tokenizer.py`: Offline token estimator + section-aware chunker.
- `src/docpack/packer.py`: Directory walker (respects common ignore dirs) and multi-format serializer (`markdown`, `json`, `xml`).
- `src/docpack/cli.py`: Click CLI. Always preserve `--json` machine-readable output on `convert`, `pack`, and `inspect`.
- `src/docpack/mcp_server.py`: Pure-Python JSON-RPC 2.0 stdio MCP server. Must never write logs to `stdout` (use `stderr` only).
- `src/docpack/web.py`: Local-only FastAPI drag-and-drop UI.

## Development & Testing Commands
- Install editable: `pip install -e ".[web,dev]"`
- Run all tests: `pytest`
- Lint: `ruff check src tests`
- Test MCP server manually:
  `printf '{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n' | docpack mcp`

## Design Invariants
1. Keep runtime dependencies lightweight—never introduce PyTorch, TensorFlow, or multi-GB model downloads as required dependencies.
2. Keep all core functions pure and deterministic so unit tests run offline in < 3 seconds.
3. Preserve full type annotations across `src/docpack/`.
