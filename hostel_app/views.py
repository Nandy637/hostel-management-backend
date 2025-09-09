from django.utils import timezone
from django.contrib.auth import get_user_model, update_session_auth_hash
from rest_framework import viewsets, permissions, decorators, response, status, generics
from rest_framework.permissions import AllowAny
from rest_framework.serializers import ModelSerializer

from .models import Room, Allocation, Complaint, RoomChangeRequest, Outpass, Announcement, UserProfile
from .serializers import (
    UserSerializer, RoomSerializer, AllocationSerializer, ComplaintSerializer,
    RoomChangeRequestSerializer, OutpassSerializer, AnnouncementSerializer,
    UserProfileSerializer, PasswordChangeSerializer
)
from .permissions import IsAdmin, IsWarden, IsStudent

User = get_user_model()


# ---------------- ME ----------------
class MeViewSet(viewsets.ViewSet):
    def list(self, request):
        return response.Response(UserSerializer(request.user).data)


# ---------------- ROOMS ----------------
class RoomViewSet(viewsets.ModelViewSet):
    queryset = Room.objects.all().order_by("room_number")
    serializer_class = RoomSerializer

    def get_permissions(self):
        if self.request.method in ["POST", "PUT", "PATCH", "DELETE"]:
            return [IsAdmin(), IsWarden()]
        return [permissions.AllowAny()]


# ---------------- ALLOCATION ----------------
class AllocationViewSet(viewsets.ModelViewSet):
    serializer_class = AllocationSerializer

    def get_queryset(self):
        prof = getattr(self.request.user, "userprofile", None)
        if prof and prof.role == "student":
            return Allocation.objects.filter(student=prof, end_date__isnull=True)
        return Allocation.objects.all()

    @decorators.action(detail=False, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def my_room(self, request):
        prof = getattr(request.user, "userprofile", None)
        if not prof or prof.role != "student":
            return response.Response({"detail": "Only students have rooms."}, status=403)

        try:
            allocation = Allocation.objects.get(student=prof, end_date__isnull=True)
        except Allocation.DoesNotExist:
            return response.Response({"detail": "No active room allocation."}, status=404)

        return response.Response(AllocationSerializer(allocation).data)


# ---------------- COMPLAINTS ----------------
class ComplaintViewSet(viewsets.ModelViewSet):
    serializer_class = ComplaintSerializer

    def get_queryset(self):
        prof = getattr(self.request.user, "userprofile", None)
        if prof and prof.role == "student":
            return Complaint.objects.filter(student=prof).order_by("-created_at")
        elif prof and prof.role in ["warden", "admin"]:
            return Complaint.objects.all().order_by("-created_at")
        return Complaint.objects.none()

    def perform_create(self, serializer):
        serializer.save(student=self.request.user.userprofile)

    @decorators.action(methods=["post"], detail=True, permission_classes=[IsWarden])
    def update_status(self, request, pk=None):
        complaint = self.get_object()
        new_status = request.data.get("status")
        if new_status not in dict(Complaint.STATUS_CHOICES):
            return response.Response({"error": "Invalid status"}, status=400)

        complaint.status = new_status
        complaint.save()
        return response.Response({"status": complaint.status})


# ---------------- ROOM CHANGE REQUESTS ----------------
class RoomChangeRequestViewSet(viewsets.ModelViewSet):
    serializer_class = RoomChangeRequestSerializer

    def get_queryset(self):
        prof = getattr(self.request.user, "userprofile", None)
        if prof and prof.role == "student":
            return RoomChangeRequest.objects.filter(student=prof).order_by("-created_at")
        elif prof and prof.role in ["warden", "admin"]:
            return RoomChangeRequest.objects.all().order_by("-created_at")
        return RoomChangeRequest.objects.none()

    def perform_create(self, serializer):
        serializer.save(student=self.request.user.userprofile)

    @decorators.action(methods=["post"], detail=True, permission_classes=[IsWarden])
    def approve(self, request, pk=None):
        rcr = self.get_object()
        rcr.status = "approved"
        rcr.decided_at = timezone.now()
        rcr.save()
        return response.Response({"status": "approved"})

    @decorators.action(methods=["post"], detail=True, permission_classes=[IsWarden])
    def reject(self, request, pk=None):
        rcr = self.get_object()
        rcr.status = "rejected"
        rcr.decided_at = timezone.now()
        rcr.save()
        return response.Response({"status": "rejected"})


# ---------------- OUTPASS ----------------
class OutpassViewSet(viewsets.ModelViewSet):
    serializer_class = OutpassSerializer

    def get_queryset(self):
        prof = getattr(self.request.user, "userprofile", None)
        if prof and prof.role == "student":
            return Outpass.objects.filter(student=prof).order_by("-applied_at")
        elif prof and prof.role in ["warden", "admin"]:
            return Outpass.objects.all().order_by("-applied_at")
        return Outpass.objects.none()

    def perform_create(self, serializer):
        serializer.save(student=self.request.user.userprofile)

    @decorators.action(methods=["post"], detail=True, permission_classes=[IsWarden])
    def approve(self, request, pk=None):
        out = self.get_object()
        out.status = "approved"
        out.decided_at = timezone.now()
        out.warden_comment = request.data.get("comment", "")
        out.save()
        return response.Response({"status": "approved"})

    @decorators.action(methods=["post"], detail=True, permission_classes=[IsWarden])
    def reject(self, request, pk=None):
        out = self.get_object()
        out.status = "rejected"
        out.decided_at = timezone.now()
        out.warden_comment = request.data.get("comment", "")
        out.save()
        return response.Response({"status": "rejected"})


# ---------------- ANNOUNCEMENTS ----------------
class AnnouncementViewSet(viewsets.ModelViewSet):
    serializer_class = AnnouncementSerializer
    queryset = Announcement.objects.all().order_by("-created_at")

    def get_permissions(self):
        if self.action in ["create", "update", "partial_update", "destroy"]:
            return [IsWarden()]
        return super().get_permissions()

    @decorators.action(methods=["post"], detail=True)
    def mark_read(self, request, pk=None):
        announcement = self.get_object()
        prof = getattr(request.user, "userprofile", None)
        if prof:
            announcement.read_by.add(prof)
            return response.Response({"status": "marked as read"})
        return response.Response({"error": "Invalid user"}, status=400)

    @decorators.action(methods=["post"], detail=True)
    def mark_unread(self, request, pk=None):
        announcement = self.get_object()
        prof = getattr(request.user, "userprofile", None)
        if prof:
            announcement.read_by.remove(prof)
            return response.Response({"status": "marked as unread"})
        return response.Response({"error": "Invalid user"}, status=400)


# ---------------- USER PROFILES ----------------
class UserProfileViewSet(viewsets.ModelViewSet):
    serializer_class = UserProfileSerializer
    queryset = UserProfile.objects.all()

    def get_queryset(self):
        prof = getattr(self.request.user, "userprofile", None)
        if prof and prof.role in ["warden", "admin"]:
            return UserProfile.objects.all()
        return UserProfile.objects.filter(user=self.request.user)

    @decorators.action(detail=False, methods=["patch"])
    def update_preferences(self, request):
        prof = request.user.userprofile
        serializer = self.get_serializer(prof, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return response.Response(serializer.data)
        return response.Response(serializer.errors, status=400)

    @decorators.action(detail=False, methods=["post"])
    def change_password(self, request):
        serializer = PasswordChangeSerializer(data=request.data)
        if serializer.is_valid():
            user = request.user
            if not user.check_password(serializer.validated_data["old_password"]):
                return response.Response({"old_password": "Incorrect password"}, status=400)
            user.set_password(serializer.validated_data["new_password"])
            user.save()
            update_session_auth_hash(request, user)
            return response.Response({"status": "password updated"})
        return response.Response(serializer.errors, status=400)


# ---------------- REGISTER API ----------------
from rest_framework import generics
from django.contrib.auth import get_user_model
from rest_framework.serializers import ModelSerializer

User = get_user_model()

class RegisterSerializer(ModelSerializer):
    class Meta:
        model = User
        fields = ("username", "password", "email")
        extra_kwargs = {"password": {"write_only": True}}

    def create(self, validated_data):
        user = User.objects.create_user(**validated_data)
        return user

class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]
