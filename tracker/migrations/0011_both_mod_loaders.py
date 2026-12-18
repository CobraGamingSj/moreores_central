from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tracker", "0010_issuealias")]

    operations = [
        migrations.AlterField(
            model_name="issue",
            name="loader",
            field=models.CharField(choices=[("fabric", "Fabric"), ("neoforge", "NeoForge"), ("both", "Both (Fabric & NeoForge)")], max_length=12),
        ),
        migrations.AlterField(
            model_name="ticketsequence",
            name="loader",
            field=models.CharField(choices=[("fabric", "Fabric"), ("neoforge", "NeoForge"), ("both", "Both (Fabric & NeoForge)")], max_length=12),
        ),
    ]
