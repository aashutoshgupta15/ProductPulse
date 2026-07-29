FROM python:3.9-slim

WORKDIR /app

# Install system utilities if needed
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the frontend, backend (for DB connection) and engine folders
COPY frontend/ /app/frontend/
COPY backend/ /app/backend/
COPY engine/ /app/engine/

EXPOSE 8501

ENV PYTHONPATH=/app

# Setup Streamlit config to avoid standard prompt questions
RUN mkdir -p /root/.streamlit
RUN echo "[server]\nheadless = true\nport = 8501\nenableCORS = false\n" > /root/.streamlit/config.toml

CMD ["streamlit", "run", "frontend/app.py", "--server.port=8501", "--server.address=0.0.0.0"]
