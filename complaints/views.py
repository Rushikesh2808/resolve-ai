from django.shortcuts import (
    render,
    redirect,
    get_object_or_404
)
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponseForbidden
from django.db import transaction, IntegrityError
from django.views.decorators.http import require_http_methods
from django.views.decorators.cache import never_cache
from orders.models import Order
from .models import Complaint, Message
from .forms import ComplaintForm
from .tasks import start_complaint_analysis, start_followup_analysis
from django.views.decorators.http import require_POST
from django.utils import timezone
from .tasks import start_followup_analysis

# Only logged-in users can register complaints
@login_required
@require_http_methods(["GET", "POST"])
def raise_complaint(request, order_id):

    # Allow only customers
    if request.user.role != "customer":

        return HttpResponseForbidden(
            "Only customers can register complaints."
        )

    # Retrieve customer's order
    order = get_object_or_404(

        Order.objects.select_related("product"),

        id=order_id,

        customer=request.user
    )

    # Check whether a complaint already exists
    existing_complaint = Complaint.objects.filter(

        customer=request.user,

        order=order
    ).order_by("-created_at").first()

    # Prevent duplicate complaint
    if existing_complaint:

        messages.warning(

            request,

            f"Complaint CMP{existing_complaint.id} "
            f"has already been registered for this order."
        )

        return redirect(

            "customer_complaint_detail",

            pk=existing_complaint.id
        )

    # Handle complaint submission
    if request.method == "POST":

        form = ComplaintForm(

            request.POST,

            request.FILES
        )

        if form.is_valid():

            try:

                with transaction.atomic():

                    # Create complaint
                    complaint = form.save(commit=False)

                    # Assign customer
                    complaint.customer = request.user

                    # Associate order
                    complaint.order = order

                    # Automatic agent assignment
                    # is handled by our existing signals
                    complaint.save()

                    # Start AI analysis after database commit
                    transaction.on_commit(

                        lambda: start_complaint_analysis(
                            complaint.id
                        )
                    )

            except IntegrityError:

                # Handle simultaneous duplicate submissions
                existing_complaint = Complaint.objects.filter(

                    customer=request.user,

                    order=order
                ).first()

                if existing_complaint:

                    messages.warning(

                        request,

                        f"Complaint CMP{existing_complaint.id} "
                        f"already exists for this order."
                    )

                    return redirect(

                        "customer_complaint_detail",

                        pk=existing_complaint.id
                    )

                raise

            messages.success(

                request,

                f"Complaint CMP{complaint.id} "
                f"registered successfully!"
            )

            return redirect("dashboard")

    else:

        form = ComplaintForm()

    return render(

        request,

        "complaints/raise_complaint.html",

        {
            "form": form,

            "order": order
        }
    )
    
# Customer complaint details and conversation
@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def customer_complaint_detail(request, pk):
    # Restrict access to customers
    if request.user.role != "customer":
        return HttpResponseForbidden("Only customers can access this page.")

    # Retrieve only the logged-in customer's complaints
    complaints = Complaint.objects.filter(customer=request.user)

    # Handle customer response
    if request.method == "POST":
        with transaction.atomic():
            complaint = get_object_or_404(complaints.select_for_update(), pk=pk)
            reply = request.POST.get("reply", "").strip()

            if not reply:
                messages.error(request, "Please enter a message.")

            elif len(reply) > 2000:
                messages.error(request, "Message cannot exceed 2000 characters.")

            elif complaint.status in ["resolved", "closed"]:
                messages.error(request, "This complaint is no longer active.")

            else:
                # Store customer's response
                new_message = Message.objects.create(
                    complaint=complaint,
                    sender=request.user,
                    content=reply,
                    reply_status="pending"
                )

                # Generate new AI suggestion after saving the message
                transaction.on_commit(
                    lambda: start_followup_analysis(new_message.id)
                )

                messages.success(request, "Your response has been sent successfully.")

        return redirect("customer_complaint_detail", pk=pk)

    # Retrieve complaint and associated information
    complaint = get_object_or_404(
        complaints.select_related("order", "order__product", "agent"),
        pk=pk
    )

    # Retrieve conversation history
    thread = Message.objects.filter(
        complaint=complaint
    ).select_related("sender").order_by("sent_at", "pk")

    # Check whether replies are allowed
    active = complaint.status not in ["resolved", "closed"]

    # Retrieve latest conversation message
    latest_message = thread.order_by("-pk").first()

    # Determine which AI suggestion should be displayed
    suggested_reply = ""
    reply_status = "none"

    if latest_message is None:
        # Display initial complaint suggestion
        suggested_reply = complaint.suggested_response or ""
        reply_status = "completed" if suggested_reply else "unavailable"

    elif latest_message.sender_id == complaint.customer_id:
        # Display suggestion for latest customer message
        suggested_reply = latest_message.suggested_reply
        reply_status = latest_message.reply_status

    else:
        # Agent has already responded
        reply_status = "answered"

    context = {
    "complaint": complaint,
    "thread": thread,
    "active": active
    }

    return render(request, "complaints/customer_complaint_detail.html", context)

# Handle complaint resolution, closure and reopening
@login_required
@require_POST
def update_complaint_status(request, pk):
    action = request.POST.get("action")
    reason = request.POST.get("reason", "").strip()
    user = request.user

    if action == "resolve" and user.role == "agent":
        queryset = Complaint.objects.filter(agent=user)
        redirect_page = "resolve_case"
    elif action in ["close", "reopen"] and user.role == "customer":
        queryset = Complaint.objects.filter(customer=user)
        redirect_page = "customer_complaint_detail"
    else:
        return HttpResponseForbidden("Access denied.")

    with transaction.atomic():
        complaint = get_object_or_404(queryset.select_for_update(), pk=pk)

        if action in ["resolve", "reopen"] and not 1 <= len(reason) <= 2000:
            messages.error(request, "Enter a description within 2000 characters.")
            return redirect(redirect_page, pk=pk)

        # Agent resolves complaint
        if action == "resolve" and complaint.status == "in_progress":
            new_status = "resolved"
            content = f"Resolution provided: {reason}"
            success_message = "Complaint marked as resolved."

        # Customer accepts resolution
        elif action == "close" and complaint.status == "resolved":
            new_status = "closed"
            content = "Customer accepted the resolution and closed the complaint."
            success_message = "Complaint closed successfully."

        # Customer reopens complaint
        elif action == "reopen" and complaint.status == "resolved":
            new_status = "in_progress"
            content = f"Complaint reopened: {reason}"
            success_message = "Complaint reopened successfully."

        else:
            messages.error(request, "Invalid complaint status change.")
            return redirect(redirect_page, pk=pk)

        # Update status only if it has not already changed
        updated = queryset.filter(pk=pk, status=complaint.status).update(
            status=new_status, updated_at=timezone.now()
        )

        if not updated:
            messages.error(request, "Complaint status has already changed.")
            return redirect(redirect_page, pk=pk)

        # Store action in conversation history
        msg = Message.objects.create(
            complaint=complaint,
            sender=user,
            content=content,
            reply_status="pending" if action == "reopen" else "none"
        )

        # Generate AI suggestion for reopened complaint
        if action == "reopen":
            transaction.on_commit(lambda: start_followup_analysis(msg.id))

        messages.success(request, success_message)

    return redirect(redirect_page, pk=pk)