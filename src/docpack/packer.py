"""Core document conversion and directory packing engine."""

from __future__ import annotations

import json
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from .cleaner import clean_pages, strip_control_chars
from .models import ChunkResult, DocumentResult, PackOptions, PackResult
from .parsers import SUPPORTED_EXTENSIONS, parse_file
from .tokenizer import chunk_markdown, estimate_tokens

IGNORED_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "dist",
        "build",
    }
)


def convert_file(
    path: str | Path,
    *,
    options: PackOptions | None = None,
    base_dir: Path | None = None,
) -> DocumentResult:
    """Parse and clean a single supported document into LLM-ready Markdown."""
    opts = options or PackOptions()
    file_path = Path(path).expanduser().resolve()
    if not file_path.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")

    size_mb = file_path.stat().st_size / (1024 * 1024)
    if size_mb > opts.max_file_size_mb:
        raise ValueError(
            f"File exceeds max_file_size_mb ({size_mb:.2f} MB > {opts.max_file_size_mb} MB)"
        )

    pages, file_type, warnings = parse_file(file_path)
    raw_joined = "\n\n".join(pages)
    raw_tokens = estimate_tokens(raw_joined)

    if opts.clean:
        cleaned = clean_pages(
            pages,
            strip_headers_footers=opts.strip_headers_footers,
            heal_line_breaks=opts.heal_line_breaks,
        )
    else:
        cleaned = strip_control_chars(raw_joined).strip()

    clean_tokens = estimate_tokens(cleaned)

    if base_dir is not None:
        try:
            rel_path = file_path.relative_to(base_dir.resolve()).as_posix()
        except ValueError:
            rel_path = file_path.name
    else:
        rel_path = file_path.name

    return DocumentResult(
        path=str(file_path),
        relative_path=rel_path,
        file_type=file_type,
        markdown=cleaned,
        raw_tokens=raw_tokens,
        clean_tokens=clean_tokens,
        page_count=len(pages) if file_type in {"pdf", "pptx"} else None,
        warnings=warnings,
    )


def _render_document_block(doc: DocumentResult, output_format: str, include_metadata: bool) -> str:
    """Format a single DocumentResult into Markdown or XML block."""
    if output_format == "xml":
        safe_path = xml_escape(strip_control_chars(doc.relative_path), {'"': "&quot;"})
        safe_type = xml_escape(strip_control_chars(doc.file_type), {'"': "&quot;"})
        attrs = f'path="{safe_path}" type="{safe_type}" tokens="{doc.clean_tokens}"'
        body = xml_escape(strip_control_chars(doc.markdown))
        return f"<document {attrs}>\n{body}\n</document>"

    if include_metadata:
        meta = (
            f"<!-- docpack: path={doc.relative_path} | type={doc.file_type} "
            f"| tokens={doc.clean_tokens} | saved={doc.reduction_pct}% -->"
        )
        return f"# {doc.relative_path}\n\n{meta}\n\n{doc.markdown}"
    return f"# {doc.relative_path}\n\n{doc.markdown}"


def _build_chunks(documents: list[DocumentResult], opts: PackOptions) -> list[ChunkResult]:
    """Assemble converted documents into one or more token-budgeted chunks."""
    fmt = opts.output_format.lower()
    if fmt not in {"markdown", "json", "xml"}:
        raise ValueError(f"Unsupported output_format: {opts.output_format}")

    if fmt == "json":
        payload = {"documents": [doc.to_dict() for doc in documents]}
        serialized = json.dumps(payload, ensure_ascii=False, indent=2)
        return [
            ChunkResult(
                index=1,
                total_chunks=1,
                tokens=estimate_tokens(serialized),
                content=serialized,
                source_files=[doc.relative_path for doc in documents],
            )
        ]

    rendered_pairs = [
        (doc.relative_path, _render_document_block(doc, fmt, opts.include_metadata))
        for doc in documents
    ]

    if not opts.max_tokens:
        if fmt == "xml":
            combined = "<documents>\n" + "\n".join(b for _, b in rendered_pairs) + "\n</documents>"
        else:
            combined = "\n\n---\n\n".join(b for _, b in rendered_pairs)
        return [
            ChunkResult(
                index=1,
                total_chunks=1,
                tokens=estimate_tokens(combined),
                content=combined,
                source_files=[p for p, _ in rendered_pairs],
            )
        ]

    raw_chunks: list[tuple[list[str], str]] = []
    cur_files: list[str] = []
    cur_blocks: list[str] = []
    cur_tokens = 0

    for rel_path, block in rendered_pairs:
        if fmt == "xml":
            # Never split serialized tags. Count the exact escaped and wrapped candidate.
            body = "\n\n".join([*cur_blocks, block])
            tokens = estimate_tokens(f"<documents>\n{body}\n</documents>")
            if cur_blocks and tokens > opts.max_tokens:
                raw_chunks.append((cur_files, "\n\n".join(cur_blocks)))
                cur_files, cur_blocks = [], []
                tokens = estimate_tokens(f"<documents>\n{block}\n</documents>")
            if tokens > opts.max_tokens:
                raise ValueError(
                    f"XML document {rel_path} needs {tokens} estimated tokens including the wrapper. "
                    "Increase or omit --max-tokens to keep the document intact."
                )
            cur_files.append(rel_path)
            cur_blocks.append(block)
            continue

        block_tokens = estimate_tokens(block)
        if block_tokens > opts.max_tokens:
            if cur_blocks:
                raw_chunks.append((cur_files, "\n\n".join(cur_blocks)))
                cur_files, cur_blocks, cur_tokens = [], [], 0
            for sub in chunk_markdown(block, opts.max_tokens):
                raw_chunks.append(([rel_path], sub))
            continue

        if cur_blocks and cur_tokens + block_tokens > opts.max_tokens:
            raw_chunks.append((cur_files, "\n\n".join(cur_blocks)))
            cur_files = [rel_path]
            cur_blocks = [block]
            cur_tokens = block_tokens
        else:
            cur_files.append(rel_path)
            cur_blocks.append(block)
            cur_tokens += block_tokens

    if cur_blocks:
        raw_chunks.append((cur_files, "\n\n".join(cur_blocks)))

    total = len(raw_chunks)
    results: list[ChunkResult] = []
    for idx, (files, content) in enumerate(raw_chunks, start=1):
        final_content = f"<documents>\n{content}\n</documents>" if fmt == "xml" else content
        results.append(
            ChunkResult(
                index=idx,
                total_chunks=total,
                tokens=estimate_tokens(final_content),
                content=final_content,
                source_files=files,
            )
        )
    return results


def discover_files(directory: Path, *, recursive: bool = True) -> list[Path]:
    """Discover supported files inside a directory, safely skipping symlinks and hidden/ignored folders."""
    root = directory.resolve()
    files: list[Path] = []
    iterator = root.rglob("*") if recursive else root.glob("*")
    for item in sorted(iterator):
        # Security: skip symlinks to prevent directory traversal outside root or symlink loops
        if item.is_symlink() or not item.is_file():
            continue
        try:
            rel = item.relative_to(root)
            resolved = item.resolve()
            if not resolved.is_relative_to(root):
                continue
        except ValueError:
            continue
        if any(part in IGNORED_DIRS or part.startswith(".") for part in rel.parts):
            continue
        if item.suffix.lower() in SUPPORTED_EXTENSIONS:
            files.append(item)
    return files


def pack_paths(
    paths: list[str | Path],
    *,
    options: PackOptions | None = None,
    base_dir: Path | None = None,
) -> PackResult:
    """Convert and pack a list of file paths into a unified PackResult."""
    opts = options or PackOptions()
    documents: list[DocumentResult] = []
    skipped: list[dict[str, str]] = []

    for raw_path in paths:
        file_path = Path(raw_path).expanduser().resolve()
        try:
            doc = convert_file(file_path, options=opts, base_dir=base_dir)
            documents.append(doc)
        except Exception as exc:  # noqa: BLE001
            skipped.append({"path": str(file_path), "reason": str(exc)})

    chunks = _build_chunks(documents, opts) if documents else []
    return PackResult(
        documents=documents,
        chunks=chunks,
        output_format=opts.output_format.lower(),
        skipped_files=skipped,
    )


def pack_directory(
    directory: str | Path,
    *,
    options: PackOptions | None = None,
) -> PackResult:
    """Recursively discover, clean, and pack all supported documents in a directory."""
    opts = options or PackOptions()
    root = Path(directory).expanduser().resolve()
    if not root.is_dir():
        raise NotADirectoryError(f"Directory not found: {root}")
    files = discover_files(root, recursive=opts.recursive)
    return pack_paths(files, options=opts, base_dir=root)
