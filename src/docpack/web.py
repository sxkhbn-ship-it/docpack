"""Minimal 100% local drag-and-drop Web UI powered by FastAPI."""

from __future__ import annotations

import re
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse

from . import __version__
from .models import PackOptions
from .packer import pack_paths

MAX_FILE_BYTES = 50 * 1024 * 1024  # 50 MB per uploaded file
MAX_TOTAL_BYTES = 200 * 1024 * 1024  # 200 MB per request
_SAFE_NAME_RE = re.compile(r"[^\w.\-\u4e00-\u9fff]+")

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>docpack — Local Document Cleaner for AI</title>
  <style>
    :root { --bg: #0f172a; --card: #1e293b; --accent: #38bdf8; --text: #f1f5f9; --muted: #94a3b8; }
    * { box-sizing: border-box; }
    body { margin: 0; font-family: system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--text); padding: 2rem; }
    .wrap { max-width: 900px; margin: 0 auto; }
    h1 { margin: 0 0 .4rem; font-size: 1.8rem; }
    .sub { color: var(--muted); margin-bottom: 1.5rem; }
    .drop { border: 2px dashed #475569; border-radius: 12px; padding: 2.2rem; text-align: center; background: var(--card); cursor: pointer; transition: .2s; }
    .drop.over { border-color: var(--accent); background: #1e3a5f; }
    .controls { display: flex; gap: 1rem; flex-wrap: wrap; margin: 1rem 0; align-items: center; }
    select, input, button { padding: .55rem .9rem; border-radius: 8px; border: 1px solid #334155; background: var(--card); color: var(--text); font-size: .95rem; }
    button { background: var(--accent); color: #0f172a; font-weight: 600; border: none; cursor: pointer; }
    button:disabled { opacity: .5; cursor: not-allowed; }
    .stats { margin: 1rem 0; color: #34d399; font-size: .95rem; }
    textarea { width: 100%; min-height: 360px; background: #020617; color: #e2e8f0; border: 1px solid #334155; border-radius: 10px; padding: 1rem; font-family: ui-monospace, monospace; font-size: .88rem; }
  </style>
</head>
<body>
  <div class="wrap">
    <h1>docpack</h1>
    <div class="sub">100% offline local document cleaner &amp; token optimizer for LLMs, RAG, and Obsidian.</div>
    <div id="drop" class="drop">
      <p><strong>Drop PDF, DOCX, XLSX, PPTX, HTML, CSV, or TXT files here</strong> (or click to browse)</p>
      <p id="fileList" style="color:#94a3b8;font-size:.9rem;">No files selected</p>
      <input id="fileInput" type="file" multiple hidden />
    </div>
    <div class="controls">
      <select id="format">
        <option value="markdown">Markdown</option>
        <option value="xml">XML (Claude-friendly)</option>
        <option value="json">JSON</option>
      </select>
      <input id="maxTokens" type="number" min="1" placeholder="Max tokens / chunk (optional)" />
      <button id="runBtn" disabled>Clean &amp; Pack</button>
      <button id="copyBtn" disabled>Copy Output</button>
      <button id="downloadBtn" disabled>Download</button>
    </div>
    <div id="stats" class="stats"></div>
    <textarea id="output" placeholder="Cleaned output will appear here..."></textarea>
  </div>
  <script>
    const drop = document.getElementById('drop');
    const fileInput = document.getElementById('fileInput');
    const fileList = document.getElementById('fileList');
    const runBtn = document.getElementById('runBtn');
    const copyBtn = document.getElementById('copyBtn');
    const downloadBtn = document.getElementById('downloadBtn');
    const output = document.getElementById('output');
    const stats = document.getElementById('stats');
    let selectedFiles = [];

    function setFiles(files) {
      selectedFiles = Array.from(files);
      fileList.textContent = selectedFiles.length
        ? selectedFiles.map(f => f.name).join(', ')
        : 'No files selected';
      runBtn.disabled = selectedFiles.length === 0;
    }

    drop.onclick = () => fileInput.click();
    fileInput.onchange = e => setFiles(e.target.files);
    drop.ondragover = e => { e.preventDefault(); drop.classList.add('over'); };
    drop.ondragleave = () => drop.classList.remove('over');
    drop.ondrop = e => { e.preventDefault(); drop.classList.remove('over'); setFiles(e.dataTransfer.files); };

    runBtn.onclick = async () => {
      runBtn.disabled = true;
      stats.textContent = 'Processing locally...';
      const fd = new FormData();
      selectedFiles.forEach(f => fd.append('files', f));
      fd.append('output_format', document.getElementById('format').value);
      const mt = document.getElementById('maxTokens').value;
      if (mt) fd.append('max_tokens', mt);

      try {
        const res = await fetch('/api/pack', { method: 'POST', body: fd });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || 'Conversion failed');
        const combined = (data.chunks || []).map(c => c.content).join('\\n\\n<!-- CHUNK BREAK -->\\n\\n');
        output.value = combined;
        stats.textContent = `Processed ${data.file_count} file(s) -> ${data.chunk_count} chunk(s) | ${data.total_clean_tokens} tokens (saved ${data.total_tokens_saved} / ${data.reduction_pct}%)`;
        copyBtn.disabled = !combined;
        downloadBtn.disabled = !combined;
      } catch (err) {
        stats.textContent = 'Error: ' + err.message;
      } finally {
        runBtn.disabled = false;
      }
    };

    copyBtn.onclick = () => navigator.clipboard.writeText(output.value);
    downloadBtn.onclick = () => {
      const fmt = document.getElementById('format').value;
      const ext = fmt === 'json' ? 'json' : fmt === 'xml' ? 'xml' : 'md';
      const blob = new Blob([output.value], { type: 'text/plain;charset=utf-8' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `docpack-output.${ext}`;
      a.click();
    };
  </script>
</body>
</html>
"""


def _sanitize_filename(filename: str | None, fallback: str = "document.txt") -> str:
    """Strip path segments and unsafe characters from an uploaded filename."""
    base = Path(filename or fallback).name
    if base in {"", ".", ".."}:
        return fallback
    cleaned = _SAFE_NAME_RE.sub("_", base).strip("._")
    return cleaned or fallback


async def _write_upload_bounded(upload: UploadFile, dest: Path, max_bytes: int) -> int:
    """Stream-save an UploadFile while enforcing a strict byte ceiling."""
    written = 0
    with dest.open("wb") as handle:
        while True:
            chunk = await upload.read(65536)
            if not chunk:
                break
            written += len(chunk)
            if written > max_bytes:
                raise HTTPException(
                    status_code=413,
                    detail=f"File '{upload.filename}' exceeds size limit ({max_bytes // (1024 * 1024)} MB).",
                )
            handle.write(chunk)
    return written


def create_app() -> FastAPI:
    """Create the local FastAPI application."""
    app = FastAPI(title="docpack", version=__version__)

    @app.get("/", response_class=HTMLResponse)
    async def index() -> str:
        return HTML_PAGE

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.post("/api/pack")
    async def api_pack(
        files: list[UploadFile] = File(...),  # noqa: B008
        output_format: str = Form("markdown"),
        max_tokens: int | None = Form(None),
        clean: bool = Form(True),
    ) -> JSONResponse:
        if not files:
            raise HTTPException(status_code=400, detail="No files uploaded.")
        if output_format.lower() not in {"markdown", "json", "xml"}:
            raise HTTPException(status_code=400, detail="output_format must be markdown, json, or xml.")

        with tempfile.TemporaryDirectory(prefix="docpack_ui_") as tmp_dir:
            tmp_root = Path(tmp_dir)
            saved_paths: list[Path] = []
            total_bytes = 0

            for idx, upload in enumerate(files):
                safe_name = _sanitize_filename(upload.filename, fallback=f"file_{idx}.txt")
                # Isolate each upload in its own subfolder to prevent same-name collisions
                slot_dir = tmp_root / f"f{idx:03d}"
                slot_dir.mkdir(parents=True, exist_ok=True)
                dest = slot_dir / safe_name

                written = await _write_upload_bounded(upload, dest, MAX_FILE_BYTES)
                total_bytes += written
                if total_bytes > MAX_TOTAL_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Total upload size exceeds limit ({MAX_TOTAL_BYTES // (1024 * 1024)} MB).",
                    )
                saved_paths.append(dest)

            opts = PackOptions(
                clean=clean,
                output_format=output_format.lower(),
                max_tokens=max_tokens if (max_tokens and max_tokens > 0) else None,
            )
            result = pack_paths(saved_paths, options=opts, base_dir=tmp_root)
            return JSONResponse(
                content=result.to_dict(),
                headers={"Cache-Control": "no-store"},
            )

    return app


def run_server(host: str = "127.0.0.1", port: int = 8765) -> None:
    """Start Uvicorn for the local drag-and-drop UI."""
    import uvicorn

    app = create_app()
    uvicorn.run(app, host=host, port=port)
