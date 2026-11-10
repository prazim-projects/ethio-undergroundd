from django.contrib import admin
from .models import CreativeWork, CreatorProfile, WorkComment

admin.site.register(CreatorProfile)
admin.site.register(CreativeWork)


@admin.register(WorkComment)
class WorkCommentAdmin(admin.ModelAdmin):
    list_display = ("id", "work", "author", "created_at")
    search_fields = ("body", "work__title", "author__username")
    list_filter = ("created_at",)
