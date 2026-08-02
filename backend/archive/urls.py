from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    LoginView,
    LogoutView,
    ManagementProjectViewSet,
    ManagementYearViewSet,
    MeView,
    PresentationCompleteView,
    PresentationPresignView,
    PresentationUploadDeleteView,
    PublicProjectViewSet,
    PublicYearViewSet,
    RefreshView,
    health,
    management_stats,
)

router = DefaultRouter()
router.register("public/years", PublicYearViewSet, basename="public-years")
router.register("public/projects", PublicProjectViewSet, basename="public-projects")
router.register("management/years", ManagementYearViewSet, basename="management-years")
router.register("management/projects", ManagementProjectViewSet, basename="management-projects")

urlpatterns = [
    path("", include(router.urls)),
    path("health/", health, name="health"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("management/stats/", management_stats, name="management-stats"),
    path("management/uploads/presentation/presign/", PresentationPresignView.as_view(), name="presentation-upload-presign"),
    path("management/uploads/presentation/complete/", PresentationCompleteView.as_view(), name="presentation-upload-complete"),
    path("management/uploads/presentation/<uuid:ticket_id>/", PresentationUploadDeleteView.as_view(), name="presentation-upload-delete"),
]
