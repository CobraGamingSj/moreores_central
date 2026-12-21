from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tracker", "0013_release_site_settings")]

    operations = [
        migrations.AddField(
            model_name="userprofile",
            name="email_issue_updates",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="userprofile",
            name="email_poll_updates",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="userprofile",
            name="email_news_updates",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="userprofile",
            name="email_suggestion_updates",
            field=models.BooleanField(default=True),
        ),
    ]
