from rest_framework.permissions import BasePermission


class IsStudent(BasePermission):
    message = "A student account is required to access this profile."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == request.user.Role.STUDENT
        )
