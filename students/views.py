from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from .models import StudentProfile
from .permissions import IsStudent
from .serializers import StudentProfileSerializer


class StudentProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = StudentProfileSerializer
    permission_classes = (IsAuthenticated, IsStudent)
    http_method_names = ("get", "patch", "head", "options")

    def get_object(self):
        profile, _ = StudentProfile.objects.get_or_create(user=self.request.user)
        return profile
