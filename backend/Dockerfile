# Use exact Python version for consistency
FROM python:3.12.10-slim

# Set working directory inside container
WORKDIR /backend

# Preinstall system dependencies (if needed)
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first (use layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install --no-cache-dir fast-langdetect

RUN pip install --no-cache-dir logger
RUN pip install --no-cache-dir azure-storage-blob
RUN pip install --no-cache-dir azure-cognitiveservices-speech
RUN pip install --no-cache-dir -r requirements.txt

# Copy the full app
COPY . .
# Run model weight download command
RUN python agent.py download-files


# Expose the port your API listens on (adjust as needed)
EXPOSE 8000

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Start the app with Uvicorn (for FastAPI)
CMD ["uvicorn", "api_server:app", "--host", "0.0.0.0", "--port", "8000"]

