"""Smart text and Markdown cleaner optimized for CJK + English documents and LLMs."""

from __future__ import annotations

import re
from collections import Counter

_INVISIBLE_CHARS_RE = re.compile(r"[\u200b\u200c\u200d\ufeff\u00ad]")
# Control characters illegal in XML 1.0 (keep \t, \n, \r)
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_PAGE_NUMBER_RE = re.compile(
    r"^\s*(?:[-–—]\s*\d+\s*[-–—]|page\s+\d+(?:\s*(?:of|/)\s*\d+)?|"
    r"第\s*\d+\s*页(?:\s*/\s*共\s*\d+\s*页)?|\d+\s*/\s*\d+)\s*$",
    re.IGNORECASE,
)
_CJK_CHAR = r"\u4e00-\u9fff\u3400-\u4dbf\u3040-\u30ff\uac00-\ud7af"
_CJK_END_RE = re.compile(rf"[{_CJK_CHAR}，、；：（《「『]$")
_CJK_START_RE = re.compile(rf"^[{_CJK_CHAR}》」』）]")
_SENTENCE_END_RE = re.compile(r"[.!?。！？：:]$")
_BLOCK_PREFIX_RE = re.compile(r"^\s*(?:#{1,6}\s|[-*+]\s|\d+[.)、]\s|>\s|\||```|~~~)")


def strip_control_chars(text: str) -> str:
    """Remove invisible Unicode noise and illegal XML 1.0 control characters."""
    text = _INVISIBLE_CHARS_RE.sub("", text)
    return _CONTROL_CHARS_RE.sub("", text)


def _normalize_line_for_freq(line: str) -> str:
    """Normalize digits in candidate header/footer lines for repetition detection."""
    stripped = line.strip()
    if not stripped:
        return ""
    return re.sub(r"\d+", "#", stripped).lower()


def strip_repeated_headers_footers(pages: list[str], min_pages: int = 3) -> list[str]:
    """Remove repeated header/footer lines and standalone page numbers across PDF pages."""
    if not pages:
        return []

    split_pages = [page.splitlines() for page in pages]
    top_counter: Counter[str] = Counter()
    bottom_counter: Counter[str] = Counter()

    if len(split_pages) >= min_pages:
        for lines in split_pages:
            non_empty = [line for line in lines if line.strip()]
            if not non_empty:
                continue
            for line in non_empty[:3]:
                norm = _normalize_line_for_freq(line)
                if norm and len(norm) <= 120:
                    top_counter[norm] += 1
            for line in non_empty[-3:]:
                norm = _normalize_line_for_freq(line)
                if norm and len(norm) <= 120:
                    bottom_counter[norm] += 1

    threshold = max(min_pages, int(len(split_pages) * 0.6))
    repeated_tops = {k for k, v in top_counter.items() if v >= threshold}
    repeated_bottoms = {k for k, v in bottom_counter.items() if v >= threshold}

    cleaned_pages: list[str] = []
    for lines in split_pages:
        non_empty_indices = [idx for idx, line in enumerate(lines) if line.strip()]
        remove_indices: set[int] = set()

        for idx in non_empty_indices[:3]:
            raw = lines[idx]
            if _PAGE_NUMBER_RE.match(raw) or _normalize_line_for_freq(raw) in repeated_tops:
                remove_indices.add(idx)

        for idx in non_empty_indices[-3:]:
            raw = lines[idx]
            if _PAGE_NUMBER_RE.match(raw) or _normalize_line_for_freq(raw) in repeated_bottoms:
                remove_indices.add(idx)

        kept = [line for idx, line in enumerate(lines) if idx not in remove_indices]
        cleaned_pages.append("\n".join(kept))

    return cleaned_pages


def heal_broken_line_breaks(text: str) -> str:
    """Repair mid-sentence line breaks common in PDF extraction while preserving Markdown blocks."""
    lines = text.splitlines()
    result: list[str] = []
    in_code_block = False

    for raw_line in lines:
        stripped = raw_line.strip()
        if stripped.startswith(("```", "~~~")):
            in_code_block = not in_code_block
            result.append(raw_line.rstrip())
            continue

        if in_code_block:
            result.append(raw_line.rstrip())
            continue

        if not stripped:
            result.append("")
            continue

        if not result or not result[-1]:
            result.append(stripped)
            continue

        prev = result[-1]
        if _BLOCK_PREFIX_RE.match(prev) or _BLOCK_PREFIX_RE.match(stripped):
            result.append(stripped)
            continue

        if _SENTENCE_END_RE.search(prev):
            result.append(stripped)
            continue

        # Hyphenated English line break: "inter-\nnational" -> "international"
        if prev.endswith("-") and len(prev) > 1 and prev[-2].isalpha() and stripped[0].islower():
            result[-1] = prev[:-1] + stripped
            continue

        # CJK mid-sentence line break: join without extra space
        if _CJK_END_RE.search(prev) and _CJK_START_RE.search(stripped):
            result[-1] = prev + stripped
            continue

        # English/mixed mid-sentence continuation
        if prev[-1].isalnum() and (stripped[0].islower() or stripped[0].isdigit()):
            result[-1] = f"{prev} {stripped}"
            continue

        result.append(stripped)

    return "\n".join(result)


def clean_text(text: str, *, heal_line_breaks: bool = True) -> str:
    """Normalize whitespace, strip invisible/control chars, and optionally heal broken line breaks."""
    if not text:
        return ""

    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = strip_control_chars(normalized)
    normalized = normalized.replace("\u00a0", " ").replace("\u3000", " ")

    lines = []
    for line in normalized.splitlines():
        if _PAGE_NUMBER_RE.match(line):
            continue
        lines.append(re.sub(r"[ \t]+$", "", line))
    normalized = "\n".join(lines)

    if heal_line_breaks:
        normalized = heal_broken_line_breaks(normalized)

    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def clean_pages(
    pages: list[str],
    *,
    strip_headers_footers: bool = True,
    heal_line_breaks: bool = True,
) -> str:
    """Clean a list of extracted document pages and join them cleanly."""
    sanitized_pages = [strip_control_chars(p) for p in pages]
    processed = strip_repeated_headers_footers(sanitized_pages) if strip_headers_footers else sanitized_pages
    joined = "\n\n".join(p.strip() for p in processed if p and p.strip())
    return clean_text(joined, heal_line_breaks=heal_line_breaks)
