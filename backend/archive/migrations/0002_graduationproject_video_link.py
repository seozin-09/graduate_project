from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("archive", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="graduationproject",
            name="video_link",
            field=models.URLField(blank=True),
        ),
    ]
