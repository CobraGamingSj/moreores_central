from django.contrib import admin

from .models import Attachment, Comment, Issue


class AttachmentInline(admin.TabularInline):
    model = Attachment
    extra = 0


class CommentInline(admin.TabularInline):
    model = Comment
    extra = 0


@admin.register(Issue)
class IssueAdmin(admin.ModelAdmin):
    list_display = ("public_id", "title", "loader", "version", "status", "reporter_name", "updated_at")
    list_filter = ("status", "loader", "version")
    search_fields = ("public_id", "title", "description")
    readonly_fields = ("public_id", "created_at", "updated_at")
    inlines = (AttachmentInline, CommentInline)


@admin.register(Attachment)
class AttachmentAdmin(admin.ModelAdmin):
    list_display = ("original_name", "issue", "uploaded_at")
    search_fields = ("original_name", "issue__public_id")
