FROM mcr.microsoft.com/playwright/python:v1.51.0-noble

WORKDIR /app

COPY pyproject.toml ./
COPY src/ ./src/

RUN pip install --no-cache-dir -e . && \
    playwright install chromium --with-deps

ENV PORT=8080
ENV PYTHONUNBUFFERED=1

CMD ["uvicorn", "web_fetcher_mcp.app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
