FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 루트가 아닌 사용자로 실행한다
RUN useradd --system --create-home --uid 1000 sdacs && \
    mkdir -p results && chown -R sdacs:sdacs /app
USER sdacs

EXPOSE 8050
ENV PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8

# 컨테이너 밖에서 접속하려면 모든 주소에서 요청을 받아야 한다
CMD ["python", "main.py", "visualize", "--host", "0.0.0.0"]
