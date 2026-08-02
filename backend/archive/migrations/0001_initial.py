# Generated for the Seoul Robotics High School archive project.

import archive.models
import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="ArchiveYear",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("year", models.PositiveIntegerField(unique=True)),
                ("is_published", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["-year"]},
        ),
        migrations.CreateModel(
            name="GraduationProject",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=200)),
                ("team_members", models.JSONField(default=list)),
                ("description", models.TextField()),
                (
                    "presentation_file",
                    models.FileField(
                        blank=True,
                        null=True,
                        upload_to=archive.models.presentation_upload_path,
                        validators=[archive.models.validate_presentation_file],
                    ),
                ),
                ("website_url", models.URLField(blank=True)),
                (
                    "video_file",
                    models.FileField(
                        blank=True,
                        null=True,
                        upload_to=archive.models.video_upload_path,
                        validators=[archive.models.validate_video_file],
                    ),
                ),
                ("is_published", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "year",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="projects",
                        to="archive.archiveyear",
                    ),
                ),
            ],
            options={"ordering": ["id"]},
        ),
    ]
