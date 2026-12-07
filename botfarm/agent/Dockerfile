FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git curl && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "claude-agent-sdk" "slack-bolt>=1.20" "modal"
COPY agent.py modal_computer.py /app/
WORKDIR /work
CMD ["python", "/app/agent.py"]
