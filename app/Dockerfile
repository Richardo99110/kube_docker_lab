FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY server.py .

# Run without root privileges; no writable app files are needed.
USER 10001:10001

EXPOSE 8080

CMD ["python", "server.py"]