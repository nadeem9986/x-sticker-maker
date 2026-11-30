FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY app.py index.html ./
ENV PORT=10000
EXPOSE 10000
CMD ["python3", "app.py"]
