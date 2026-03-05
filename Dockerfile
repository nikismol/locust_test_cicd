FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /app/load_tests/data /app/reports

ENV PYTHONPATH=/app

EXPOSE 8089

ENTRYPOINT ["locust"]