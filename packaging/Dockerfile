# Multi-stage image for the Euclyd toolchain sandbox.
#   docker build -f packaging/Dockerfile --target runtime .
#   docker build -f packaging/Dockerfile --target dev .
# The default final stage is the development image.

FROM ubuntu:24.04 AS builder
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential cmake ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY src ./src
COPY tests ./tests
COPY LICENSE README.md ./
RUN cmake -S src -B /tmp/build -DCMAKE_BUILD_TYPE=Release \
    && cmake --build /tmp/build -j"$(nproc)" \
    && cmake --install /tmp/build --prefix /opt/euclyd

FROM ubuntu:24.04 AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=builder /opt/euclyd /opt/euclyd
ENV PATH="/opt/euclyd/bin:${PATH}" \
    LD_LIBRARY_PATH="/opt/euclyd/lib" \
    EUCLYD_HOME=/opt/euclyd
WORKDIR /work
ENTRYPOINT ["euclyd-compiler"]

FROM ubuntu:24.04 AS dev
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential cmake python3 python3-pip python3-venv \
        git ca-certificates pkg-config \
    && rm -rf /var/lib/apt/lists/*
COPY --from=builder /opt/euclyd /opt/euclyd
WORKDIR /src
COPY src ./src
COPY sdk ./sdk
COPY devtools ./devtools
COPY ai-agents ./ai-agents
COPY tests ./tests
COPY docs ./docs
COPY pyproject.toml .flake8 README.md LICENSE ./
COPY packaging/scripts ./packaging/scripts
RUN python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --upgrade pip \
    && /opt/venv/bin/pip install -e sdk -r sdk/requirements.txt
ENV PATH="/opt/euclyd/bin:/opt/venv/bin:${PATH}" \
    LD_LIBRARY_PATH="/opt/euclyd/lib" \
    EUCLYD_HOME=/opt/euclyd
CMD ["bash"]
