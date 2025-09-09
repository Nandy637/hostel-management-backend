from rest_framework.permissions import BasePermission, SAFE_METHODS

def user_role(user):
    return getattr(getattr(user, "profile", None), "role", None)

class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and user_role(request.user) == "admin"

class IsWarden(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and user_role(request.user) == "warden"

class IsStudent(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and user_role(request.user) == "student"

class ReadOnly(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS
