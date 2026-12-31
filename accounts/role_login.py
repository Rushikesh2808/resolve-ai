# Import Django forms
from django import forms

# Import Django authentication form
from django.contrib.auth.forms import AuthenticationForm

# Import validation error
from django.core.exceptions import ValidationError


class RoleLoginForm(AuthenticationForm):

    # Role selection dropdown
    role = forms.ChoiceField(

        label="Login As",

        choices=[

            ("", "Select Role"),

            ("admin", "Admin"),

            ("agent", "Agent"),

            ("customer", "Customer")

        ],

        widget=forms.Select(

            attrs={
                "class": "form-select"
            }

        )

    )

    # Specify field display order
    field_order = [

        "role",

        "username",

        "password"

    ]

    # Validate user's role
    def confirm_login_allowed(self, user):

        # Perform Django's existing authentication checks
        super().confirm_login_allowed(user)

        # Retrieve selected role
        selected_role = self.cleaned_data.get("role")

        # Retrieve actual database role
        if user.is_superuser:

            actual_role = "admin"

        else:

            actual_role = user.role

        # Compare selected and actual roles
        if selected_role != actual_role:

            raise ValidationError(

                "Invalid username, password or role.",

                code="invalid_login"

            )