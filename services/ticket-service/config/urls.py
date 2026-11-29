from django.urls import re_path
from .views import health, ready, service_root

urlpatterns = [
    re_path(r".*health/?$", health),
    re_path(r".*ready/?$", ready),
    re_path(r".*", service_root),
]
