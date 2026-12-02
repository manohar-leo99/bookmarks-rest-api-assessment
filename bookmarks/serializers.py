from urllib.parse import urlparse

from rest_framework import serializers
from .models import Bookmark


class BookmarkSerializer(serializers.ModelSerializer):
    """Convert Bookmark objects to and from JSON with URL and duplicate checks."""

    class Meta:
        model = Bookmark
        fields = ['id', 'title', 'url', 'tags', 'created_at']
        read_only_fields = ['id', 'created_at']

    def validate_url(self, value):
        """Allow only http:// and https:// URLs."""
        scheme = urlparse(value).scheme.lower()
        if scheme not in ('http', 'https'):
            raise serializers.ValidationError('Only http:// and https:// URLs are allowed.')
        return value

    def validate(self, attrs):
        """Prevent the same user from saving the same URL twice."""
        request = self.context.get('request')
        url = attrs.get('url')

        if not request or not request.user.is_authenticated or url is None:
            return attrs

        existing = Bookmark.objects.filter(user=request.user, url=url)

        # Exclude the current bookmark when updating it with PATCH.
        if self.instance is not None:
            existing = existing.exclude(pk=self.instance.pk)

        if existing.exists():
            raise serializers.ValidationError({'url': 'You have already bookmarked this URL.'})

        return attrs
