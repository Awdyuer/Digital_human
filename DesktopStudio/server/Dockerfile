FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 STUDIO_FONT=/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc STUDIO_FFMPEG=/usr/bin/ffmpeg
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-noto-cjk libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /studio
COPY requirements.txt .
RUN pip install --no-cache-dir --timeout 60 -r requirements.txt
COPY *.py *.npy *.html *.js *.css ./
RUN mkdir /data && chown 10001 /data
ENV STUDIO_DATA=/data
USER 10001
CMD ["python","-m","uvicorn","service:app","--host","0.0.0.0","--port","8000"]
