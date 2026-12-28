FROM ghcr.io/astral-sh/uv:python3.11-bookworm-slim

WORKDIR /app

# Compile bytecode for faster cold starts; copy deps instead of symlinking
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    HOST=0.0.0.0

# Install dependencies first so this layer is cached unless lockfile changes
COPY uv.lock pyproject.toml README.md ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

# Copy application source
COPY ./1337ft ./1337ft

EXPOSE 8008

CMD ["uv", "run", "--no-dev", "python", "-m", "1337ft"]
