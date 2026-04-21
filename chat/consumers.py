"""
chat/consumers.py

ChatConsumer handles WebSocket events scoped to a specific room.

WebSocket URL: /ws/{room_slug}/{username}/

Protocol (client → server JSON):
  { "type": "message", "text": "..." }
  { "type": "typing" }

Protocol (server → client JSON):
  { "type": "history",      "messages": [...] }
  { "type": "message",      "username": "...", "text": "...", "ts": "..." }
  { "type": "system",       "text": "...", "ts": "..." }
  { "type": "users",        "users": [...] }
  { "type": "typing_start", "username": "..." }
  { "type": "typing_stop",  "username": "..." }

Multi-room design:
  All ephemeral state (presence, typing) is keyed by (room_slug, username)
  so users in different rooms don't bleed into each other.
  The channel layer group is named  chat_{room_slug}.
"""

import asyncio
import json
from datetime import datetime, timezone

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

HISTORY_LIMIT = 100

# ── Ephemeral per-room state ──────────────────────────────────────────────────
# Key: room_slug  →  { username → set(channel_names) }
_room_users: dict[str, dict[str, set]] = {}

# Key: (room_slug, username) → asyncio.Task
_typing_timers: dict[tuple, asyncio.Task] = {}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _group(room_slug: str) -> str:
    return f'chat_{room_slug}'


# ── ORM helpers ───────────────────────────────────────────────────────────────

@database_sync_to_async
def db_get_or_create_room(slug: str):
    from chat.models import Room
    room, _ = Room.objects.get_or_create(slug=slug, defaults={'name': slug})
    return room


@database_sync_to_async
def db_save_message(room_slug: str, username: str, text: str) -> dict:
    from chat.models import Room, Message
    room = Room.objects.get(slug=room_slug)
    msg  = Message.objects.create(room=room, username=username, text=text)
    return msg.to_dict()


@database_sync_to_async
def db_get_history(room_slug: str) -> list[dict]:
    from chat.models import Message
    qs = (Message.objects
          .filter(room__slug=room_slug)
          .order_by('-created_at')[:HISTORY_LIMIT])
    return [m.to_dict() for m in reversed(list(qs))]


# ── Consumer ──────────────────────────────────────────────────────────────────

class ChatConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        kwargs         = self.scope['url_route']['kwargs']
        self.room_slug = kwargs['room_slug']
        self.username  = kwargs['username'].strip()[:24] or 'Anonymous'
        self.group     = _group(self.room_slug)
        self._timer_key = (self.room_slug, self.username)

        # Validate room exists (or auto-create for slugs the HTTP API already made)
        await db_get_or_create_room(self.room_slug)

        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

        # Track per-room presence
        _room_users.setdefault(self.room_slug, {})
        _room_users[self.room_slug].setdefault(self.username, set()).add(self.channel_name)

        # Replay history
        history = await db_get_history(self.room_slug)
        if history:
            await self.send(text_data=json.dumps({'type': 'history', 'messages': history}))

        await self.channel_layer.group_send(self.group, {
            'type': 'chat.system',
            'text': f'{self.username} joined #{self.room_slug}',
            'ts':   _now(),
            'exclude': self.channel_name,
        })
        await self._broadcast_user_list()

    async def disconnect(self, close_code):
        room_map = _room_users.get(self.room_slug, {})
        room_map.get(self.username, set()).discard(self.channel_name)
        if not room_map.get(self.username):
            room_map.pop(self.username, None)

        self._cancel_typing_timer()
        await self.channel_layer.group_discard(self.group, self.channel_name)

        await self.channel_layer.group_send(self.group, {
            'type': 'chat.system',
            'text': f'{self.username} left #{self.room_slug}',
            'ts':   _now(),
        })
        await self._broadcast_user_list()

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            return

        msg_type = data.get('type')

        if msg_type == 'message':
            text = data.get('text', '').strip()[:2000]
            if not text:
                return
            msg = await db_save_message(self.room_slug, self.username, text)
            await self.channel_layer.group_send(self.group, {'type': 'chat.message', **msg})
            self._cancel_typing_timer()
            await self.channel_layer.group_send(self.group, {
                'type': 'chat.typing_stop', 'username': self.username,
            })

        elif msg_type == 'typing':
            await self._handle_typing()

    # ── Channel layer handlers ────────────────────────────────────────────────

    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            'type': 'message', 'username': event['username'],
            'text': event['text'], 'ts': event['ts'],
        }))

    async def chat_system(self, event):
        if event.get('exclude') == self.channel_name:
            return
        await self.send(text_data=json.dumps({
            'type': 'system', 'text': event['text'], 'ts': event['ts'],
        }))

    async def chat_users(self, event):
        await self.send(text_data=json.dumps({'type': 'users', 'users': event['users']}))

    async def chat_typing_start(self, event):
        if event['username'] == self.username:
            return
        await self.send(text_data=json.dumps({'type': 'typing_start', 'username': event['username']}))

    async def chat_typing_stop(self, event):
        if event['username'] == self.username:
            return
        await self.send(text_data=json.dumps({'type': 'typing_stop', 'username': event['username']}))

    # ── Typing ────────────────────────────────────────────────────────────────

    async def _handle_typing(self):
        already = (self._timer_key in _typing_timers
                   and not _typing_timers[self._timer_key].done())
        if not already:
            await self.channel_layer.group_send(self.group, {
                'type': 'chat.typing_start', 'username': self.username,
            })
        self._cancel_typing_timer()
        _typing_timers[self._timer_key] = asyncio.create_task(self._typing_timeout())

    async def _typing_timeout(self):
        await asyncio.sleep(2.0)
        await self.channel_layer.group_send(self.group, {
            'type': 'chat.typing_stop', 'username': self.username,
        })
        _typing_timers.pop(self._timer_key, None)

    def _cancel_typing_timer(self):
        task = _typing_timers.pop(self._timer_key, None)
        if task and not task.done():
            task.cancel()

    # ── Presence ──────────────────────────────────────────────────────────────

    async def _broadcast_user_list(self):
        users = list(_room_users.get(self.room_slug, {}).keys())
        await self.channel_layer.group_send(self.group, {'type': 'chat.users', 'users': users})

