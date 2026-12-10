FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV STATE_PATH=/data/state.json PYTHONUNBUFFERED=1 TZ=Asia/Tashkent
CMD ["python", "bot.py"]
