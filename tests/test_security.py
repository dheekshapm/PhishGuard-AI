"""Unit tests for URL validation, defanging, hashing, and CSV upload security."""

from __future__ import annotations

from pathlib import Path

from src.security import (
    defang_url,
    hash_url,
    sanitize_csv_cell,
    validate_batch_csv,
    validate_url,
)


def test_validate_url_accepts_valid_http_and_https() -> None:
    res = validate_url("https://example.com/login?next=home")
    assert res.is_valid is True
    assert res.scheme == "https"
    assert res.hostname == "example.com"


def test_validate_url_rejects_unsafe_and_malformed_inputs() -> None:
    for bad in [
        "",
        "   ",
        "javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "file:///etc/passwd",
        "example.com/no-scheme",
        "https://example.com/bad\nline",
        "https://example.com/space here",
        "https://" + ("a" * 2100) + ".com",
    ]:
        res = validate_url(bad)
        assert res.is_valid is False, f"Expected rejection for {bad!r}"


def test_defang_and_hash_url() -> None:
    url = "https://login.example.com/verify"
    defanged = defang_url(url)
    assert "hxxps://" in defanged
    assert "[.]" in defanged
    assert len(hash_url(url)) == 64


def test_csv_formula_sanitization() -> None:
    assert sanitize_csv_cell("=CMD('calc')") == "'=CMD('calc')"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("https://example.com") == "https://example.com"


def test_validate_batch_csv_guards(tmp_path: Path) -> None:
    txt_file = tmp_path / "urls.txt"
    txt_file.write_text("url\nhttps://example.com\n", encoding="utf-8")
    ok, _, _ = validate_batch_csv(txt_file)
    assert ok is False

    bad_col = tmp_path / "no_url_col.csv"
    bad_col.write_text("link\nhttps://example.com\n", encoding="utf-8")
    ok, msg, _ = validate_batch_csv(bad_col)
    assert ok is False
    assert "url" in msg.lower()

    good_csv = tmp_path / "valid.csv"
    good_csv.write_text("URL\nhttps://example.com\nhttp://example.org/test\n", encoding="utf-8")
    ok, _, df = validate_batch_csv(good_csv, max_rows=5)
    assert ok is True
    assert df is not None
    assert len(df) == 2

    ok_over, msg_over, _ = validate_batch_csv(good_csv, max_rows=1)
    assert ok_over is False
    assert "exceeding" in msg_over.lower()
