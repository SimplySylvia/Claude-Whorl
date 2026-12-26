"""The pages of the admin."""

from django.urls import path

from shop import views

urlpatterns = [
    path("orders/", views.OrderList.as_view()),
    path("orders/<int:number>/pay/", views.pay),
]
