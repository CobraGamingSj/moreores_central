from django.urls import path
from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("privacy-policy/", TemplateView.as_view(template_name="tracker/privacy_policy.html"), name="privacy_policy"),
    path("guest/", views.guest_mode, name="guest"),
    path("issues/new/", views.create_issue, name="create_issue"),
    path("issues/<str:public_id>/", views.issue_detail, name="issue_detail"),
    path("issues/<str:public_id>/comment/", views.add_comment, name="add_comment"),
    path("issues/<str:public_id>/status/", views.change_status, name="change_status"),
    path("admin/", admin.site.urls),
    path("accounts/", include("allauth.urls")),
    path("", include("tracker.urls")),
    path("attachments/<int:attachment_id>/", views.download_attachment, name="download_attachment"),
    path("ads.txt", lambda request: HttpResponse("google.com, pub-3962401365591781, DIRECT, f08c47fec0942fa0\n", content_type="text/plain"))
]
