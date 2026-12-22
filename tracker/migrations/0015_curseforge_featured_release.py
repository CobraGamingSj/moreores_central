from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tracker", "0014_email_preferences")]

    operations = [
        migrations.CreateModel(
            name="CurseForgeFeaturedRelease",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("file_id", models.CharField(max_length=32, unique=True)),
                ("project_id", models.CharField(max_length=32)),
                ("is_featured", models.BooleanField(db_index=True, default=False)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["-updated_at"]},
        ),
    ]
