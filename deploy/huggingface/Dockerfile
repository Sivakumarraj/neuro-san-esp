# The recorded comparison behind a public URL, in one process.
#
# Hugging Face Spaces is the target because it is free, gives a real URL, holds
# the provider key as a secret rather than in the image, and runs a long-lived
# container -- a multi-hop agent question takes ~40s, which rules out most
# serverless hosts.
FROM scratch AS source
WORKDIR /app
COPY requirements.lock pyproject.toml README.md ./
COPY esp ./esp
COPY apps ./apps
COPY scripts/offline_search.py ./scripts/
COPY registries ./registries
COPY results ./results
COPY tests/fixtures ./tests/fixtures

FROM python:3.12-slim

# The upstream Pillow source pin requires native headers during the build.
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev libjpeg62-turbo-dev zlib1g-dev libfreetype6-dev && rm -rf /var/lib/apt/lists/*


ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    AGENT_TOOL_PATH=/app \
    ESP_STATE=/app/state \
    PORT=7860 \
    ESP_WEB_HOST=0.0.0.0 \
    ESP_WEB_REPLAY_ONLY=1 \
    ESP_WEB_SPEND_FILE=/app/state/web_spend.json \
    ESP_WEB_TRUST_PROXY=true

WORKDIR /app
# Keep the runtime layer together for builders that copy a full filesystem
# between layers. Enterprise builders can supply their CA as a build secret.
RUN --mount=type=bind,from=source,source=/app,target=/src \
    --mount=type=secret,id=esp_ca \
    cp -a /src/. /app/ \
    && if [ -f /run/secrets/esp_ca ]; then export PIP_CERT=/run/secrets/esp_ca; fi \
    && export PIP_NO_COMPILE=1 \
    && python -m pip install --no-cache-dir --upgrade pip==26.3.1 \
    && pip install --no-cache-dir -r requirements.lock \
    && apt-get purge -y gcc libc6-dev libjpeg62-turbo-dev zlib1g-dev libfreetype6-dev \
    && pip install --no-cache-dir --no-deps . \
    && useradd -m -u 1000 user \
    && mkdir -p /app/state /app/.esp-networks \
    && chown -R user:user /app
USER user

EXPOSE 7860
HEALTHCHECK --interval=60s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:7860/health')"

CMD ["python", "apps/web/serve.py"]
