from django.contrib.auth import authenticate
from django.http import QueryDict
import json

from django.conf import settings
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken, TokenError

from .models import ArchiveYear, GraduationProject, PresentationUpload
from .storage import enforce_storage_limit, validate_presentation_metadata


class ArchiveYearSerializer(serializers.ModelSerializer):
    project_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = ArchiveYear
        fields = ("id", "year", "is_published", "project_count", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")


class PublicArchiveYearSerializer(serializers.ModelSerializer):
    class Meta:
        model = ArchiveYear
        fields = ("id", "year")


class GraduationProjectSerializer(serializers.ModelSerializer):
    year_value = serializers.IntegerField(source="year.year", read_only=True)
    presentation_url = serializers.SerializerMethodField()
    presentation_file = serializers.FileField(write_only=True, required=False, allow_null=True)
    presentation_upload_id = serializers.UUIDField(write_only=True, required=False)
    has_presentation = serializers.SerializerMethodField()
    remove_presentation_file = serializers.BooleanField(write_only=True, required=False)

    class Meta:
        model = GraduationProject
        fields = (
            "id",
            "year",
            "year_value",
            "title",
            "team_members",
            "description",
            "presentation_file",
            "presentation_upload_id",
            "presentation_url",
            "has_presentation",
            "presentation_original_name",
            "presentation_content_type",
            "presentation_size",
            "website_url",
            "video_link",
            "is_published",
            "created_at",
            "updated_at",
            "remove_presentation_file",
        )
        read_only_fields = (
            "id",
            "created_at",
            "updated_at",
            "year_value",
            "presentation_url",
            "has_presentation",
            "presentation_original_name",
            "presentation_content_type",
            "presentation_size",
        )

    def get_presentation_url(self, obj):
        request = self.context.get("request")
        if not obj.presentation_file:
            return ""
        return request.build_absolute_uri(reverse("management-projects-presentation", args=[obj.pk])) if request else ""

    def get_has_presentation(self, obj):
        return bool(obj.presentation_file)

    def to_internal_value(self, data):
        # QueryDict.copy() deep-copies uploaded files and fails for TemporaryUploadedFile.
        if hasattr(data, "lists"):
            mutable = QueryDict(mutable=True)
            for key, values in data.lists():
                mutable.setlist(key, values)
        else:
            mutable = data.copy()
        if "team_members" in mutable:
            if hasattr(mutable, "getlist"):
                raw_values = mutable.getlist("team_members")
                raw = raw_values[0] if len(raw_values) == 1 else raw_values
                if isinstance(raw, str):
                    try:
                        parsed = json.loads(raw)
                    except json.JSONDecodeError:
                        parsed = [member.strip() for member in raw.split(",")]
                else:
                    parsed = raw
                mutable["team_members"] = json.dumps(parsed)
            elif isinstance(mutable.get("team_members"), str):
                try:
                    mutable["team_members"] = json.loads(mutable["team_members"])
                except json.JSONDecodeError:
                    mutable["team_members"] = [member.strip() for member in mutable["team_members"].split(",")]
        return super().to_internal_value(mutable)

    def validate_team_members(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("팀원 목록은 배열이어야 합니다.")
        cleaned = [str(member).strip() for member in value if str(member).strip()]
        if not cleaned:
            raise serializers.ValidationError("팀원을 한 명 이상 입력하세요.")
        return cleaned

    def validate(self, attrs):
        request = self.context.get("request")
        if request and request.method in {"POST", "PUT", "PATCH"}:
            data = request.data
            if data.get("remove_presentation_file") in {"true", "True", True}:
                attrs["remove_presentation_file"] = True

        if attrs.get("presentation_file") and settings.DIRECT_UPLOADS:
            raise serializers.ValidationError({"presentation_file": "Use presentation_upload_id in direct upload mode."})

        if attrs.get("presentation_file") and attrs.get("presentation_upload_id"):
            raise serializers.ValidationError("Choose either presentation_file or presentation_upload_id, not both.")

        upload_id = attrs.pop("presentation_upload_id", None)
        if upload_id:
            if not request or not request.user or not request.user.is_authenticated:
                raise serializers.ValidationError({"presentation_upload_id": "Authentication is required."})
            try:
                ticket = PresentationUpload.objects.get(id=upload_id, created_by=request.user)
            except PresentationUpload.DoesNotExist as exc:
                raise serializers.ValidationError({"presentation_upload_id": "Upload ticket was not found."}) from exc
            if ticket.status != PresentationUpload.Status.UPLOADED:
                raise serializers.ValidationError({"presentation_upload_id": "Upload ticket is not complete."})
            if ticket.is_expired:
                raise serializers.ValidationError({"presentation_upload_id": "Upload ticket has expired."})
            if ticket.project_id:
                raise serializers.ValidationError({"presentation_upload_id": "Upload ticket is already attached."})
            replacing_project = self.instance if isinstance(self.instance, GraduationProject) else None
            enforce_storage_limit(ticket.actual_size or ticket.expected_size, replacing_project)
            attrs["_presentation_upload"] = ticket

        uploaded_file = attrs.get("presentation_file")
        if uploaded_file:
            validate_presentation_metadata(uploaded_file.name, uploaded_file.content_type, uploaded_file.size)
            replacing_project = self.instance if isinstance(self.instance, GraduationProject) else None
            enforce_storage_limit(uploaded_file.size, replacing_project)
        return attrs

    def update(self, instance, validated_data):
        remove_presentation = validated_data.pop("remove_presentation_file", False)
        ticket = validated_data.pop("_presentation_upload", None)
        uploaded_file = validated_data.get("presentation_file")
        if remove_presentation and instance.presentation_file:
            instance.presentation_file.delete(save=False)
            instance.presentation_file = None
            instance.presentation_original_name = ""
            instance.presentation_content_type = ""
            instance.presentation_size = 0
        if uploaded_file:
            validated_data["presentation_original_name"] = uploaded_file.name
            validated_data["presentation_content_type"] = uploaded_file.content_type or ""
            validated_data["presentation_size"] = uploaded_file.size
        instance = super().update(instance, validated_data)
        if ticket:
            self._attach_ticket(instance, ticket)
        return instance

    def create(self, validated_data):
        validated_data.pop("remove_presentation_file", None)
        ticket = validated_data.pop("_presentation_upload", None)
        uploaded_file = validated_data.get("presentation_file")
        if uploaded_file:
            validated_data["presentation_original_name"] = uploaded_file.name
            validated_data["presentation_content_type"] = uploaded_file.content_type or ""
            validated_data["presentation_size"] = uploaded_file.size
        instance = super().create(validated_data)
        if ticket:
            self._attach_ticket(instance, ticket)
        return instance

    def _attach_ticket(self, instance, ticket):
        with transaction.atomic():
            ticket = PresentationUpload.objects.select_for_update().get(pk=ticket.pk)
            if ticket.status != PresentationUpload.Status.UPLOADED or ticket.project_id:
                raise serializers.ValidationError({"presentation_upload_id": "Upload ticket cannot be attached."})
            instance.presentation_file.name = ticket.object_key
            instance.presentation_original_name = ticket.original_name
            instance.presentation_content_type = ticket.content_type
            instance.presentation_size = ticket.actual_size or ticket.expected_size
            instance.save(
                update_fields=[
                    "presentation_file",
                    "presentation_original_name",
                    "presentation_content_type",
                    "presentation_size",
                    "updated_at",
                ]
            )
            ticket.project = instance
            ticket.status = PresentationUpload.Status.ATTACHED
            ticket.attached_at = timezone.now()
            ticket.save(update_fields=["project", "status", "attached_at"])


class PublicGraduationProjectSerializer(serializers.ModelSerializer):
    year_value = serializers.IntegerField(source="year.year", read_only=True)
    presentation_url = serializers.SerializerMethodField()
    has_presentation = serializers.SerializerMethodField()

    class Meta:
        model = GraduationProject
        fields = (
            "id",
            "year_value",
            "title",
            "team_members",
            "description",
            "presentation_url",
            "has_presentation",
            "presentation_original_name",
            "presentation_content_type",
            "presentation_size",
            "website_url",
            "video_link",
            "created_at",
        )

    def get_presentation_url(self, obj):
        request = self.context.get("request")
        if not obj.presentation_file:
            return ""
        return request.build_absolute_uri(reverse("public-projects-presentation", args=[obj.pk])) if request else ""

    def get_has_presentation(self, obj):
        return bool(obj.presentation_file)


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        request = self.context.get("request")
        user = authenticate(request=request, username=attrs["username"], password=attrs["password"])
        if not user:
            raise serializers.ValidationError("아이디 또는 비밀번호가 올바르지 않습니다.")
        if not (user.is_staff or user.is_superuser):
            raise serializers.ValidationError("관리자 권한이 필요합니다.")
        refresh = RefreshToken.for_user(user)
        return {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": {
                "id": user.id,
                "username": user.username,
                "is_staff": user.is_staff,
                "is_superuser": user.is_superuser,
            },
        }


class RefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField()

    def validate(self, attrs):
        try:
            refresh = RefreshToken(attrs["refresh"])
        except TokenError as exc:
            raise serializers.ValidationError("refresh token이 유효하지 않습니다.") from exc
        return {"access": str(refresh.access_token), "refresh": str(refresh)}


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()

    def validate(self, attrs):
        self.token = attrs["refresh"]
        return attrs

    def save(self, **kwargs):
        try:
            RefreshToken(self.token).blacklist()
        except TokenError:
            pass


def stats_payload():
    presentation_storage_bytes = sum(GraduationProject.objects.values_list("presentation_size", flat=True))
    return {
        "year_count": ArchiveYear.objects.count(),
        "project_count": GraduationProject.objects.count(),
        "published_project_count": GraduationProject.objects.filter(is_published=True, year__is_published=True).count(),
        "presentation_storage_bytes": presentation_storage_bytes,
    }
