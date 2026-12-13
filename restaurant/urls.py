from django.urls import path

from .views import TableListView, TableSelectionView

urlpatterns = [
    path(
        "tables/",
        TableListView.as_view(),
        name="table-list",
    ),

    path(
    "tables/select/",
    TableSelectionView.as_view(),
    name="table-select",
),
]