# Import Django's form functionality
from django import forms

# Import built-in registration form
from django.contrib.auth.forms import UserCreationForm

# Import our custom User model
from .models import User


# Customer registration form
class RegisterForm(UserCreationForm):

    # Make email compulsory
    email = forms.EmailField(required=True)

    # Connect this form to our User model
    class Meta:
        model = User

        # Fields displayed during registration
        fields = [
            'first_name',
            'last_name',
            'username',
            'email',
            'password1',
            'password2'
        ]