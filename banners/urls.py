from django.urls import path

from . import views

app_name = "banners"

urlpatterns = [
    path("banners/", views.banner_list, name="list"),
    path("banners/table/", views.banner_table, name="table"),
    path("banners/new/", views.banner_create, name="create"),
    path("banners/convert-date/", views.convert_date, name="convert_date"),
    path("banners/<int:banner_id>/edit/", views.banner_edit, name="edit"),
    path("banners/<int:banner_id>/toggle/", views.banner_toggle, name="toggle"),
    path("banners/<int:banner_id>/delete/", views.banner_delete, name="delete"),
]
