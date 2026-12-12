"""WebSocket connection and event broadcast manager."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import defaultdict
from typing import Dict, Optional, Set

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """
    Manages authenticated WebSocket connections.
    Tracks per-connection subscriptions and emits sequenced events.
    """

    def __init__(self):
        # connection_id -> (websocket, organization_id)
        self._connections: Dict[str, tuple] = {}
        # event_type -> set of connection_ids
        self._subscriptions: Dict[str, Set[str]] = defaultdict(set)
        self._sequence: int = 0
        self._lock = asyncio.Lock()

    async def connect(self, connection_id: str, ws: WebSocket, organization_id: Optional[str] = None):
        await ws.accept()
        self._connections[connection_id] = (ws, organization_id)
        logger.info("WS connected: %s (org=%s)", connection_id, organization_id)

    def disconnect(self, connection_id: str):
        self._connections.pop(connection_id, None)
        for subs in self._subscriptions.values():
            subs.discard(connection_id)
        logger.info("WS disconnected: %s", connection_id)

    async def subscribe(self, connection_id: str, event_type: str):
        self._subscriptions[event_type].add(connection_id)

    async def unsubscribe(self, connection_id: str, event_type: str):
        self._subscriptions[event_type].discard(connection_id)

    def _next_sequence(self) -> int:
        self._sequence += 1
        return self._sequence

    async def broadcast(self, event_type: str, payload: dict, organization_id: Optional[str] = None):
        """Send an event to all subscribed connections (org-filtered)."""
        message = json.dumps({
            "type": event_type,
            "sequence": self._next_sequence(),
            "timestamp": time.time(),
            "organization_id": organization_id,
            "payload": payload,
        })

        targets = list(self._subscriptions.get(event_type, set())) + list(
            self._subscriptions.get("*", set())
        )
        dead = []
        for cid in set(targets):
            entry = self._connections.get(cid)
            if entry is None:
                dead.append(cid)
                continue
            ws, ws_org = entry
            # Org isolation: only deliver if org matches or either is None (broadcast)
            if organization_id and ws_org and ws_org != organization_id:
                continue
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(cid)
        for cid in dead:
            self.disconnect(cid)

    async def heartbeat(self, connection_id: str) -> bool:
        """Send a heartbeat ping. Returns False if connection is dead."""
        entry = self._connections.get(connection_id)
        if entry is None:
            return False
        try:
            await entry[0].send_text(json.dumps({"type": "heartbeat", "sequence": self._next_sequence(), "timestamp": time.time()}))
            return True
        except Exception:
            return False

    @property
    def connection_count(self) -> int:
        return len(self._connections)


# Module-level singleton
manager = ConnectionManager()
