from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from .models import UserProfile, Room, Allocation, Complaint, RoomChangeRequest, Outpass, Announcement


User = get_user_model()

class UserSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "role"]

    def get_role(self, obj):
        return getattr(getattr(obj, "userprofile", None), "role", None)


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = [
            "id", "role",
            "outpass_updates", "room_announcements",
            "maintenance_alerts", "email_notifications",
        ]


# ComplaintSerializer for Complaint model
class ComplaintSerializer(serializers.ModelSerializer):
    class Meta:
        model = Complaint
        fields = ["id", "student", "title", "description", "category", "status", "priority", "created_at", "updated_at"]
        read_only_fields = ["student", "status", "created_at", "updated_at"]


# 🔹 For password change
class PasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True)

    def validate_new_password(self, value):
        validate_password(value)  # ✅ uses Django’s password validators
        return value


class RoomSerializer(serializers.ModelSerializer):
    current_occupancy = serializers.IntegerField(read_only=True)

    class Meta:
        model = Room
        fields = ["id", "room_number", "room_type", "capacity", "is_active", "current_occupancy"]



# --- Combined AllocationSerializer ---
class AllocationSerializer(serializers.ModelSerializer):
    room = RoomSerializer(read_only=True)
    room_id = serializers.PrimaryKeyRelatedField(queryset=Room.objects.all(), source='room', write_only=True)
    roommates = serializers.SerializerMethodField()

    class Meta:
        model = Allocation
        fields = ["id", "student", "room", "room_id", "start_date", "end_date", "roommates"]
        read_only_fields = ["student"]

    def create(self, validated_data):
        request = self.context["request"]
        profile = getattr(request.user, "userprofile", None)
        if profile and profile.role == "student":
            validated_data["student"] = profile
        elif not request.user.is_staff:
            raise serializers.ValidationError("You are not authorized to create an allocation.")
        return super().create(validated_data)

    def get_roommates(self, obj):
        roommates = obj.room.roommates.exclude(id=obj.student.id)
        return UserSerializer([r.user for r in roommates], many=True).data



    class Meta:
        model = Complaint
        fields = ["id", "student", "title", "description", "status", "created_at"]
        read_only_fields = ["student", "status", "created_at"]






class RoomChangeRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = RoomChangeRequest
        fields = ["id", "student", "requested_room", "reason", "status", "created_at", "decided_at"]
        read_only_fields = ["student", "status", "created_at", "decided_at"]


class OutpassSerializer(serializers.ModelSerializer):
    class Meta:
        model = Outpass
        fields = ["id", "student", "reason", "from_date", "to_date", "status", "description", "applied_at"]
        read_only_fields = ["student", "status", "applied_at"]

    def create(self, validated_data):
        req = self.context["request"]
        prof = getattr(req.user, "userprofile", None)
        if prof and prof.role == "student":
            validated_data["student"] = prof
        return super().create(validated_data)



class AnnouncementSerializer(serializers.ModelSerializer):
    is_read = serializers.SerializerMethodField()

    class Meta:
        model = Announcement
        fields = ["id", "title", "message", "priority", "created_at", "is_read"]

    def get_is_read(self, obj):
        user = self.context["request"].user
        prof = getattr(user, "profile", None)
        if prof:
            return obj.read_by.filter(id=prof.id).exists()
        return False