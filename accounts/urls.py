from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('register/', views.register_view, name='register'),
    path('login/', auth_views.LoginView.as_view(template_name='accounts/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('users/<int:user_id>/', views.public_profile_view, name='public_profile'),
    path('payouts/start/', views.payout_start_view, name='payout_start'),
    path('payouts/return/', views.payout_return_view, name='payout_return'),
    path('payouts/refresh/', views.payout_refresh_view, name='payout_refresh'),
]
