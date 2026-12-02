from django.conf import settings
from django.db import models


class Bookmark(models.Model):
    """Saved web bookmark belonging to a user."""
    
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='bookmarks',
    )
    title = models.CharField(max_length=255)
    url = models.URLField(max_length=500)
    tags = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'url'],
                name='unique_user_bookmark_url',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.title} ({self.url})'
