from django.db import models
from django.conf import settings
from orders.models import Order
from django.core.validators import MinValueValidator, MaxValueValidator
# Django signals
from django.db.models.signals import pre_save, post_save
# Login signal
from django.contrib.auth.signals import user_logged_in
# Signal receiver
from django.dispatch import receiver
# Current date and time
from django.utils import timezone
# Automatic assignment functions
from .assignment import choose_agent, assign_pending, logger

# Stores complaints registered by customers
class Complaint(models.Model):

    # Possible complaint categories
    CATEGORY_CHOICES = [
        ('payment', 'Payment and Refund'),
        ('delivery', 'Delivery'),
        ('product', 'Product Issues'),
        ('cancellation', 'Order Cancellation'),
        ('general', 'General Enquiry'),
    ]

    # Priority levels identified by AI
    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
    ]

    # Different stages of a complaint
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('assigned', 'Assigned'),
        ('in_progress', 'In Progress'),
        ('resolved', 'Resolved'),
        ('closed', 'Closed'),
    ]

    # Customer who registered the complaint
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='complaints',
        limit_choices_to={'role': 'customer'}
    )

    # Order associated with the complaint
    order = models.ForeignKey(
        Order,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    # Support agent assigned to handle the complaint
    agent = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_complaints',
        limit_choices_to={'role': 'agent'}
    )

    # Original complaint entered by the customer
    description = models.TextField()

    # Optional supporting image
    image = models.ImageField(
        upload_to='complaints/',
        blank=True
    )

    # AI-generated complaint category
    category = models.CharField(
        max_length=30,
        choices=CATEGORY_CHOICES,
        blank=True
    )

    # AI-generated priority
    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        blank=True
    )

    # AI-generated customer sentiment
    sentiment = models.CharField(
        max_length=20,
        blank=True
    )

    # AI-generated short complaint summary
    summary = models.TextField(blank=True)

    # AI-generated suggested response for the agent
    suggested_response = models.TextField(blank=True)

    # Current complaint status
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )

    # Automatically store complaint registration time
    created_at = models.DateTimeField(auto_now_add=True)

    # Automatically update whenever complaint is saved
    updated_at = models.DateTimeField(auto_now=True)

        # Prevent multiple complaints for the same order
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["order"],
                name="unique_complaint_per_order"
            )
        ]

    # Display complaint ID and customer username
    def __str__(self):
        return f"CMP{self.id} - {self.customer.username}"
    
# Stores conversations between customers and agents
class Message(models.Model):

    # Each message belongs to a particular complaint
    complaint = models.ForeignKey(
        Complaint,
        on_delete=models.CASCADE,
        related_name='messages'
    )

    # User who sent the message
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )

    # Actual message content
    content = models.TextField()
    
        # AI-generated response for this customer message
    suggested_reply = models.TextField(blank=True, default="")

    # Track AI reply generation
    reply_status = models.CharField(
        max_length=20,
        choices=[
            ("none", "Not Required"),
            ("pending", "Generating"),
            ("completed", "Completed"),
            ("failed", "Failed")
        ],
        default="none"
    )

    # Automatically store message sending time
    sent_at = models.DateTimeField(auto_now_add=True)

    # Display sender and complaint ID
    def __str__(self):
        return f"{self.sender.username} - CMP{self.complaint.id}"
    
# Stores customer feedback after complaint resolution
class Feedback(models.Model):

    # Each complaint can receive only one feedback record
    complaint = models.OneToOneField(
        Complaint,
        on_delete=models.CASCADE,
        related_name='feedback'
    )

    # Customer rating between 1 and 5
    rating = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(5)
        ]
    )

    # Optional written feedback
    comment = models.TextField(blank=True)

    # Automatically store feedback submission time
    created_at = models.DateTimeField(auto_now_add=True)

    # Display complaint ID and rating
    def __str__(self):
        return f"CMP{self.complaint.id} - {self.rating}/5"
    
# ==================================================
# AUTOMATIC AGENT ASSIGNMENT
# ==================================================

@receiver(pre_save, sender=Complaint)
def route_complaint(sender, instance, raw=False, **kwargs):

    # Skip fixture loading
    if raw:
        return

    # Execute only for newly created complaints
    if not instance._state.adding:
        return

    # Do not modify completed complaints
    if instance.status not in ["pending", "assigned"]:
        return

    # Automatically select an agent
    # if one has not already been assigned
    if instance.agent_id is None:

        instance.agent = choose_agent()

    # Update status automatically
    if instance.agent_id:

        instance.status = "assigned"

        print(
            f"Agent assigned successfully: "
            f"{instance.agent.username}"
        )

        print("Complaint Status: Assigned")

    else:

        instance.status = "pending"

        logger.warning(
            "No active support agent available. "
            "Complaint remains pending."
        )

# ==================================================
# AUTOMATIC STATUS UPDATE AFTER AGENT REPLY
# ==================================================

@receiver(post_save, sender=Message)
def first_agent_reply(
    sender,
    instance,
    created,
    raw=False,
    **kwargs
):

    # Execute only for newly created messages
    if not created or raw:
        return

    # Check whether sender is an agent
    if instance.sender.role == "agent":

        # Verify that the message sender is
        # the assigned agent
        updated = Complaint.objects.filter(

            pk=instance.complaint_id,

            agent_id=instance.sender_id,

            status__in=[
                "pending",
                "assigned"
            ]
        ).update(

            status="in_progress",

            updated_at=timezone.now()
        )

        if updated:

            print(
                f"CMP{instance.complaint_id} "
                f"status updated to In Progress."
            )

# ==================================================
# AUTOMATIC ASSIGNMENT OF PENDING COMPLAINTS
# ==================================================

@receiver(user_logged_in)
def process_waiting_complaints(
    sender,
    user,
    **kwargs
):

    # Execute when an active agent logs in
    if (

        user.role == "agent"

        and user.is_active

        and not user.is_superuser
    ):

        # Assign pending complaints
        count = assign_pending()

        if count:

            print(
                f"{count} pending complaints "
                f"assigned or corrected successfully."
            )