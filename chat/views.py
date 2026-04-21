"""
chat/views.py

HTTP endpoints:
  GET  /           — serve the single-page chat UI
  GET  /api/rooms/ — list all rooms (JSON)
  POST /api/rooms/ — create a new room (JSON); body: {name: "..."}
"""

import json
import re

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods


def index(request):
    """Serves the single-page chat UI."""
    return render(request, 'chat/index.html')


@require_http_methods(['GET'])
def room_list(request):
    """Return all rooms as JSON, ordered by name."""
    from chat.models import Room
    rooms = list(Room.objects.values('name', 'slug').order_by('name'))
    return JsonResponse({'rooms': rooms})


@csrf_exempt
@require_http_methods(['POST'])
def room_create(request):
    """
    Create a new room.
    Body: { "name": "my room" }
    Slug is derived from name: lowercased, spaces→hyphens, non-alphanum stripped.
    Returns 200 with room data, or 400 on validation error, 409 if slug exists.
    """
    from chat.models import Room

    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    name = str(body.get('name', '')).strip()[:40]
    if not name:
        return JsonResponse({'error': 'Name is required'}, status=400)

    # Derive slug: lowercase, spaces → hyphens, keep only [a-z0-9-]
    slug = re.sub(r'[^a-z0-9-]', '', name.lower().replace(' ', '-'))
    slug = re.sub(r'-{2,}', '-', slug).strip('-')[:40]
    if not slug:
        return JsonResponse({'error': 'Name must contain at least one letter or number'}, status=400)

    room, created = Room.objects.get_or_create(slug=slug, defaults={'name': name})
    if not created:
        return JsonResponse({'error': f'Room "{slug}" already exists'}, status=409)

    return JsonResponse(room.to_dict(), status=201)

