FROM python:3.12-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv (fast Python package installer)
RUN curl -LsSf https://astral.sh/uv/install.sh | sh
ENV PATH="/root/.local/bin:$PATH"

# Copy project files
COPY pyproject.toml .
COPY README.md .
COPY main.py .
COPY agents/ ./agents/
COPY app/ ./app/
COPY config/ ./config/
COPY digital_twin/ ./digital_twin/
COPY streaming/ ./streaming/
COPY tools/ ./tools/

# Create necessary directories
RUN mkdir -p data/raw runtime/windows

# Install dependencies using uv
RUN uv pip install --system -e .

# Expose Streamlit port (avoiding 8501, using 8080)
EXPOSE 8080

# Set environment variables
ENV STREAMLIT_SERVER_PORT=8080
ENV STREAMLIT_SERVER_ADDRESS=0.0.0.0
ENV STREAMLIT_SERVER_HEADLESS=true
ENV STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

# Run Streamlit app
CMD ["uv", "run", "streamlit", "run", "app/streamlit_app.py", "--server.port=8080", "--server.address=0.0.0.0"]
