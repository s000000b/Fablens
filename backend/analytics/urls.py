from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("secom/variables", views.ProcessVariableViewSet, basename="secom-variable")

urlpatterns = [
    path("secom/summary/", views.secom_summary, name="secom-summary"),
    path("", include(router.urls)),
]
