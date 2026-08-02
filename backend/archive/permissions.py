from rest_framework.permissions import BasePermission


class IsStaffOrSuperuser(BasePermission):
    message = "관리자 권한이 필요합니다."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and (user.is_staff or user.is_superuser))
