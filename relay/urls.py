"""relay/urls.py"""
from django.urls import path, include

urlpatterns = [
    path('', include('chat.urls')),
]
