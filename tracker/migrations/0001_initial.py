import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def seed_site_state(apps, schema_editor):
    apps.get_model("tracker", "SiteState").objects.get_or_create(pk=1)


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="SiteState",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("admin_bootstrapped", models.BooleanField(default=False)),
            ],
        ),
        migrations.CreateModel(
            name="TicketSequence",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("loader", models.CharField(choices=[("fabric", "Fabric"), ("neoforge", "NeoForge")], max_length=12)),
                ("version", models.CharField(max_length=32, validators=[django.core.validators.RegexValidator(message="Enter a version using numbers and dots, such as 1.21.6 or 26.3.", regex="^\\d+(?:\\.\\d+)*$")])),
                ("last_number", models.PositiveIntegerField(default=0)),
            ],
            options={"constraints": [models.UniqueConstraint(fields=("loader", "version"), name="unique_loader_version_sequence")]},
        ),
        migrations.CreateModel(
            name="Issue",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("public_id", models.CharField(db_index=True, max_length=80, unique=True)),
                ("loader", models.CharField(choices=[("fabric", "Fabric"), ("neoforge", "NeoForge")], max_length=12)),
                ("version", models.CharField(max_length=32, validators=[django.core.validators.RegexValidator(message="Enter a version using numbers and dots, such as 1.21.6 or 26.3.", regex="^\\d+(?:\\.\\d+)*$")])),
                ("number", models.PositiveIntegerField()),
                ("title", models.CharField(max_length=120)),
                ("description", models.TextField()),
                ("status", models.CharField(choices=[("open", "Open"), ("closed", "Closed")], default="open", max_length=10)),
                ("reporter_name", models.CharField(default="Guest", max_length=80)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="reported_issues", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ["-updated_at"],
                "constraints": [models.UniqueConstraint(fields=("loader", "version", "number"), name="unique_ticket_sequence_number")],
            },
        ),
        migrations.CreateModel(
            name="Attachment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("file", models.FileField(upload_to="issue-files/%Y/%m/")),
                ("original_name", models.CharField(max_length=255)),
                ("uploaded_at", models.DateTimeField(auto_now_add=True)),
                ("issue", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="attachments", to="tracker.issue")),
            ],
        ),
        migrations.CreateModel(
            name="Comment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("author_name", models.CharField(default="Guest", max_length=80)),
                ("body", models.TextField(max_length=5000)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("author", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="issue_comments", to=settings.AUTH_USER_MODEL)),
                ("issue", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="comments", to="tracker.issue")),
            ],
            options={"ordering": ["created_at"]},
        ),
        migrations.RunPython(seed_site_state, migrations.RunPython.noop),
    ]
