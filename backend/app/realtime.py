"""Diffusion temps réel (WebSocket /ws), authentifiée et filtrée.

Protocole (messages JSON) :
- serveur → {"type": "hello", "auth": false} à l'ouverture ;
- client → {"type": "auth", "token": "<jeton d'accès>"} : le jeton passe dans un MESSAGE, jamais dans
  l'URL (les URL finissent dans les journaux). À renvoyer après chaque renouvellement de session ;
  serveur → {"type": "auth", "ok": true|false, "role": …} ;
- client → {"type": "subscribe", "nets": ["elec"], "govs": ["Tunis"]} : filtre (vide = tout) ;
  serveur → {"type": "subscribed", "nets": […], "govs": […]}.

Ce qui est envoyé : des événements minimaux {type, id, net, gov} (jamais de position ni de texte) ;
le client recharge ensuite les données par l'API, qui applique ses propres droits.
Destinataires :
- "public" : tout le monde (après filtre d'abonnement) ;
- "agents" : agents connectés dont le réseau et le périmètre couvrent l'événement, et l'administrateur ;
- ("users", [ids]) : ces comptes seulement (ex. nouvelle notification d'un citoyen).
Un jeton expiré fait retomber la connexion au niveau « anonyme » jusqu'au prochain message auth.
"""
import json
import time

from anyio import from_thread
from fastapi import WebSocket

MAX_CLIENTS = 5000
MAX_MESSAGE = 4096
NETS = {"elec", "water"}
ROLE_NET = {"steg": "elec", "sonede": "water"}


class Client:
    def __init__(self, ws: WebSocket) -> None:
        self.ws = ws
        self.user: dict | None = None
        self.exp = 0.0
        self.nets: set[str] = set()
        self.govs: set[str] = set()

    def authed(self) -> dict | None:
        return self.user if self.user and self.exp > time.time() else None

    def wants(self, event: dict, audience) -> bool:
        net, gov = event.get("net"), event.get("gov")
        if self.nets and net and net not in self.nets:
            return False
        if self.govs and gov and gov not in self.govs:
            return False
        if audience == "public":
            return True
        u = self.authed()
        if not u:
            return False
        if audience == "agents":
            if u["role"] == "admin":
                return True
            if u["role"] not in ROLE_NET or (net and ROLE_NET[u["role"]] != net):
                return False
            return not u["govs"] or not gov or gov in u["govs"]
        if isinstance(audience, tuple) and audience[0] == "users":
            return u["id"] in audience[1]
        return False


class Hub:
    def __init__(self) -> None:
        self.clients: dict[WebSocket, Client] = {}

    async def connect(self, ws: WebSocket) -> Client | None:
        if len(self.clients) >= MAX_CLIENTS:
            await ws.close(code=1013)               # « réessayer plus tard »
            return None
        await ws.accept()
        c = Client(ws)
        self.clients[ws] = c
        return c

    def disconnect(self, ws: WebSocket) -> None:
        self.clients.pop(ws, None)

    async def broadcast(self, event: dict, audience="public") -> None:
        msg = {k: event[k] for k in ("type", "id", "net", "gov") if k in event}
        dead = []
        for ws, c in list(self.clients.items()):
            if not c.wants(event, audience):
                continue
            try:
                await ws.send_json(msg)
            except Exception:  # noqa: BLE001
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

    async def handle(self, c: Client, raw: str, authenticate) -> None:
        """Traite un message du client. `authenticate(token)` → (utilisateur, expiration) ou None."""
        if len(raw) > MAX_MESSAGE:
            await c.ws.close(code=1009)
            return
        try:
            m = json.loads(raw)
        except ValueError:
            return
        if not isinstance(m, dict):
            return
        if m.get("type") == "auth":
            res = authenticate(m.get("token")) if isinstance(m.get("token"), str) else None
            c.user, c.exp = res if res else (None, 0.0)
            await c.ws.send_json({"type": "auth", "ok": bool(res), "role": c.user["role"] if c.user else None})
        elif m.get("type") == "subscribe":
            nets, govs = m.get("nets") or [], m.get("govs") or []
            if not isinstance(nets, list) or not isinstance(govs, list):
                return
            c.nets = {n for n in nets if n in NETS}
            from .geo import GOV
            c.govs = {g for g in govs[:24] if isinstance(g, str) and g in GOV}
            await c.ws.send_json({"type": "subscribed", "nets": sorted(c.nets), "govs": sorted(c.govs)})


hub = Hub()


def notify(event: dict, audience="public") -> None:
    """À appeler depuis un endpoint synchrone (exécuté dans un thread)."""
    try:
        from_thread.run(hub.broadcast, event, audience)
    except Exception:  # noqa: BLE001
        pass


def incident_event(kind: str, row) -> dict:
    return {"type": kind, "id": row["id"], "net": row["net"], "gov": row["gov"]}
