"""
Merkezi logger. Konsola + dosyaya yazar.
manager.py ayrıca bu logger'a bir handler ekleyerek tüm logları
WebSocket üzerinden panele iletir (login.py, captcha vb. iç loglar dahil).
"""
import os
import logging

os.makedirs("logs", exist_ok=True)

logger = logging.getLogger("blsbot")
logger.setLevel(logging.INFO)

if not logger.handlers:
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%H:%M:%S")

    console = logging.StreamHandler()
    console.setFormatter(fmt)
    logger.addHandler(console)

    file_handler = logging.FileHandler("logs/blsbot.log", encoding="utf-8")
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)

    logger.propagate = False
