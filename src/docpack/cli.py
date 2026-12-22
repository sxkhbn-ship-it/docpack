"""Command-line interface for docpack (human-friendly and AI-agent `--json` ready)."""

from __future__ import annotations

import json
from pathlib import Path

import click

from . import __version__
from .models import PackOptions
from .packer import convert_file, pack_directory, pack_paths


@click.group()
@click.version_option(version=__version__, prog_name="docpack")
def main() -> None:
    """docpack: Pack and clean local documents into AI-ready Markdown, JSON, or XML."""


@main.command()
@click.argument("file_path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("-o", "--output", type=click.Path(path_type=Path), default=None, help="Output file path.")
@click.option("--no-clean", is_flag=True, help="Disable smart cleaning.")
@click.option("--json", "as_json", is_flag=True, help="Output structured JSON for scripts and AI agents.")
def convert(file_path: Path, output: Path | None, no_clean: bool, as_json: bool) -> None:
    """Convert and clean a single document (PDF, DOCX, XLSX, PPTX, HTML, CSV, TXT)."""
    opts = PackOptions(clean=not no_clean)
    try:
        doc = convert_file(file_path, options=opts)
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        payload = json.dumps(doc.to_dict(), ensure_ascii=False, indent=2)
        if output:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(payload, encoding="utf-8")
        else:
            click.echo(payload)
        return

    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(doc.markdown, encoding="utf-8")
        click.echo(
            f"Saved {output} ({doc.clean_tokens} tokens, saved {doc.tokens_saved} / {doc.reduction_pct}%)"
        )
    else:
        click.echo(doc.markdown)


@main.command()
@click.argument("target", type=click.Path(exists=True, path_type=Path))
@click.option(
    "-f",
    "--format",
    "output_format",
    type=click.Choice(["markdown", "json", "xml"], case_sensitive=False),
    default="markdown",
    show_default=True,
    help="Output serialization format.",
)
@click.option("--max-tokens", type=int, default=None, help="Split output into chunks under this token budget.")
@click.option("-o", "--output", type=click.Path(path_type=Path), default=None, help="Output file or directory.")
@click.option("--no-recursive", is_flag=True, help="Only scan top-level directory.")
@click.option("--no-clean", is_flag=True, help="Disable smart text cleaning.")
@click.option("--json", "as_json", is_flag=True, help="Print full structured JSON report to stdout.")
def pack(
    target: Path,
    output_format: str,
    max_tokens: int | None,
    output: Path | None,
    no_recursive: bool,
    no_clean: bool,
    as_json: bool,
) -> None:
    """Pack a directory or file into clean, token-budgeted AI context."""
    if max_tokens is not None and max_tokens <= 0:
        raise click.BadParameter("must be a positive integer", param_hint="--max-tokens")

    opts = PackOptions(
        clean=not no_clean,
        output_format=output_format.lower(),
        max_tokens=max_tokens,
        recursive=not no_recursive,
    )
    try:
        result = pack_directory(target, options=opts) if target.is_dir() else pack_paths([target], options=opts)
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc

    if output:
        ext = {"markdown": ".md", "json": ".json", "xml": ".xml"}[opts.output_format]
        if len(result.chunks) == 1 and output.suffix:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(result.chunks[0].content, encoding="utf-8")
        else:
            output.mkdir(parents=True, exist_ok=True)
            for chunk in result.chunks:
                chunk_file = output / f"chunk_{chunk.index:03d}{ext}"
                chunk_file.write_text(chunk.content, encoding="utf-8")

    if as_json:
        click.echo(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        return

    if output:
        click.echo(
            f"Packed {len(result.documents)} files into {len(result.chunks)} chunk(s) at {output} "
            f"({result.total_clean_tokens} tokens, saved {result.total_tokens_saved} / {result.reduction_pct}%)."
        )
    elif len(result.chunks) > 1:
        raise click.ClickException(
            "Packing produced multiple chunks. Use -o <directory> or --json to keep all chunks."
        )
    elif result.chunks:
        click.echo(result.chunks[0].content)
    else:
        raise click.ClickException("No supported documents found.")


@main.command()
@click.argument("target", type=click.Path(exists=True, path_type=Path))
@click.option("--json", "as_json", is_flag=True, help="Output inspection summary as JSON.")
def inspect(target: Path, as_json: bool) -> None:
    """Inspect files and estimate raw vs. cleaned token counts without writing files."""
    opts = PackOptions()
    try:
        result = pack_directory(target, options=opts) if target.is_dir() else pack_paths([target], options=opts)
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc

    summary = {
        "target": str(target.resolve()),
        "file_count": len(result.documents),
        "total_raw_tokens": result.total_raw_tokens,
        "total_clean_tokens": result.total_clean_tokens,
        "total_tokens_saved": result.total_tokens_saved,
        "reduction_pct": result.reduction_pct,
        "files": [
            {
                "path": d.relative_path,
                "type": d.file_type,
                "raw_tokens": d.raw_tokens,
                "clean_tokens": d.clean_tokens,
                "reduction_pct": d.reduction_pct,
            }
            for d in result.documents
        ],
        "skipped_files": result.skipped_files,
    }

    if as_json:
        click.echo(json.dumps(summary, ensure_ascii=False, indent=2))
        return

    click.echo(f"Target: {summary['target']}")
    click.echo(
        f"Files: {summary['file_count']} | Raw: {summary['total_raw_tokens']} tokens | "
        f"Clean: {summary['total_clean_tokens']} tokens | Saved: {summary['reduction_pct']}%"
    )
    for item in summary["files"]:
        click.echo(
            f"  - {item['path']} [{item['type']}]: {item['clean_tokens']} tokens (saved {item['reduction_pct']}%)"
        )


@main.command()
@click.option("--host", default="127.0.0.1", show_default=True, help="Bind host.")
@click.option("--port", default=8765, show_default=True, type=int, help="Bind port.")
def ui(host: str, port: int) -> None:
    """Launch the local drag-and-drop Web UI (requires `pip install docpack-ai[web]`)."""
    try:
        from .web import run_server
    except ImportError as exc:
        raise click.ClickException(
            'Web UI dependencies not installed. Run: pip install "docpack-ai[web]"'
        ) from exc

    run_server(host=host, port=port)


@main.command()
def mcp() -> None:
    """Start the zero-dependency stdio MCP Server for Claude, Cursor, and Gemini CLI."""
    from .mcp_server import run_stdio_server

    run_stdio_server()
