import mimetypes
import posixpath
import uuid
from urllib.parse import quote

import boto3
from botocore.config import Config
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.db.models import Sum

from .models import GraduationProject, PRESENTATION_EXTENSIONS


PRESENTATION_CONTENT_TYPES = {
    "pdf": {"application/pdf"},
    "ppt": {"application/vnd.ms-powerpoint", "application/octet-stream"},
    "pptx": {"application/vnd.openxmlformats-officedocument.presentationml.presentation", "application/octet-stream"},
}


def extension_from_name(filename):
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def validate_presentation_metadata(filename, content_type, size):
    ext = extension_from_name(filename)
    if ext not in PRESENTATION_EXTENSIONS:
        raise ValidationError(f"Allowed presentation extensions: {', '.join(sorted(PRESENTATION_EXTENSIONS))}")

    allowed_types = PRESENTATION_CONTENT_TYPES[ext]
    guessed_type = mimetypes.guess_type(filename)[0]
    effective_type = content_type or guessed_type or "application/octet-stream"
    if effective_type not in allowed_types and guessed_type not in allowed_types:
        raise ValidationError("Unsupported presentation content type.")

    if size <= 0:
        raise ValidationError("File size must be greater than 0.")

    max_bytes = settings.MAX_PRESENTATION_UPLOAD_MB * 1024 * 1024
    if size > max_bytes:
        raise ValidationError(f"Presentation files must be {settings.MAX_PRESENTATION_UPLOAD_MB}MB or smaller.")

    return ext, effective_type


def current_presentation_storage_bytes():
    return GraduationProject.objects.aggregate(total=Sum("presentation_size"))["total"] or 0


def enforce_storage_limit(size, replacing_project=None):
    used = current_presentation_storage_bytes()
    if replacing_project and replacing_project.presentation_size:
        used -= replacing_project.presentation_size
    limit = settings.APP_STORAGE_LIMIT_MB * 1024 * 1024
    if used + size > limit:
        raise ValidationError("Presentation storage limit exceeded.")


def build_object_key(year, filename):
    ext = extension_from_name(filename)
    return posixpath.join("presentations", str(year), f"{uuid.uuid4()}.{ext}")


def b2_enabled():
    return settings.STORAGE_BACKEND == "b2" and settings.DIRECT_UPLOADS


def require_b2_settings():
    missing = [
        name
        for name in ("B2_KEY_ID", "B2_APPLICATION_KEY", "B2_BUCKET_NAME", "B2_ENDPOINT_URL", "B2_REGION_NAME")
        if not getattr(settings, name)
    ]
    if missing:
        raise ImproperlyConfigured(f"Missing B2 settings: {', '.join(missing)}")


def b2_client():
    require_b2_settings()
    return boto3.client(
        "s3",
        endpoint_url=settings.B2_ENDPOINT_URL,
        region_name=settings.B2_REGION_NAME,
        aws_access_key_id=settings.B2_KEY_ID,
        aws_secret_access_key=settings.B2_APPLICATION_KEY,
        config=Config(signature_version="s3v4"),
    )


def presigned_put_url(object_key, content_type):
    client = b2_client()
    return client.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": settings.B2_BUCKET_NAME,
            "Key": object_key,
            "ContentType": content_type,
        },
        ExpiresIn=settings.B2_UPLOAD_URL_EXPIRES_SECONDS,
    )


def presigned_get_url(object_key, original_name="", content_type=""):
    client = b2_client()
    params = {
        "Bucket": settings.B2_BUCKET_NAME,
        "Key": object_key,
    }
    if original_name:
        disposition_type = "inline" if content_type == "application/pdf" else "attachment"
        encoded_name = quote(original_name)
        params["ResponseContentDisposition"] = f"{disposition_type}; filename*=UTF-8''{encoded_name}"
    if content_type:
        params["ResponseContentType"] = content_type

    return client.generate_presigned_url(
        "get_object",
        Params=params,
        ExpiresIn=settings.B2_DOWNLOAD_URL_EXPIRES_SECONDS,
    )


def head_object(object_key):
    client = b2_client()
    return client.head_object(Bucket=settings.B2_BUCKET_NAME, Key=object_key)


def put_object(object_key, file_obj, content_type):
    client = b2_client()
    return client.put_object(
        Bucket=settings.B2_BUCKET_NAME,
        Key=object_key,
        Body=file_obj,
        ContentType=content_type or "application/octet-stream",
    )


def delete_object(object_key):
    if not object_key or not b2_enabled():
        return
    client = b2_client()
    client.delete_object(Bucket=settings.B2_BUCKET_NAME, Key=object_key)


def presentation_access_url(project, request=None):
    if not project.presentation_file:
        return ""
    if b2_enabled():
        return presigned_get_url(
            project.presentation_file.name,
            project.presentation_original_name,
            project.presentation_content_type,
        )
    url = project.presentation_file.url
    return request.build_absolute_uri(url) if request else url
