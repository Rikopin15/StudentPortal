from django.urls import path
from . import views

urlpatterns = [
    path("", include("PortalApp.urls")),
    path("", views.login_page, name="login"),
    path("home/", views.home, name="home"),
    path("enrollment/", views.enrollment, name="enrollment"),
]