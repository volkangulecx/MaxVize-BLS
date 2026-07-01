"""
LogHub — bot thread'lerinden gelen olayları (log, durum, slot) FastAPI'nin
asyncio event loop'una thread-safe biçimde aktarıp bağlı WebSocket
istemcilerine yayınlar.
"""
import time
import asyncio
import logging
from collections import deque


class LogHub:
    def __init__(self, history_size=300):
        self._subscribers = set()          # asyncio.Queue kümesi
        self._loop = None                  # FastAPI event loop
        self._history = deque(maxlen=history_size)

    def set_loop(self, loop):
        self._loop = loop

    def subscribe(self) -> asyncio.Queue:
        q = asyncio.Queue(maxsize=1000)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q):
        self._subscribers.discard(q)

    def history(self):
        return list(self._history)

    def publish(self, event: dict):
        """Herhangi bir thread'den çağrılabilir."""
        event.setdefault("ts", time.time())
        self._history.append(event)
        loop = self._loop
        if loop is None:
            return
        for q in list(self._subscribers):
            try:
                loop.call_soon_threadsafe(q.put_nowait, event)
            except Exception:
                pass

    # Kısayollar
    def log(self, message, level="INFO", profile=None):
        self.publish({"type": "log", "message": message, "level": level, "profile": profile})

    def status(self, profile_id, profile, status):
        self.publish({"type": "status", "profile_id": profile_id, "profile": profile, "status": status})

    def slot(self, profile_id, profile, slots):
        self.publish({"type": "slot", "profile_id": profile_id, "profile": profile, "slots": slots})


class HubLogHandler(logging.Handler):
    """'blsbot' logger'ındaki tüm kayıtları LogHub'a iletir."""
    def __init__(self, hub: LogHub):
        super().__init__()
        self.hub = hub

    def emit(self, record):
        try:
            self.hub.publish({
                "type": "log",
                "message": record.getMessage(),
                "level": record.levelname,
                "ts": record.created,
            })
        except Exception:
            pass


# Tekil global hub
hub = LogHub()
