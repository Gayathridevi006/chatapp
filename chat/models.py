"""
chat/models.py

Two models:

  Room    — a named chat room identified by a URL-safe slug.
            'general' is seeded automatically (see apps.py).

  Message — a single chat message belonging to a room.

Design:
  Room slugs are used as the WebSocket group name (chat_{slug}),
  so they must be URL-safe. We enforce [a-z0-9_-] in the view.

  Message has a FK to Room so history is per-room. The index on
  (room, created_at) makes the "last N messages in this room" query fast.
"""

from django.db import models


class Room(models.Model):
    name       = models.CharField(max_length=40)           # display name
    slug       = models.SlugField(max_length=40, unique=True)  # URL & group key
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def to_dict(self) -> dict:
        return {'name': self.name, 'slug': self.slug}

    def __str__(self):
        return self.name
class chat_room(models.Model):
    name       = models.CharField(max_length=40)           # display name
    slug       = models.SlugField(max_length=40, unique=True)  # URL & group key
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def to_dict(self) -> dict:
        return {'name': self.name, 'slug': self.slug}

    def __str__(self):
        return self.name

class Message(models.Model):
    room       = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='messages')
    username   = models.CharField(max_length=24)
    text       = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering    = ['created_at']
        indexes     = [models.Index(fields=['room', 'created_at'])]

    def to_dict(self) -> dict:
        """Serialise to the wire format the frontend expects."""
        return {
            'type':     'message',
            'username': self.username,
            'text':     self.text,
            'ts':       self.created_at.isoformat(),
        }

    def __str__(self):
        return f'[{self.room.slug}][{self.created_at:%H:%M}] {self.username}: {self.text[:60]}'


       