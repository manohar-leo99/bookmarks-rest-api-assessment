from rest_framework import permissions, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from .models import Bookmark
from .serializers import BookmarkSerializer


class BookmarkPagination(PageNumberPagination):
    page_size = 10


class BookmarkViewSet(viewsets.ModelViewSet):
    """Authenticated CRUD API for the current user's bookmarks."""

    serializer_class = BookmarkSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = BookmarkPagination
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        queryset = Bookmark.objects.filter(user=self.request.user)
        tag = self.request.query_params.get('tag')
        if tag:
            normalized = tag.strip().lower()
            matching_ids = [
                bm.id
                for bm in queryset
                if normalized in [t.strip().lower() for t in bm.tags.split(',') if t.strip()]
            ]
            queryset = queryset.filter(id__in=matching_ids)
        return queryset

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def health_check(request):
    """Public health check endpoint."""
    return Response({'status': 'ok'})
