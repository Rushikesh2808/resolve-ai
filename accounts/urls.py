from django.urls import path

# Import Django's built-in login and logout views
from django.contrib.auth import views as auth_views

# Import our application views
from . import views

from .role_login import RoleLoginForm
from django.contrib.auth.views import LoginView

from . import resolve_panel

urlpatterns = [

    # Customer registration page
    path('register/', views.register_view, name='register'),

    # Login page
    path(
        "login/",
        LoginView.as_view(
            template_name="accounts/login.html",
            authentication_form=RoleLoginForm,
            redirect_authenticated_user=False
        ),
        name="login"
    ),

    # Logout functionality
    path('logout/', auth_views.LogoutView.as_view(),
        name='logout'),
    
    # Common dashboard URL for all users
    # Role-based dashboard
    path(

        "dashboard/",

        resolve_panel.dashboard,

        name="dashboard"
    ),

    # Individual complaint details for agent
    path(

        "dashboard/case/<int:pk>/",

        resolve_panel.case,

        name="resolve_case"
    ),
    
    # Open dashboard when visiting the root URL
    path('', views.dashboard, name='home'),
    path("dashboard/case/<int:pk>/latest-reply/", 
        resolve_panel.get_latest_reply, 
        name="latest_reply"),
]