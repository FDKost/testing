FROM python:3.12-slim

# ── System deps ────────────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
        git \
        nodejs \
        npm \
    && rm -rf /var/lib/apt/lists/*

# ── Python deps ────────────────────────────────────────
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Playwright browsers ────────────────────────────────
RUN playwright install chromium --with-deps

# ── App source ─────────────────────────────────────────
COPY . .

ENTRYPOINT ["python", "run.py"]
