"""chat/routing.py — WebSocket URL patterns"""
from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    # /ws/{room_slug}/{username}/
    re_path(r'^ws/(?P<room_slug>[a-z0-9_-]+)/(?P<username>[^/]+)/$', consumers.ChatConsumer.as_asgi()),
]

