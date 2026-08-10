# agent-eval has zero runtime dependencies, so the image is tiny and the build
# is just "install the package".
FROM python:3.12-slim

ARG PIP_VERSION=26.2.1
ENV PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY agent_eval ./agent_eval
RUN python -m pip install --no-cache-dir --upgrade "pip==${PIP_VERSION}"
RUN python -m pip install --no-cache-dir .

# Ship the offline example so the image is runnable with no mounts or API keys:
#   docker run --rm -w /app/examples/support-bot agent-eval run
COPY examples ./examples

# Default working directory for mounting your own project:
#   docker run --rm -v "$PWD":/work agent-eval run
WORKDIR /work

ENTRYPOINT ["agent-eval"]
CMD ["--help"]
