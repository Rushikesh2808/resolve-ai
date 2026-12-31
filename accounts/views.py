from django.shortcuts import render, redirect

# Import our registration form
from .forms import RegisterForm

# Restrict access to authenticated users
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden

# Import Order and Complaint models
from orders.models import Order
from complaints.models import Complaint

# Handle customer registration
def register_view(request):

    # Check whether the user submitted the form
    if request.method == 'POST':

        # Collect submitted form data
        form = RegisterForm(request.POST)

        # Validate all entered information
        if form.is_valid():

            # Save customer into the database
            form.save()

            # Redirect to login page
            return redirect('login')

    else:
        # Display an empty registration form
        form = RegisterForm()

    # Display form along with any validation errors
    return render(request, 'accounts/register.html',
                {'form': form})
    
# Allow only logged-in users to access dashboards
@login_required
def dashboard(request):

    # Get currently logged-in user
    user = request.user

    # Admin dashboard
    if user.is_superuser or user.role == 'admin':
        return render(request, 'dashboard/admin.html')

    # Agent dashboard
    elif user.role == 'agent':
        return render(request, 'dashboard/agent.html')

    # Customer dashboard
    elif user.role == 'customer':

        # Fetch orders belonging to this customer
        orders = Order.objects.filter(
            customer=user
        ).select_related('product').order_by('-order_date')

        # Fetch complaints registered by this customer
        complaints = Complaint.objects.filter(
            customer=user
        ).order_by('-created_at')

        # Store data in a dictionary
        context = {
            'orders': orders,
            'complaints': complaints,
            'total_orders': orders.count(),
            'total_complaints': complaints.count(),
            'pending_complaints': complaints.filter(
                status='pending'
            ).count(),
        }

        # Send database information to HTML template
        return render(request, 'dashboard/customer.html', context)

    return HttpResponseForbidden("Access denied")