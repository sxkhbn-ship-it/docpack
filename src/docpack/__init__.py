"""docpack: Lightweight, 100% offline document cleaner and packer for LLMs and Obsidian."""

from .cleaner import clean_pages, clean_text
from .models import ChunkResult, DocumentResult, PackOptions, PackResult
from .packer import convert_file, pack_directory, pack_paths
from .parsers import SUPPORTED_EXTENSIONS
from .tokenizer import chunk_markdown, estimate_tokens

__version__ = "0.1.0"

__all__ = [
    "SUPPORTED_EXTENSIONS",
    "ChunkResult",
    "DocumentResult",
    "PackOptions",
    "PackResult",
    "__version__",
    "chunk_markdown",
    "clean_pages",
    "clean_text",
    "convert_file",
    "estimate_tokens",
    "pack_directory",
    "pack_paths",
]
