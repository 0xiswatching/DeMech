
FROM python:3.11-slim

WORKDIR /app

# System deps (optional: git, build tools if you extend later)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy repo
COPY . /app

# Install Python deps for coordinator and edge agent
RUN pip install --upgrade pip \
    && pip install -r coordinator/requirements.txt \
    && pip install -r edge_agent/requirements.txt

ENV COORDINATOR_DB_PATH=/data/coordinator.db
VOLUME ["/data"]

EXPOSE 7000

# Default command runs the coordinator API
CMD ["uvicorn", "coordinator.app.main:app", "--host", "0.0.0.0", "--port", "7000"]
