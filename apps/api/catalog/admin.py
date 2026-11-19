from django.contrib import admin
from .models import CreativeWork, CreatorProfile, WorkComment, StreakMilestone, LeaderboardBonus, StreakFreeze
from django.urls import reverse
from django.utils.html import format_html_join
from django.utils import timezone

admin.site.register(CreatorProfile)
admin.site.register(CreativeWork)


@admin.register(WorkComment)
class WorkCommentAdmin(admin.ModelAdmin):
    list_display = ("id", "work", "author", "created_at")
    search_fields = ("body", "work__title", "author__username")
    list_filter = ("created_at",)


@admin.register(StreakMilestone)
class StreakMilestoneAdmin(admin.ModelAdmin):
    list_display = ("creator", "kind", "start_date", "end_date", "amount_etb", "status", "reviewed_by")
    list_filter = ("status", "kind")
    search_fields = ("creator__display_name", "creator__user__username")
    readonly_fields = ("creator", "kind", "start_date", "end_date", "sequence", "amount_etb", "evidence", "reviewed_by", "reviewed_at", "created_at")
    fields = (*readonly_fields, "original_work_confirmed", "review_notes", "status")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Work to review for originality")
    def evidence(self, obj):
        works = obj.creator.works.all()
        if obj.kind == "upload":
            works = works.filter(activity_days__day__range=(obj.start_date, obj.end_date)).distinct()
        return format_html_join("; ", '<a href="{}">{}</a>',
                                ((reverse("admin:catalog_creativework_change", args=[work.pk]), work.title) for work in works)) or "No work available for review"

    def save_model(self, request, obj, form, change):
        if {"status", "original_work_confirmed", "review_notes"}.intersection(form.changed_data):
            obj.reviewed_by = request.user
            obj.reviewed_at = timezone.now()
        super().save_model(request, obj, form, change)


@admin.register(LeaderboardBonus)
class LeaderboardBonusAdmin(StreakMilestoneAdmin):
    list_display = ("creator", "round", "rank", "score", "amount_etb", "status", "reviewed_by")
    list_filter = ("status", "round")
    readonly_fields = ("creator", "round", "rank", "score", "login_days", "upload_days", "amount_etb", "evidence", "reviewed_by", "reviewed_at")
    fields = (*readonly_fields, "original_work_confirmed", "review_notes", "status")

    def evidence(self, obj):
        return format_html_join("; ", '<a href="{}">{}</a>',
            ((reverse("admin:catalog_creativework_change", args=[work.pk]), work.title) for work in obj.creator.works.all())) or "No work available"


@admin.register(StreakFreeze)
class StreakFreezeAdmin(admin.ModelAdmin):
    list_display = ("creator", "kind", "milestone", "used_on")
    readonly_fields = ("creator", "kind", "milestone", "used_on")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
