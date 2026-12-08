from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models

VERSION_VALIDATOR = RegexValidator(
    regex=r"^\d+(?:\.\d+)*$",
    message="Enter a version using numbers and dots, such as 1.21.6 or 26.3.",
)


class SiteState(models.Model):
    admin_bootstrapped = models.BooleanField(default=False)


class TicketSequence(models.Model):
    LOADER_CHOICES = [("fabric", "Fabric"), ("neoforge", "NeoForge")]
    loader = models.CharField(max_length=12, choices=LOADER_CHOICES)
    version = models.CharField(max_length=32, validators=[VERSION_VALIDATOR])
    last_number = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["loader", "version"], name="unique_loader_version_sequence")]


class Issue(models.Model):
    LOADER_CHOICES = [("fabric", "Fabric"), ("neoforge", "NeoForge")]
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
