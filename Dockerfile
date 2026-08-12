# Build with the digest-pinned development image, then copy only the installed
# package into the shell-free runtime image.
FROM cgr.dev/chainguard/python@sha256:de29e9059428580a3f6608431db3ea6e7e638075796dbff2541d156e1d7f344c AS build

USER root
WORKDIR /build

COPY pyproject.toml README.md LICENSE ./
COPY agent_eval ./agent_eval
RUN /usr/bin/python -m pip install \
    --no-cache-dir \
    --no-compile \
    --target /packages \
    .

FROM cgr.dev/chainguard/python@sha256:b9d4f6018fddd3261e8552679e7827f495585873869554823796df6e59aefc1d

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/packages

WORKDIR /app

COPY --from=build --chown=65532:65532 /packages /packages

# Ship the offline example so the image is runnable with no mounts or network:
#   docker run --rm -w /app/examples/support-bot agent-regression-harness:local run
COPY --chown=65532:65532 examples ./examples

# Default working directory for mounting your own project:
#   docker run --rm -v "$PWD":/work agent-regression-harness:local run
WORKDIR /work

USER 65532:65532

ENTRYPOINT ["/usr/bin/python", "-m", "agent_eval"]
CMD ["--help"]
