from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.db.models import Count
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import NotFound
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ArchiveYear, GraduationProject, PresentationUpload
from .permissions import IsStaffOrSuperuser
from .serializers import (
    ArchiveYearSerializer,
    GraduationProjectSerializer,
    LoginSerializer,
    LogoutSerializer,
    PublicArchiveYearSerializer,
    PublicGraduationProjectSerializer,
    RefreshSerializer,
    stats_payload,
)
from .storage import (
    b2_enabled,
    build_object_key,
    delete_object,
    enforce_storage_limit,
    head_object,
    presentation_access_url,
    presigned_put_url,
    validate_presentation_metadata,
)


class PublicYearViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = PublicArchiveYearSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return ArchiveYear.objects.filter(is_published=True).order_by("-year")

    @action(detail=True, methods=["get"], url_path="projects")
    def projects(self, request, pk=None):
        year = get_object_or_404(ArchiveYear, year=pk, is_published=True)
        projects = year.projects.filter(is_published=True).order_by("id")
        serializer = PublicGraduationProjectSerializer(projects, many=True, context={"request": request})
        return Response(serializer.data)


class PublicProjectViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = PublicGraduationProjectSerializer
    permission_classes = [AllowAny]
    lookup_field = "pk"

    def get_queryset(self):
        return GraduationProject.objects.filter(is_published=True, year__is_published=True)

    @action(detail=True, methods=["get"], url_path="presentation")
    def presentation(self, request, pk=None):
        project = self.get_object()
        if not project.presentation_file:
            raise NotFound("Presentation file was not found.")
        return HttpResponseRedirect(presentation_access_url(project, request))


class ManagementYearViewSet(viewsets.ModelViewSet):
    serializer_class = ArchiveYearSerializer
    permission_classes = [IsStaffOrSuperuser]

    def get_queryset(self):
        return ArchiveYear.objects.annotate(project_count=Count("projects")).order_by("-year")


class ManagementProjectViewSet(viewsets.ModelViewSet):
    serializer_class = GraduationProjectSerializer
    permission_classes = [IsStaffOrSuperuser]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        queryset = GraduationProject.objects.select_related("year").order_by("id")
        year_id = self.request.query_params.get("year")
        if year_id:
            queryset = queryset.filter(year_id=year_id)
        return queryset

    @action(detail=True, methods=["get"], url_path="presentation")
    def presentation(self, request, pk=None):
        project = self.get_object()
        if not project.presentation_file:
            raise NotFound("Presentation file was not found.")
        return HttpResponseRedirect(presentation_access_url(project, request))


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        return Response(serializer.validated_data)


class RefreshView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RefreshSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.validated_data)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsStaffOrSuperuser]

    def get(self, request):
        user = request.user
        return Response(
            {
                "id": user.id,
                "username": user.username,
                "is_staff": user.is_staff,
                "is_superuser": user.is_superuser,
            }
        )


class PresentationPresignView(APIView):
    permission_classes = [IsStaffOrSuperuser]

    def post(self, request):
        if not b2_enabled():
            return Response({"detail": "Direct upload mode is disabled."}, status=status.HTTP_400_BAD_REQUEST)

        filename = request.data.get("filename") or request.data.get("original_name") or ""
        content_type = request.data.get("content_type") or ""
        try:
            size = int(request.data.get("size") or 0)
            year = int(request.data.get("year") or timezone.now().year)
            _, content_type = validate_presentation_metadata(filename, content_type, size)
            enforce_storage_limit(size)
            object_key = build_object_key(year, filename)
            upload_url = presigned_put_url(object_key, content_type)
        except (ImproperlyConfigured, ValidationError, ValueError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        ticket = PresentationUpload.objects.create(
            created_by=request.user,
            object_key=object_key,
            original_name=filename,
            content_type=content_type,
            expected_size=size,
            expires_at=timezone.now() + timedelta(seconds=settings.B2_UPLOAD_URL_EXPIRES_SECONDS),
        )
        return Response(
            {
                "id": str(ticket.id),
                "upload_url": upload_url,
                "object_key": object_key,
                "headers": {"Content-Type": content_type},
                "expires_at": ticket.expires_at,
            },
            status=status.HTTP_201_CREATED,
        )


class PresentationCompleteView(APIView):
    permission_classes = [IsStaffOrSuperuser]

    def post(self, request):
        upload_id = request.data.get("upload_id") or request.data.get("id")
        ticket = get_object_or_404(PresentationUpload, id=upload_id, created_by=request.user)
        if ticket.status != PresentationUpload.Status.PENDING:
            return Response({"detail": "Upload ticket is not pending."}, status=status.HTTP_400_BAD_REQUEST)
        if ticket.is_expired:
            ticket.status = PresentationUpload.Status.FAILED
            ticket.save(update_fields=["status"])
            return Response({"detail": "Upload ticket has expired."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            metadata = head_object(ticket.object_key)
        except Exception as exc:
            return Response({"detail": f"Uploaded object was not found: {exc}"}, status=status.HTTP_400_BAD_REQUEST)

        actual_size = int(metadata.get("ContentLength") or 0)
        actual_type = metadata.get("ContentType") or ticket.content_type
        if actual_size != ticket.expected_size:
            ticket.status = PresentationUpload.Status.FAILED
            ticket.save(update_fields=["status"])
            return Response({"detail": "Uploaded file size does not match the presigned request."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            validate_presentation_metadata(ticket.original_name, actual_type, actual_size)
            enforce_storage_limit(actual_size)
        except ValidationError as exc:
            ticket.status = PresentationUpload.Status.FAILED
            ticket.save(update_fields=["status"])
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        ticket.actual_size = actual_size
        ticket.content_type = actual_type
        ticket.status = PresentationUpload.Status.UPLOADED
        ticket.save(update_fields=["actual_size", "content_type", "status"])
        return Response(
            {
                "id": str(ticket.id),
                "original_name": ticket.original_name,
                "content_type": ticket.content_type,
                "size": ticket.actual_size,
                "status": ticket.status,
            }
        )


class PresentationUploadDeleteView(APIView):
    permission_classes = [IsStaffOrSuperuser]

    def delete(self, request, ticket_id):
        ticket = get_object_or_404(PresentationUpload, id=ticket_id, created_by=request.user)
        if ticket.status == PresentationUpload.Status.ATTACHED:
            return Response({"detail": "Attached uploads cannot be deleted from the upload ticket endpoint."}, status=status.HTTP_400_BAD_REQUEST)
        delete_object(ticket.object_key)
        ticket.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    return Response({"ok": True})


@api_view(["GET"])
@permission_classes([IsStaffOrSuperuser])
def management_stats(request):
    return Response(stats_payload())
