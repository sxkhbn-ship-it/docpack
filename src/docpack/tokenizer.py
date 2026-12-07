"""Fast offline CJK + English token estimator and semantic Markdown chunker."""

from __future__ import annotations

import re

_CJK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf\u3040-\u30ff\uac00-\ud7af]")
_WORD_RE = re.compile(r"[A-Za-z0-9_]+|[^\sA-Za-z0-9_\u4e00-\u9fff\u3400-\u4dbf\u3040-\u30ff\uac00-\ud7af]")

try:
    import tiktoken  # type: ignore[import-not-found]

    _ENCODING = tiktoken.get_encoding("cl100k_base")
except Exception:  # noqa: BLE001  # pragma: no cover - optional dependency
    _ENCODING = None


def estimate_tokens(text: str) -> int:
    """Estimate LLM tokens accurately offline.

    Uses `tiktoken` (cl100k_base) when installed; otherwise falls back to a fast
    zero-dependency heuristic calibrated for mixed CJK and English text.
    """
    if not text:
        return 0
    if _ENCODING is not None:
        return len(_ENCODING.encode(text))

    cjk_chars = len(_CJK_RE.findall(text))
    non_cjk = _CJK_RE.sub(" ", text)
    other_tokens = 0
    for token in _WORD_RE.findall(non_cjk):
        if len(token) <= 4:
            other_tokens += 1
        else:
            other_tokens += max(1, (len(token) + 3) // 4)
    return max(1, round(cjk_chars * 0.75 + other_tokens))


def _split_oversized_line(line: str, max_tokens: int) -> list[str]:
    """Guarantee that even a single huge line (e.g. minified JSON) fits within max_tokens."""
    if estimate_tokens(line) <= max_tokens:
        return [line]

    pieces: list[str] = []
    start = 0
    n = len(line)
    # Initial conservative character window, then binary/linear refine
    while start < n:
        low = 1
        high = n - start
        best = 1
        while low <= high:
            mid = (low + high) // 2
            if estimate_tokens(line[start : start + mid]) <= max_tokens:
                best = mid
                low = mid + 1
            else:
                high = mid - 1
        pieces.append(line[start : start + best])
        start += best
    return pieces


def chunk_markdown(text: str, max_tokens: int) -> list[str]:
    """Split Markdown into semantic chunks that strictly stay within `max_tokens`.

    Prefers splitting on paragraph boundaries, then line boundaries, and finally
    character boundaries for single oversized lines.
    """
    if max_tokens <= 0:
        raise ValueError("max_tokens must be a positive integer.")
    if not text.strip():
        return []
    if estimate_tokens(text) <= max_tokens:
        return [text]

    paragraphs = re.split(r"\n{2,}", text.strip())
    chunks: list[str] = []
    current_parts: list[str] = []
    current_tokens = 0

    for para in paragraphs:
        para_tokens = estimate_tokens(para)

        if para_tokens > max_tokens:
            if current_parts:
                chunks.append("\n\n".join(current_parts))
                current_parts = []
                current_tokens = 0

            line_buf: list[str] = []
            line_tokens = 0
            for line in para.splitlines():
                t = estimate_tokens(line)
                if t > max_tokens:
                    if line_buf:
                        chunks.append("\n".join(line_buf))
                        line_buf = []
                        line_tokens = 0
                    chunks.extend(_split_oversized_line(line, max_tokens))
                    continue

                if line_buf and line_tokens + t > max_tokens:
                    chunks.append("\n".join(line_buf))
                    line_buf = [line]
                    line_tokens = t
                else:
                    line_buf.append(line)
                    line_tokens += t
            if line_buf:
                chunks.append("\n".join(line_buf))
            continue

        if current_parts and current_tokens + para_tokens > max_tokens:
            chunks.append("\n\n".join(current_parts))
            current_parts = [para]
            current_tokens = para_tokens
        else:
            current_parts.append(para)
            current_tokens += para_tokens

    if current_parts:
        chunks.append("\n\n".join(current_parts))

    return chunks
