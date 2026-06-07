# web-fetcher-mcp

FastAPI + FastMCP server that renders web pages in headless Chromium and returns clean Markdown. Exposes a single MCP tool (`read_url`) for Claude to fetch JavaScript-rendered pages.

## Architecture

```
Claude  --MCP (HTTP)-->  FastAPI app  -->  Playwright (headless Chromium)
                              |                      |
                        auth middleware        rendered HTML
                              |                      |
                         /mcp (FastMCP)    extraction pipeline
                         /read_url (REST)  (trafilatura readable;
                         /health           markdownify fallback)
                                                     |
                                              Markdown + metadata
```

- **`mcp_server.py`** — FastMCP instance, `read_url` tool, browser lifespan
- **`browser.py`** — Playwright render engine with §5.1 wait strategy
- **`extract.py`** — Two-pass auto-extraction (readable → fallback)
- **`metadata.py`** — OG tags + JSON-LD from raw HTML
- **`ssrf.py`** — DNS-rebinding-safe SSRF guard
- **`auth.py`** — `X-API-Key` middleware
- **`config.py`** — `WEB_FETCHER_*` env vars via pydantic-settings

## Local dev

```bash
pip install -e ".[dev]"
playwright install chromium

WEB_FETCHER_API_KEY=dev uvicorn web_fetcher_mcp.app:app --reload
# MCP endpoint: http://localhost:8000/mcp
# REST smoke:   curl -H "X-API-Key: dev" -X POST http://localhost:8000/read_url \
#                 -H "Content-Type: application/json" \
#                 -d '{"url":"https://en.wikipedia.org/wiki/Kia_EV6"}'
```

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `WEB_FETCHER_API_KEY` | `""` (allow all) | API key for `X-API-Key` header auth |
| `WEB_FETCHER_MAX_MARKDOWN_WORDS` | `50000` | Truncation cap |
| `WEB_FETCHER_FALLBACK_WORD_THRESHOLD` | `50` | Min words before fallback triggers |
| `WEB_FETCHER_LOG_LEVEL` | `INFO` | Log level |

## Tests

```bash
# Unit + integration (no network needed)
pytest tests/ -v

# E2e corpus tests against a live server
pytest tests/test_corpus_e2e.py --base-url http://localhost:8080 --api-key dev
pytest tests/test_corpus_e2e.py --base-url https://<cloud-run-url> --api-key <key>
```

## Docker

```bash
docker build -t web-fetcher-mcp .
docker run -p 8080:8080 -e WEB_FETCHER_API_KEY=dev web-fetcher-mcp
```

## Deploy to Cloud Run

```bash
export GCLOUD_PROJECT=your-project-id
export WEB_FETCHER_API_KEY=your-secret-key
export ARTIFACT_REPO=web-fetcher-mcp   # Artifact Registry repo name
bash deploy.sh
```

Flags used: `--min-instances=0`, `--concurrency=1`, `--memory=2Gi`, `--region=europe-north1`.

## Claude connector

Add to Claude settings (replace URL and key):

```json
{
  "mcpServers": {
    "web-fetcher": {
      "url": "https://<service>-<hash>.europe-north1.run.app/mcp",
      "headers": {
        "X-API-Key": "<your-key>"
      }
    }
  }
}
```

## Test corpus (§9)

| # | URL constant | Tests |
|---|---|---|
| 1 | `PROSE_ARTICLE` | Readable extraction, word count |
| 2 | `NETTIAUTO_LISTING` | Table preservation (pipe-table in markdown) |
| 3 | `VERKKOKAUPPA_PRODUCT` | JS render wait + metadata (price/title from OG/JSON-LD) |
| 4 | `BOT_PROTECTED` | Graceful structured error (xfail) |

Replace stand-in URLs in `tests/corpus.py` with exact URLs before Phase 4 e2e validation.

## Measured latency (fill in after Phase 4)

| Scenario | Instance state | Elapsed |
|---|---|---|
| Prose article | Warm | — |
| Verkkokauppa SPA | Warm | — |
| Cold start | Cold | — |
