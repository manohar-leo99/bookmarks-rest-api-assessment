from urllib.parse import urlparse

from rest_framework import serializers

from .models import Bookmark


class BookmarkSerializer(serializers.ModelSerializer):
    """Serializer for Bookmark CRUD with scheme and per-user uniqueness validation."""

    class Meta:
        model = Bookmark
        fields = ['id', 'title', 'url', 'tags', 'created_at']
        read_only_fields = ['id', 'created_at']

    def validate_url(self, value: str) -> str:
        scheme = urlparse(value).scheme.lower()
        if scheme not in ('http', 'https'):
            raise serializers.ValidationError('Only http:// and https:// URLs are allowed.')
        return value

    def validate(self, attrs):
        request = self.context.get('request')
        url = attrs.get('url')
        if request and request.user and request.user.is_authenticated and url is not None:
            queryset = Bookmark.objects.filter(user=request.user, url=url)
            if self.instance is not None:
                queryset = queryset.exclude(pk=self.instance.pk)
            if queryset.exists():
                raise serializers.ValidationError({'url': 'You have already bookmarked this URL.'})
        return attrs
