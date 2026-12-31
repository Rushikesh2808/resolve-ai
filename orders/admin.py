# Import Django's built-in admin module
from django.contrib import admin

# Import Product and Order models from models.py
from .models import Product, Order


# Register Product model in the Django admin panel
# Allows admin to add, view, update and delete products
admin.site.register(Product)


# Register Order model in the Django admin panel
# Allows admin to add, view, update and delete orders
admin.site.register(Order)