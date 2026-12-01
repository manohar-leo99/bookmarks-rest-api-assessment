from django.contrib import admin

from .models import Bookmark


@admin.register(Bookmark)
class BookmarkAdmin(admin.ModelAdmin):
    list_display = ('title', 'url', 'user', 'tags', 'created_at')
    search_fields = ('title', 'url', 'tags', 'user__username')
    list_filter = ('created_at',)
    readonly_fields = ('created_at',)
