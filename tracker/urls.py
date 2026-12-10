from django.urls import path
from . import views
from django.views.generic import RedirectView, TemplateView

urlpatterns = [
    path("sitemap.xml", views.sitemap, name="sitemap"),
    path("robots.txt", views.robots_txt, name="robots_txt"),
    path("", views.home, name="home"),
    path("privacy-policy/", views.privacy_policy, name="privacy_policy"),
    path("guest/", views.guest_mode, name="guest"),
    path("issues/new/", views.create_issue, name="create_issue"),
    path("issues/<str:public_id>/", views.issue_detail, name="issue_detail"),
    path("issues/<str:public_id>/comment/", views.add_comment, name="add_comment"),
    path("issues/<str:public_id>/status/", views.change_status, name="change_status"),
    path("attachments/<int:attachment_id>/", views.download_attachment, name="download_attachment"),
    path("issue-comment-files/<int:attachment_id>/", views.download_comment_attachment, name="download_comment_attachment"),
    path("suggestions/", views.suggestions, name="suggestions"),
    path("suggestions/new/", views.create_suggestion, name="create_suggestion"),
    path("suggestions/<int:suggestion_id>/", views.suggestion_detail, name="suggestion_detail"),
    path("suggestions/<int:suggestion_id>/comment/", views.add_suggestion_comment, name="add_suggestion_comment"),
    path("suggestions/<int:suggestion_id>/status/", views.change_suggestion_status, name="change_suggestion_status"),
    path("suggestion-files/<int:attachment_id>/", views.download_suggestion_attachment, name="download_suggestion_attachment"),
    path("suggestion-comment-files/<int:attachment_id>/", views.download_suggestion_comment_attachment, name="download_suggestion_comment_attachment"),
    path("polls/", views.polls, name="polls"),
    path("polls/new/", views.create_poll, name="create_poll"),
    path("polls/<int:poll_id>/vote/", views.cast_vote, name="cast_vote"),
    path("polls/<int:poll_id>/active/", views.set_poll_active, name="set_poll_active"),
    path("news/", views.news, name="news"),
    path("news/new/", views.create_news_post, name="create_news_post"),
    path("wiki/", views.wiki, name="wiki"),
    path("ads.txt", views.ads_txt, name="ads_txt"),
    path("favicon.ico", RedirectView.as_view(url="/static/tracker/moreores-gem.png", permanent=True)),
]
