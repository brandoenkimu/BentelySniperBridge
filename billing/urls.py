from django.urls import path

from . import views

app_name = "billing"

urlpatterns = [
    path("pricing/", views.pricing, name="pricing"),
    path("billing/", views.billing_home, name="home"),
    path("billing/checkout/<slug:code>/", views.checkout, name="checkout"),
    path("billing/pay/<int:pk>/", views.pay, name="pay"),
    path("billing/pay/<int:pk>/status/", views.pay_status, name="pay_status"),
    path("billing/mpesa/callback/<str:secret>/", views.mpesa_callback, name="callback"),
]
