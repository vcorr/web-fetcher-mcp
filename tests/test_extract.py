"""Unit tests for extraction logic — no network required."""
import pytest
from web_fetcher_mcp.extract import auto_extract, extract_readable, extract_fallback

PROSE_HTML = """
<html><body>
<nav><a href="/">Home</a></nav>
<article>
  <h1>Test Article</h1>
  <p>This is a paragraph with enough words to pass the threshold for readable extraction.
  It contains some interesting content about various topics that span multiple sentences
  and should be extracted cleanly by trafilatura without triggering the fallback path.</p>
  <p>A second paragraph adds more content to ensure the word count is comfortably above
  the eighty word minimum threshold that separates readable from fallback extraction.</p>
</article>
<footer>Footer content</footer>
</body></html>
"""

TABLE_HTML = """
<html><body>
<main>
  <h1>Product Specs</h1>
  <table>
    <tr><th>Feature</th><th>Value</th></tr>
    <tr><td>Battery</td><td>77.4 kWh</td></tr>
    <tr><td>Range</td><td>528 km</td></tr>
    <tr><td>Power</td><td>228 kW</td></tr>
  </table>
</main>
</body></html>
"""

MINIMAL_HTML = """
<html><body><p>Too short.</p></body></html>
"""


def test_readable_path_for_prose():
    md, mode = auto_extract(PROSE_HTML)
    assert mode == "readable"
    assert len(md.split()) > 20


def test_fallback_path_for_minimal_content():
    md, mode = auto_extract(MINIMAL_HTML)
    assert mode == "fallback_full"


def test_fallback_path_when_table_missing_from_readable():
    # TABLE_HTML has a <table>; if readable pass drops it, fallback should trigger
    md, mode = auto_extract(TABLE_HTML)
    # Either path should preserve the table data
    assert "Battery" in md
    assert "77.4 kWh" in md


def test_fallback_output_contains_table_syntax():
    md = extract_fallback(TABLE_HTML)
    # markdownify should produce GFM pipe tables
    assert "|" in md
    assert "Battery" in md


def test_fallback_strips_nav_and_footer():
    html = "<html><body><nav>NAV</nav><main><p>Content here.</p></main><footer>FOOT</footer></body></html>"
    md = extract_fallback(html)
    assert "NAV" not in md
    assert "FOOT" not in md
    assert "Content" in md
