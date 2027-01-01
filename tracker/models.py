import math

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

VERSION_VALIDATOR = RegexValidator(
    regex=r"^\d+(?:\.\d+)*$",
    message="Enter a version using numbers and dots, such as 1.21.6 or 26.3.",
)

MOD_LOADER_CHOICES = [("fabric", "Fabric"), ("neoforge", "NeoForge"), ("both", "Both (Fabric & NeoForge)")]
MOD_LOADER_PREFIXES = {"fabric": "FAB", "neoforge": "NEO", "both": "BOTH"}

class SiteState(models.Model):
    admin_bootstrapped = models.BooleanField(default=False)


class UserProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    picture = models.BinaryField(blank=True, default=bytes)
    email_issue_updates = models.BooleanField(default=True)
    email_poll_updates = models.BooleanField(default=True)
    email_news_updates = models.BooleanField(default=True)
    email_suggestion_updates = models.BooleanField(default=True)

class TicketSequence(models.Model):
    LOADER_CHOICES = MOD_LOADER_CHOICES
    loader = models.CharField(max_length=12, choices=LOADER_CHOICES)
    version = models.CharField(max_length=32, validators=[VERSION_VALIDATOR])
    last_number = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["loader", "version"], name="unique_loader_version_sequence")]

class Issue(models.Model):
    LOADER_CHOICES = MOD_LOADER_CHOICES
    STATUS_CHOICES = [("open", "Open"), ("closed", "Closed")]
    public_id = models.CharField(max_length=80, unique=True, db_index=True)
    loader = models.CharField(max_length=12, choices=LOADER_CHOICES)
    version = models.CharField(max_length=32, validators=[VERSION_VALIDATOR])
    number = models.PositiveIntegerField()
    title = models.CharField(max_length=120)
    description = models.TextField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="open")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reported_issues")
    reporter_name = models.CharField(max_length=80, default="Guest")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [models.UniqueConstraint(fields=["loader", "version", "number"], name="unique_ticket_sequence_number")]

    def __str__(self):
        return f"{self.public_id} · {self.title}"


class Attachment(models.Model):
    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to="issue-files/%Y/%m/")
    original_name = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.original_name


class IssueAlias(models.Model):
    public_id = models.CharField(max_length=80, unique=True)
    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, related_name="aliases")


class Comment(models.Model):
    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="issue_comments")
    author_name = models.CharField(max_length=80, default="Guest")
    body = models.TextField(max_length=5000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Comment on {self.issue.public_id}"


class CommentAttachment(models.Model):
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to="issue-comment-files/%Y/%m/")
    original_name = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.original_name


class FeatureSuggestion(models.Model):
    POST_TYPE_CHOICES = [
        ("feedback", "Feedback"),
        ("suggestion", "Feature suggestion"),
    ]
    STATUS_CHOICES = [
        ("open", "Open"),
        ("planned", "Planned"),
        ("implemented", "Implemented"),
        ("declined", "Declined"),
    ]
    post_type = models.CharField(max_length=12, choices=POST_TYPE_CHOICES, default="suggestion")
    title = models.CharField(max_length=120)
    description = models.TextField()
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="open")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="feature_suggestions")
    author_name = models.CharField(max_length=80, default="Guest")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title


class SuggestionComment(models.Model):
    suggestion = models.ForeignKey(FeatureSuggestion, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="suggestion_comments")
    author_name = models.CharField(max_length=80, default="Guest")
    body = models.TextField(max_length=5000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Comment on suggestion {self.suggestion_id}"


class HelpTicket(models.Model):
    STATUS_CHOICES = [("open", "Open"), ("resolved", "Resolved")]

    title = models.CharField(max_length=120)
    description = models.TextField()
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="open")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="help_tickets",
    )
    requester_name = models.CharField(max_length=80, default="Guest")
    requester_email = models.EmailField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title


class HelpComment(models.Model):
    ticket = models.ForeignKey(HelpTicket, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="help_comments",
    )
    author_name = models.CharField(max_length=80, default="Guest")
    body = models.TextField(max_length=5000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Comment on help ticket {self.ticket_id}"


class SuggestionAttachment(models.Model):
    suggestion = models.ForeignKey(FeatureSuggestion, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to="suggestion-files/%Y/%m/")
    original_name = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.original_name


class SuggestionCommentAttachment(models.Model):
    comment = models.ForeignKey(SuggestionComment, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to="suggestion-comment-files/%Y/%m/")
    original_name = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.original_name


class FeaturePoll(models.Model):
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="feature_polls")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def clean(self):
        if self.is_active and FeaturePoll.objects.filter(is_active=True).exclude(pk=self.pk).count() >= 4:
            raise ValidationError({"is_active": "There can be at most four active polls."})


class PollOption(models.Model):
    poll = models.ForeignKey(FeaturePoll, on_delete=models.CASCADE, related_name="options")
    label = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "pk"]
        constraints = [models.UniqueConstraint(fields=["poll", "label"], name="unique_poll_option_label")]

    def __str__(self):
        return self.label


class PollOptionAttachment(models.Model):
    option = models.ForeignKey(PollOption, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to="poll-option-files/%Y/%m/")
    original_name = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.original_name


class PollVote(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="feature_poll_vote")
    poll = models.ForeignKey(FeaturePoll, on_delete=models.CASCADE, related_name="votes")
    option = models.ForeignKey(PollOption, on_delete=models.CASCADE, related_name="votes")
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user} · {self.poll}"


class PollComment(models.Model):
    poll = models.ForeignKey(FeaturePoll, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="poll_comments",
    )
    author_name = models.CharField(max_length=80, default="Guest")
    body = models.TextField(max_length=5000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Comment on poll {self.poll_id}"


class NewsPost(models.Model):
    PRIORITY_NORMAL = "normal"
    PRIORITY_IMPORTANT = "important"
    PRIORITY_CRITICAL = "critical"
    PRIORITY_CHOICES = [
        (PRIORITY_NORMAL, "Normal"),
        (PRIORITY_IMPORTANT, "Important"),
        (PRIORITY_CRITICAL, "Critical"),
    ]

    title = models.CharField(max_length=180)
    summary = models.CharField(max_length=280, blank=True, default="")
    priority = models.CharField(max_length=12, choices=PRIORITY_CHOICES, default=PRIORITY_NORMAL)
    body = models.TextField()
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="news_posts")
    published_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-published_at"]

    def __str__(self):
        return self.title


class NewsComment(models.Model):
    news_post = models.ForeignKey(NewsPost, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="news_comments",
    )
    author_name = models.CharField(max_length=80, default="Guest")
    body = models.TextField(max_length=5000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Comment on news post {self.news_post_id}"


class ReleaseSiteSettings(models.Model):
    """Site-only state and platform IDs for a Modrinth release."""

    modrinth_version_id = models.CharField(max_length=64, unique=True)
    curseforge_file_ids = models.JSONField(default=list, blank=True)
    is_featured = models.BooleanField(default=False, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"Release {self.modrinth_version_id}"


class CurseForgeFeaturedRelease(models.Model):
    """Site-only featured state for CurseForge files without a listed Modrinth match."""

    file_id = models.CharField(max_length=32, unique=True)
    project_id = models.CharField(max_length=32)
    is_featured = models.BooleanField(default=False, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"CurseForge file {self.file_id}"


class CommunityNotification(models.Model):
    TYPE_POLL = "poll"
    TYPE_ANNOUNCEMENT = "announcement"
    TYPE_CHOICES = [
        (TYPE_POLL, "Poll"),
        (TYPE_ANNOUNCEMENT, "Announcement"),
    ]
    PRIORITY_NORMAL = "normal"
    PRIORITY_IMPORTANT = "important"
    PRIORITY_CRITICAL = "critical"
    PRIORITY_CHOICES = [
        (PRIORITY_NORMAL, "Normal"),
        (PRIORITY_IMPORTANT, "Important"),
        (PRIORITY_CRITICAL, "Critical"),
    ]

    source_type = models.CharField(max_length=16, choices=TYPE_CHOICES)
    source_id = models.PositiveBigIntegerField()
    title = models.CharField(max_length=180)
    summary = models.CharField(max_length=280, blank=True, default="")
    priority = models.CharField(max_length=12, choices=PRIORITY_CHOICES, default=PRIORITY_NORMAL)
    target_path = models.CharField(max_length=512)
    published_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["source_type", "source_id"], name="unique_notification_source")]
        indexes = [models.Index(fields=["published_at", "id"], name="notification_pub_id_idx")]

    def __str__(self):
        return f"{self.get_source_type_display()}: {self.title}"


class NewsAttachment(models.Model):
    news_post = models.ForeignKey(NewsPost, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to="news-files/%Y/%m/")
    original_name = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.original_name


class WikiPage(models.Model):
    slug = models.SlugField(unique=True)
    title = models.CharField(max_length=180)
    summary = models.CharField(max_length=300, blank=True, default="")
    content = models.TextField()
    source_url = models.URLField(blank=True)
    is_published = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["display_order", "title"]

    def __str__(self):
        return self.title

class EmailOTP(models.Model):
    PURPOSE_SIGNUP = "signup"
    PURPOSE_RESET = "reset"
    PURPOSE_CHOICES = [
        (PURPOSE_SIGNUP, "Signup Verification"),
        (PURPOSE_RESET, "Password Reset"),
    ]

    email = models.EmailField(db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="email_otps",
    )
    purpose = models.CharField(max_length=16, choices=PURPOSE_CHOICES)
    code_hash = models.CharField(max_length=128)
    attempts = models.PositiveSmallIntegerField(default=0)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, blank=True)
    invalidated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["email", "purpose", "created_at"], name="emailotp_email_purpose_idx"),
            models.Index(fields=["user", "purpose", "created_at"], name="emailotp_user_purpose_idx"),
        ]

    def is_expired(self):
        return timezone.now() >= self.expires_at

    def cooldown_remaining(self, now=None):
        now = now or timezone.now()
        remaining = 60 - (now - self.created_at).total_seconds()
        return max(0, math.ceil(remaining))
