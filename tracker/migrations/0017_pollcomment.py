from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("tracker", "0016_newscomment"),
    ]

    operations = [
        migrations.CreateModel(
            name="PollComment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("author_name", models.CharField(default="Guest", max_length=80)),
                ("body", models.TextField(max_length=5000)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("author", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="poll_comments", to=settings.AUTH_USER_MODEL)),
                ("poll", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="comments", to="tracker.featurepoll")),
            ],
            options={"ordering": ["created_at"]},
        ),
    ]
