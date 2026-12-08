from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("guest/", views.guest_mode, name="guest"),
    path("issues/new/", views.create_issue, name="create_issue"),
    path("issues/<str:public_id>/", views.issue_detail, name="issue_detail"),
    path("issues/<str:public_id>/comment/", views.add_comment, name="add_comment"),
    path("issues/<str:public_id>/status/", views.change_status, name="change_status"),
    path("attachments/<int:attachment_id>/", views.download_attachment, name="download_attachment"),
]
