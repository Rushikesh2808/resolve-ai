from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView


urlpatterns = [
    
    path("",RedirectView.as_view(
            pattern_name="login",
            permanent=False
        ),
        name="home"
    ),

    # Admin panel
    path('admin/', admin.site.urls),

    # User authentication and dashboards
    path('', include('accounts.urls')),

    # Complaint-related functionality
    path('complaints/', include('complaints.urls')),

]