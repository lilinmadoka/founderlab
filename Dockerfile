# Reproducible single-reviewer container, not a hardened public service.
FROM python:3.12-slim
WORKDIR /app
COPY app.py agent_pipeline.py model_transport.py risk_cues.py hosted_trial.py index.html ./
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 FOUNDERLAB_DB=/tmp/founderlab.sqlite3
USER 65532:65532
# The host should expose only 127.0.0.1, e.g. -p 127.0.0.1:8765:8765.
EXPOSE 8765
CMD ["python3", "app.py", "--host", "0.0.0.0", "--port", "8765"]
