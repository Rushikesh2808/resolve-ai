# Import Django settings
from django.conf import settings

# Import logout function
from django.contrib.auth import logout

# Import redirect function
from django.shortcuts import redirect


class RestartLoginMiddleware:

    # Initialize middleware
    def __init__(self, get_response):

        self.get_response = get_response

    # Process incoming requests
    def __call__(self, request):

        # Retrieve current server ID
        run = settings.DEV_RUN_ID

        # Check whether user is logged in
        if request.user.is_authenticated:

            # Retrieve previous server ID
            previous_run = request.session.get("_run")

            # Logout if server has restarted
            if previous_run != run:

                logout(request)

                return redirect("login")

        # Process the current request
        response = self.get_response(request)

        # Store server ID after successful login
        if request.user.is_authenticated:

            if request.session.get("_run") != run:

                request.session["_run"] = run

        return response