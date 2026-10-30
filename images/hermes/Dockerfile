# syntax=docker/dockerfile:1
# AlphaSeek Hermes image: upstream Hermes plus the a7k skill, intents, tools,
# and extra Python packages (flamepy). Build from the repository root:
#   docker build -f images/hermes/Dockerfile -t REGISTRY/a7k-hermes:TAG .
ARG HERMES_IMAGE=nousresearch/hermes-agent:latest
FROM ghcr.io/astral-sh/uv:0.5.31 AS uv

FROM ${HERMES_IMAGE}
USER root

# Extra Python packages for Hermes itself (the flame tools). The sealed Hermes venv is not written
# to; packages go into their own directory that PYTHONPATH exposes. Unpinned: each build takes the
# newest release, and the installed versions are printed in the build log.
ARG PYTHON_PACKAGES="flamepy"
RUN --mount=from=uv,source=/uv,target=/usr/local/bin/uv \
    uv pip install --quiet --python /opt/hermes/.venv/bin/python \
      --target /opt/alphaseek/pylibs ${PYTHON_PACKAGES} \
 && ls /opt/alphaseek/pylibs | grep -i '\.dist-info$'

COPY skills /opt/alphaseek/skills
COPY intents /opt/alphaseek/intents
COPY tools /opt/alphaseek/tools
COPY images/hermes/run-intent.sh /opt/alphaseek/bin/run-intent
RUN chmod 0755 /opt/alphaseek/bin/run-intent

ENV ALPHASEEK_ROOT=/opt/alphaseek \
    PYTHONPATH=/opt/alphaseek/pylibs
# Keep the upstream ENTRYPOINT: it bootstraps /opt/data and drops to the hermes user.
