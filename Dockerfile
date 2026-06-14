# Alphaseek - AI Assistant with Flame Runtime
# Multi-stage build for optimized image size

FROM python:3.12-slim AS builder

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv

COPY pyproject.toml README.md ./
COPY alphaseek/ alphaseek/
COPY webhub/ webhub/

RUN uv pip install --system --no-cache .

FROM python:3.12-slim AS runtime

WORKDIR /app

COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin/alphaseek /usr/local/bin/alphaseek
COPY --from=builder /usr/local/bin/webhub /usr/local/bin/webhub

COPY pyproject.toml README.md ./
COPY alphaseek/ alphaseek/
COPY webhub/ webhub/

RUN mkdir -p /root/.alphaseek/sessions /root/.alphaseek/logs

ENV PYTHONUNBUFFERED=1
ENV ALPHASEEK_DATA_DIR=/root/.alphaseek/sessions
ENV ALPHASEEK_LOG_DIR=/root/.alphaseek/logs

VOLUME ["/root/.alphaseek"]

CMD ["alphaseek"]
