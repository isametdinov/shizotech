from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import HoldViewSet, SeatAvailabilityView, SeatViewSet

router = DefaultRouter()
router.register("seats", SeatViewSet, basename="seat")
router.register("holds", HoldViewSet, basename="hold")
urlpatterns = router.urls
urlpatterns += [
    path("events/<uuid:event_id>/availability/", SeatAvailabilityView.as_view(), name="seat-availability"),
]
