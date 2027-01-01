from django.contrib import admin

from .models import Attachment, Comment, CommentAttachment, FeaturePoll, FeatureSuggestion, HelpComment, HelpTicket, Issue, NewsAttachment, NewsComment, NewsPost, PollComment, PollOption, PollOptionAttachment, PollVote, SuggestionAttachment, SuggestionComment, SuggestionCommentAttachment, WikiPage


class AttachmentInline(admin.TabularInline):
    model = Attachment
    extra = 0


class CommentInline(admin.TabularInline):
    model = Comment
    extra = 0


class SuggestionAttachmentInline(admin.TabularInline):
    model = SuggestionAttachment
    extra = 0


class SuggestionCommentInline(admin.TabularInline):
    model = SuggestionComment
    extra = 0


class NewsCommentInline(admin.TabularInline):
    model = NewsComment
    extra = 0


class PollCommentInline(admin.TabularInline):
    model = PollComment
    extra = 0


class HelpCommentInline(admin.TabularInline):
    model = HelpComment
    extra = 0


class PollOptionInline(admin.TabularInline):
    model = PollOption
    extra = 2
    min_num = 2
    max_num = 8
    validate_min = True
    validate_max = True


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


@admin.register(FeatureSuggestion)
class FeatureSuggestionAdmin(admin.ModelAdmin):
    list_display = ("title", "post_type", "status", "author_name", "updated_at")
    list_filter = ("post_type", "status")
    search_fields = ("title", "description", "author_name")
    inlines = (SuggestionAttachmentInline, SuggestionCommentInline)


@admin.register(HelpTicket)
class HelpTicketAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "requester_name", "requester_email", "updated_at")
    list_filter = ("status",)
    search_fields = ("title", "description", "requester_name", "requester_email")
    inlines = (HelpCommentInline,)


@admin.register(FeaturePoll)
class FeaturePollAdmin(admin.ModelAdmin):
    list_display = ("title", "is_active", "created_by", "created_at")
    list_filter = ("is_active",)
    search_fields = ("title", "description")
    inlines = (PollOptionInline, PollCommentInline)


@admin.register(PollOptionAttachment)
class PollOptionAttachmentAdmin(admin.ModelAdmin):
    list_display = ("original_name", "option", "uploaded_at")
    search_fields = ("original_name", "option__label", "option__poll__title")


@admin.register(NewsPost)
class NewsPostAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "published_at")
    search_fields = ("title", "summary", "body")
    inlines = (NewsCommentInline,)


@admin.register(NewsAttachment)
class NewsAttachmentAdmin(admin.ModelAdmin):
    list_display = ("original_name", "news_post", "uploaded_at")
    search_fields = ("original_name", "news_post__title")


@admin.register(WikiPage)
class WikiPageAdmin(admin.ModelAdmin):
    list_display = ("title", "slug", "is_published", "display_order", "updated_at")
    list_editable = ("is_published", "display_order")
    search_fields = ("title", "summary", "content")
