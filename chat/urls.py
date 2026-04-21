"""chat/urls.py"""
from django.urls import path
from . import views

urlpatterns = [
    path('',             views.index,       name='index'),
    path('api/rooms/',   views.room_list,   name='room-list'),
    path('api/rooms/create/', views.room_create, name='room-create'),
]

