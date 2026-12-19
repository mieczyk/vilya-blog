FROM python:3.12-slim

# Install uv binary.
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# Install packages and remove local lists of packages downloaded by `apt update`
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install dependencies
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Copy the application
COPY app/ ./app

# No buffering for stdout and stderr output
ENV PYTHONUNBUFFERED=1

# Run the application
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "80"]