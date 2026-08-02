from django.contrib import admin

from .models import ArchiveYear, GraduationProject, PresentationUpload


@admin.register(ArchiveYear)
class ArchiveYearAdmin(admin.ModelAdmin):
    list_display = ("year", "is_published", "created_at")
    list_filter = ("is_published",)
    search_fields = ("year",)


@admin.register(GraduationProject)
class GraduationProjectAdmin(admin.ModelAdmin):
    list_display = ("title", "year", "is_published", "created_at")
    list_filter = ("year", "is_published")
    search_fields = ("title", "team_members", "video_link")


@admin.register(PresentationUpload)
class PresentationUploadAdmin(admin.ModelAdmin):
    list_display = ("original_name", "status", "created_by", "expected_size", "actual_size", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("original_name", "object_key", "created_by__username")
