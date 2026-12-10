from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authz.api import ScopedModelViewSet

from .models import ScopedThing


class ScopedThingSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScopedThing
        fields = ["id", "department", "owner", "title"]


class ScopedThingViewSet(ScopedModelViewSet):
    serializer_class = ScopedThingSerializer

    def base_queryset(self):
        return ScopedThing.objects.order_by("pk")


class LeakyView(APIView):
    """Vue qui ne filtre rien : le garde doit la signaler."""

    def get(self, request):
        return Response([])
