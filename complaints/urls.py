from django.urls import path
from . import views


urlpatterns = [

    # Receive order ID dynamically through URL
    path(
        'raise/<int:order_id>/',
        views.raise_complaint,
        name='raise_complaint'
    ),
    
    path("detail/<int:pk>/", 
        views.customer_complaint_detail, 
        name="customer_complaint_detail"
    ),
    
    path("status/<int:pk>/", 
        views.update_complaint_status, 
        name="update_complaint_status"),
]