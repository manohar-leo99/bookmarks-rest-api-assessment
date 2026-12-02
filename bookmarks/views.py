from rest_framework import permissions, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from .models import Bookmark
from .serializers import BookmarkSerializer


class BookmarkPagination(PageNumberPagination):
    """Return 10 bookmarks per page."""

    page_size = 10

class BookmarkViewSet(viewsets.ModelViewSet):
    """API endpoints for viewing, creating, updating, and deleting bookmarks."""

    serializer_class = BookmarkSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = BookmarkPagination
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        """Return bookmarks belonging only to the logged-in user, with optional tag filtering."""
        queryset = Bookmark.objects.filter(user=self.request.user)
        tag = self.request.query_params.get('tag')

        if not tag:
            return queryset

        search_tag = tag.strip().lower()
        matching_ids = []

        for bookmark in queryset:
            raw_tags = bookmark.tags.split(',')
            clean_tags = []

            for raw_tag in raw_tags:
                cleaned = raw_tag.strip().lower()
                if cleaned:
                    clean_tags.append(cleaned)

            if search_tag in clean_tags:
                matching_ids.append(bookmark.id)

        return queryset.filter(id__in=matching_ids)

    def perform_create(self, serializer):
        """Assign the logged-in user as the bookmark owner."""
        serializer.save(user=self.request.user)



@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def health_check(request):
    """Public health check endpoint."""
    return Response({'status': 'ok'})
