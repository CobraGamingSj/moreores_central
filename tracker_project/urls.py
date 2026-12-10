from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from tracker import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("tracker.urls")),
    path("login/", views.TrackerLoginView.as_view(), name="login"),
    path("logout/", views.TrackerLogoutView.as_view(), name="logout"),
    path("accounts/signup/", RedirectView.as_view(pattern_name="signup", permanent=False)),
    path("accounts/", include("allauth.urls")),
    path("signup/", views.signup, name="signup"),
]
