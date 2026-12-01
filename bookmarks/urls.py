from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import BookmarkViewSet, health_check

router = DefaultRouter()
router.register(r'bookmarks', BookmarkViewSet, basename='bookmark')

urlpatterns = [
    path('health/', health_check, name='api-health'),
    path('', include(router.urls)),
]
