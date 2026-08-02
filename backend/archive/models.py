import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import pre_delete, pre_save
from django.dispatch import receiver
from django.utils import timezone


PRESENTATION_EXTENSIONS = {"pdf", "ppt", "pptx"}
VIDEO_EXTENSIONS = {"mp4", "webm", "mov"}


def uuid_file_name(prefix, filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return f"{prefix}/{uuid.uuid4()}.{ext}"


def presentation_upload_path(instance, filename):
    return uuid_file_name("presentations", filename)


def video_upload_path(instance, filename):
    return uuid_file_name("videos", filename)


def validate_extension(value, allowed):
    ext = value.name.rsplit(".", 1)[-1].lower() if "." in value.name else ""
    if ext not in allowed:
        raise ValidationError(f"허용되지 않는 파일 형식입니다. 허용 확장자: {', '.join(sorted(allowed))}")


def validate_size(value, max_mb):
    if value.size > max_mb * 1024 * 1024:
        raise ValidationError(f"파일 크기는 {max_mb}MB 이하여야 합니다.")


def validate_presentation_file(value):
    validate_extension(value, PRESENTATION_EXTENSIONS)
    validate_size(value, settings.MAX_PRESENTATION_UPLOAD_MB)


def validate_video_file(value):
    validate_extension(value, VIDEO_EXTENSIONS)
    validate_size(value, getattr(settings, "MAX_VIDEO_UPLOAD_MB", 500))


class ArchiveYear(models.Model):
    year = models.PositiveIntegerField(unique=True)
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-year"]

    def __str__(self):
        return str(self.year)


class GraduationProject(models.Model):
    year = models.ForeignKey(ArchiveYear, related_name="projects", on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    team_members = models.JSONField(default=list)
    description = models.TextField()
    presentation_file = models.FileField(
        upload_to=presentation_upload_path,
        validators=[validate_presentation_file],
        blank=True,
        null=True,
    )
    presentation_original_name = models.CharField(max_length=255, blank=True)
    presentation_content_type = models.CharField(max_length=120, blank=True)
    presentation_size = models.PositiveBigIntegerField(default=0)
    website_url = models.URLField(blank=True)
    video_link = models.URLField(blank=True)
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.title

    def clean(self):
        if not isinstance(self.team_members, list) or not all(isinstance(member, str) for member in self.team_members):
            raise ValidationError({"team_members": "팀원 목록은 문자열 배열이어야 합니다."})

    def delete_files(self):
        if self.presentation_file:
            self.presentation_file.delete(save=False)

    def delete(self, *args, **kwargs):
        self.delete_files()
        return super().delete(*args, **kwargs)


def delete_replaced_file(instance, field_name):
    if not instance.pk:
        return
    try:
        previous = GraduationProject.objects.get(pk=instance.pk)
    except GraduationProject.DoesNotExist:
        return
    previous_file = getattr(previous, field_name)
    current_file = getattr(instance, field_name)
    if previous_file and previous_file.name and previous_file.name != getattr(current_file, "name", None):
        if settings.STORAGE_BACKEND == "b2":
            from .storage import delete_object

            delete_object(previous_file.name)
        else:
            previous_file.delete(save=False)


@receiver(pre_save, sender=GraduationProject)
def delete_replaced_files(sender, instance, **kwargs):
    delete_replaced_file(instance, "presentation_file")


@receiver(pre_delete, sender=GraduationProject)
def delete_project_files(sender, instance, **kwargs):
    if settings.STORAGE_BACKEND == "b2" and instance.presentation_file:
        from .storage import delete_object

        delete_object(instance.presentation_file.name)
    else:
        instance.delete_files()


class PresentationUpload(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        UPLOADED = "uploaded", "Uploaded"
        ATTACHED = "attached", "Attached"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="presentation_uploads", on_delete=models.CASCADE)
    project = models.ForeignKey(
        GraduationProject,
        related_name="presentation_uploads",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    object_key = models.CharField(max_length=500, unique=True)
    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=120)
    expected_size = models.PositiveBigIntegerField()
    actual_size = models.PositiveBigIntegerField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    attached_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.original_name} ({self.status})"

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at
