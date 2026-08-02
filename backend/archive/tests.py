from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta
from rest_framework import status
from rest_framework.test import APITestCase

from .models import ArchiveYear, GraduationProject, PresentationUpload


class ArchiveApiTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user("admin", password="pass12345", is_staff=True)
        self.user = User.objects.create_user("user", password="pass12345")
        self.public_year = ArchiveYear.objects.create(year=2026, is_published=True)
        self.private_year = ArchiveYear.objects.create(year=2025, is_published=False)
        self.public_project = GraduationProject.objects.create(
            year=self.public_year,
            title="공개 작품",
            team_members=["김하나", "이두리"],
            description="설명",
            is_published=True,
        )
        self.private_project = GraduationProject.objects.create(
            year=self.public_year,
            title="비공개 작품",
            team_members=["박세진"],
            description="설명",
            is_published=False,
        )
        self.hidden_by_year_project = GraduationProject.objects.create(
            year=self.private_year,
            title="연도 비공개 작품",
            team_members=["최네모"],
            description="설명",
            is_published=True,
        )

    def login_admin(self):
        response = self.client.post("/api/auth/login/", {"username": "admin", "password": "pass12345"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        return response

    def test_private_year_is_not_in_public_api(self):
        response = self.client.get("/api/public/years/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        years = [item["year"] for item in response.data]
        self.assertEqual(years, [2026])

    def test_private_project_is_not_in_public_api(self):
        response = self.client.get("/api/public/years/2026/projects/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        titles = [item["title"] for item in response.data]
        self.assertEqual(titles, ["공개 작품"])

    def test_published_project_is_hidden_when_year_is_private(self):
        response = self.client.get(f"/api/public/projects/{self.hidden_by_year_project.id}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        response = self.client.get("/api/public/years/2025/projects/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_regular_user_cannot_access_management_api(self):
        login = self.client.post("/api/auth/login/", {"username": "user", "password": "pass12345"}, format="json")
        self.assertEqual(login.status_code, status.HTTP_400_BAD_REQUEST)
        response = self.client.get("/api/management/years/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    @override_settings(FILE_UPLOAD_MAX_MEMORY_SIZE=0)
    def test_admin_login_and_crud(self):
        self.login_admin()
        create_year = self.client.post("/api/management/years/", {"year": 2024, "is_published": True}, format="json")
        self.assertEqual(create_year.status_code, status.HTTP_201_CREATED)
        year_id = create_year.data["id"]

        presentation = SimpleUploadedFile("slides.pdf", b"%PDF-1.4", content_type="application/pdf")
        create_project = self.client.post(
            "/api/management/projects/",
            {
                "year": year_id,
                "title": "신규 작품",
                "team_members": ["A", "B"],
                "description": "작품 설명",
                "presentation_file": presentation,
                "website_url": "https://example.com",
                "video_link": "https://youtu.be/example",
                "is_published": True,
            },
            format="multipart",
        )
        self.assertEqual(create_project.status_code, status.HTTP_201_CREATED, create_project.data)
        self.assertEqual(create_project.data["video_link"], "https://youtu.be/example")
        project_id = create_project.data["id"]

        patch = self.client.patch(f"/api/management/projects/{project_id}/", {"is_published": False}, format="multipart")
        self.assertEqual(patch.status_code, status.HTTP_200_OK)
        self.assertFalse(patch.data["is_published"])

        delete = self.client.delete(f"/api/management/projects/{project_id}/")
        self.assertEqual(delete.status_code, status.HTTP_204_NO_CONTENT)

    def test_deleting_year_cascades_projects(self):
        self.login_admin()
        year_id = self.public_year.id
        response = self.client.delete(f"/api/management/years/{year_id}/")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(GraduationProject.objects.filter(id=self.public_project.id).exists())

    def test_duplicate_year_is_rejected(self):
        self.login_admin()
        response = self.client.post("/api/management/years/", {"year": 2026, "is_published": True}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @override_settings(DIRECT_UPLOADS=True, STORAGE_BACKEND="b2")
    def test_uploaded_ticket_can_be_attached_to_project(self):
        self.login_admin()
        ticket = PresentationUpload.objects.create(
            created_by=self.admin,
            object_key="presentations/2026/example.pdf",
            original_name="example.pdf",
            content_type="application/pdf",
            expected_size=1024,
            actual_size=1024,
            status=PresentationUpload.Status.UPLOADED,
            expires_at=timezone.now() + timedelta(minutes=5),
        )

        response = self.client.post(
            "/api/management/projects/",
            {
                "year": self.public_year.id,
                "title": "Direct upload project",
                "team_members": ["A"],
                "description": "Uploaded through B2",
                "presentation_upload_id": str(ticket.id),
                "video_link": "https://youtu.be/example",
                "is_published": True,
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertTrue(response.data["has_presentation"])
        self.assertEqual(response.data["presentation_original_name"], "example.pdf")
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, PresentationUpload.Status.ATTACHED)

    @override_settings(DIRECT_UPLOADS=True, STORAGE_BACKEND="b2")
    def test_presign_rejects_unsupported_presentation_extension(self):
        self.login_admin()
        response = self.client.post(
            "/api/management/uploads/presentation/presign/",
            {"filename": "video.mp4", "content_type": "video/mp4", "size": 1024, "year": 2026},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
