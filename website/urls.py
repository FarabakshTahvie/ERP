from django.urls import path, re_path

from . import views_api, views_public

app_name = "website"

urlpatterns = [
    # API همگام‌سازی محتوا (احراز هویت با Bearer token)
    path("api/content/ping/", views_api.ping, name="api_ping"),
    path("api/content/media/missing/", views_api.media_missing, name="api_media_missing"),
    re_path(
        r"^api/content/media/(?P<sha256>[0-9a-f]{64})\.(?P<ext>[a-z0-9]{3,4})$",
        views_api.media_put,
        name="api_media_put",
    ),
    path("api/content/overview/", views_api.overview, name="api_overview"),
    path("api/content/resume/", views_api.resume_commit, name="api_resume"),
    path("api/content/landing/", views_api.landing_commit, name="api_landing"),
    path("api/content/landing/preview/", views_api.landing_preview_create, name="api_landing_preview"),
    path("api/content/articles/", views_api.articles_upsert, name="api_articles"),
    path(
        "api/content/articles/<str:external_id>/unpublish/",
        views_api.articles_unpublish,
        name="api_articles_unpublish",
    ),
    path("robots.txt", views_public.robots_txt, name="robots"),
    path("sitemap.xml", views_public.sitemap_xml, name="sitemap"),
    # صفحه‌های عمومی
    re_path(r"^resume/?$", views_public.resume_page, name="resume"),
    re_path(r"^resume\.pdf$", views_public.resume_pdf, name="resume_pdf"),
    path("articles/", views_public.article_list, name="articles"),
    re_path(r"^articles/(?P<slug>[^/]+)/$", views_public.article_detail, name="article_detail"),
    path("landing-preview/<str:token>/", views_public.landing_preview, name="landing_preview"),
]
