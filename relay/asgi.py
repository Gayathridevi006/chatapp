"""
relay/asgi.py
ASGI config — wires HTTP requests to Django and WebSocket
connections to our ChatConsumer.
"""

import os
import django
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'relay.settings')
django.setup()

from chat.routing import websocket_urlpatterns  # noqa: E402 — must come after setup()

application = ProtocolTypeRouter({
    # Standard Django HTTP views
    'http': get_asgi_application(),

    # WebSocket connections — no auth middleware needed for this demo;
    # AllowedHostsOriginValidator still gives basic CSRF-like protection.
    'websocket': AllowedHostsOriginValidator(
        URLRouter(websocket_urlpatterns)
    ),
})
