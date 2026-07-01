FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DEBIAN_FRONTEND=noninteractive

# Sistem bağımlılıkları + Xvfb (sanal ekran) + Chrome çalışma kütüphaneleri
RUN apt-get update && apt-get install -y --no-install-recommends \
        wget gnupg ca-certificates xvfb \
        fonts-liberation libnss3 libxss1 libasound2 \
        libatk-bridge2.0-0 libatk1.0-0 libcups2 libdrm2 \
        libgtk-3-0 libgbm1 libxcomposite1 libxdamage1 libxrandr2 \
        libxkbcommon0 libpango-1.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Google Chrome (stable)
RUN wget -q -O /tmp/chrome.deb \
        https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb \
    && apt-get update \
    && apt-get install -y --no-install-recommends /tmp/chrome.deb \
    && rm /tmp/chrome.deb \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . .

# Kalıcı veri (DB, cookie, foto) için dizin — Railway volume buraya bağlanmalı
RUN mkdir -p data logs

ENV PORT=8000
EXPOSE 8000

CMD ["python", "main.py"]
