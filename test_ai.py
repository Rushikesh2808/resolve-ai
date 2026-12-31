from django.contrib.auth import get_user_model

User = get_user_model()

print(
    list(
        User.objects.values(
            "id",
            "username",
            "role",
            "is_active",
            "is_superuser"
        )
    )
)