# syntax=docker/dockerfile:1
# AlphaSeek MCP servers (sr1 and crawler) in one image. Build with this directory as the context:
#   docker build -t REGISTRY/a7k-mcps:TAG mcps
# Each Deployment picks its server with a command: python /app/sr1/server.py or python /app/crawler/server.py.
FROM python:3.12-slim

# The servers embed flamepy.app, so the image carries flamepy and datasets itself. The packages the
# Flame executors need (vLLM and torch for sr1; requests, markitdown, trafilatura for the crawler) are
# listed in each server's pyproject.toml and installed by Flame on the executors, not here.
RUN pip install --no-cache-dir "mcp>=1.9,<2" uvicorn "flamepy>=0.7.0" datasets \
 && useradd --create-home --uid 10001 mcp \
 && mkdir /data && chown mcp /data

# flamepy.app packages the server's own directory and uploads it to Flame, so each server runs with
# its directory as the working directory (server.py enforces it).
WORKDIR /app
COPY sr1 sr1
COPY crawler crawler

USER mcp
ENV ALPHASEEK_STATE_DIR=/data HF_HOME=/data/.cache/huggingface HOME=/home/mcp
EXPOSE 8080
CMD ["python", "/app/sr1/server.py"]
