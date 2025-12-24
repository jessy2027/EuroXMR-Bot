FROM python:3.12-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy bot code
COPY euroxmr_bot.py .

# Create data directory for database
RUN mkdir -p /data

# Set environment variable for database path
ENV DATABASE_PATH=/data/euroxmr.db

CMD ["python", "euroxmr_bot.py"]
