# Import Django's database model functionality
from django.db import models

# Import project settings to access our custom User model
from django.conf import settings


# Product model stores product information
class Product(models.Model):

    # Product name with a maximum of 100 characters
    name = models.CharField(max_length=100)

    # Product price with 10 total digits and 2 decimal places
    price = models.DecimalField(max_digits=10, decimal_places=2)

    # Display product name instead of Product object (1)
    def __str__(self):
        return self.name


# Order model stores customer purchase details
class Order(models.Model):

    # List of possible order statuses
    # First value is stored in DB, second is displayed to users
    STATUS = [
        ('pending', 'Pending'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
        ('returned', 'Returned'),
    ]

    # Connect each order to a customer
    # One customer can have multiple orders
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,              # Custom User model
        on_delete=models.CASCADE,              # Delete orders if customer is deleted
        limit_choices_to={'role': 'customer'}  # Only show customers in forms
    )

    # Connect each order to a product
    # One product can be associated with multiple orders
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT  # Prevent deletion of ordered products
    )

    # Automatically store date and time when order is created
    order_date = models.DateTimeField(auto_now_add=True)

    # Store the current order status
    status = models.CharField(
        max_length=20,
        choices=STATUS,      # Restrict form choices to predefined statuses
        default='pending'    # Default status for new orders
    )

    # Store payment status such as Paid, Pending or Failed
    payment_status = models.CharField(
        max_length=20,
        default='Paid'
    )

    # Store refund status such as Not Initiated, Processing or Completed
    refund_status = models.CharField(
        max_length=20,
        default='Not Initiated'
    )

    # Display order ID along with product name
    # Example: ORD1 - HP Laptop
    def __str__(self):
        return f"ORD{self.id} - {self.product.name}"