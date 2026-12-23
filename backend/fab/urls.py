from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("process-steps", views.ProcessStepViewSet, basename="process-step")
router.register("lots", views.LotViewSet, basename="lot")
router.register("wafers", views.WaferViewSet, basename="wafer")

urlpatterns = [
    path("dashboard/summary/", views.dashboard_summary, name="dashboard-summary"),
    path("", include(router.urls)),
]
