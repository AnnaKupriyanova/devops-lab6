FROM python:3.10-slim
WORKDIR /app
RUN pip install --no-cache-dir kafka-python==2.0.2 requests==2.31.0
COPY generator.py .
CMD ["python", "generator.py"]
