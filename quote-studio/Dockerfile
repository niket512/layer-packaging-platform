# Snaplogo Quote Studio: Python standard library only, no pip installs.
FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOST=0.0.0.0 PORT=8787 DATA_DIR=/data
WORKDIR /app
COPY backend ./backend
COPY web ./web
COPY docs ./docs
COPY start.sh README.md ./
RUN mkdir -p /data
EXPOSE 8787
# ADMIN_KEY and OPENAI_API_KEY come from the host's secrets; the server refuses a public host without ADMIN_KEY
CMD ["python3", "backend/server.py"]
