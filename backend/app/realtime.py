"""Diffusion temps réel (WebSocket)."""
from anyio import from_thread
from fastapi import WebSocket


class Hub:
    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.clients.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self.clients.discard(ws)

    async def broadcast(self, message: dict) -> None:
        dead = []
        for c in list(self.clients):
            try:
                await c.send_json(message)
            except Exception:
                dead.append(c)
        for c in dead:
            self.disconnect(c)


hub = Hub()


def notify(message: dict) -> None:
    """À appeler depuis un endpoint synchrone (exécuté dans un thread)."""
    try:
        from_thread.run(hub.broadcast, message)
    except Exception:
        pass
