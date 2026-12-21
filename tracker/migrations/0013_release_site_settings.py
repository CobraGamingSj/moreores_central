from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tracker", "0012_userprofile")]

    operations = [
        migrations.CreateModel(
            name="ReleaseSiteSettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("modrinth_version_id", models.CharField(max_length=64, unique=True)),
                ("curseforge_file_ids", models.JSONField(blank=True, default=list)),
                ("is_featured", models.BooleanField(db_index=True, default=False)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["-updated_at"]},
        ),
    ]
