"""Unit tests for smart text cleaning and header/footer stripping."""

from docpack.cleaner import clean_pages, clean_text, strip_repeated_headers_footers


def test_strip_repeated_headers_and_footers() -> None:
    pages = [
        "Acme Confidential Report\nChapter 1\nBody text one.\nPage 1 of 4",
        "Acme Confidential Report\nChapter 2\nBody text two.\nPage 2 of 4",
        "Acme Confidential Report\nChapter 3\nBody text three.\nPage 3 of 4",
        "Acme Confidential Report\nChapter 4\nBody text four.\nPage 4 of 4",
    ]
    cleaned = strip_repeated_headers_footers(pages)
    combined = "\n".join(cleaned)
    assert "Acme Confidential Report" not in combined
    assert "Page 1 of 4" not in combined
    assert "Body text three." in combined


def test_heal_cjk_and_english_broken_line_breaks() -> None:
    raw = (
        "这是一段被错误拆分的中文\n句子，应该被自动拼接。\n\n"
        "This is an inter-\nnational standard.\n\n"
        "# Heading Must Stay\n- Bullet one\n- Bullet two\n\n"
        "```python\nx = 1\ny = 2\n```"
    )
    cleaned = clean_text(raw)
    assert "这是一段被错误拆分的中文句子，应该被自动拼接。" in cleaned
    assert "international standard." in cleaned
    assert "# Heading Must Stay\n- Bullet one\n- Bullet two" in cleaned
    assert "```python\nx = 1\ny = 2\n```" in cleaned


def test_clean_pages_removes_invisible_chars_and_excess_blank_lines() -> None:
    pages = ["Hello\u200bWorld\n\n\n\n\n- 12 -\nNext line."]
    cleaned = clean_pages(pages)
    assert "\u200b" not in cleaned
    assert "- 12 -" not in cleaned
    assert "\n\n\n" not in cleaned

def test_strip_three_line_repeated_footers() -> None:
    """Repeated 3-line footers (incl. ACME board-package line) must be fully removed."""
    footer = (
        "ACME Corp · Confidential · Printed for board package\n"
        "https://intranet.acme.example/q3\n"
        "— {n} —"
    )
    pages = [
        f"Title A\nBody paragraph alpha.\n\n{footer.format(n=1)}",
        f"Title B\nBody paragraph beta.\n\n{footer.format(n=2)}",
        f"Title C\nBody paragraph gamma.\n\n{footer.format(n=3)}",
        f"Title D\nBody paragraph delta.\n\n{footer.format(n=4)}",
    ]
    cleaned = strip_repeated_headers_footers(pages)
    combined = "\n".join(cleaned)
    assert "ACME Corp · Confidential · Printed for board package" not in combined
    assert "intranet.acme.example" not in combined
    assert "— 1 —" not in combined
    assert "— 2 —" not in combined
    assert "Body paragraph gamma." in combined
    # Also via clean_pages end-to-end
    e2e = clean_pages(pages)
    assert "Printed for board package" not in e2e
    assert "Body paragraph alpha." in e2e
