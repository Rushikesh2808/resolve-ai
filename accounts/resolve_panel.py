from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import admin, messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q, OuterRef, Subquery
from django.db import transaction
from django.core.paginator import Paginator
from django.http import HttpResponseForbidden, JsonResponse
from django.views.decorators.http import require_GET, require_http_methods
from django.views.decorators.cache import never_cache
from complaints.models import Complaint, Message
from orders.models import Order

# Completed complaint statuses
COMPLETED_STATUSES = ["resolved", "closed", "cancelled", "canceled"]

# Check whether user is a support agent
def is_agent(user):
    return user.is_active and not user.is_superuser and user.role == "agent"

# ==================================================
# COMMON DASHBOARD
# ==================================================

@never_cache
@login_required
@require_GET
def dashboard(request):
    user = request.user

    if not user.is_active:
        return HttpResponseForbidden("Your account is inactive.")

    # ADMIN DASHBOARD
    if user.is_superuser or user.role == "admin":
        if not admin.site.has_permission(request):
            return render(request, "resolve_panel/no_access.html", status=403)

        # Retrieve registered Django admin applications
        apps = admin.site.get_app_list(request)

        # Retrieve recent administrator activities
        recent = admin.site.get_log_entries(request).filter(user_id=user.pk)[:8]

        context = {
            "apps": apps,
            "recent": recent
        }

        return render(request, "resolve_panel/admin.html", context)

    # CUSTOMER DASHBOARD
    elif user.role == "customer":
        # Find existing complaint associated with each order
        existing_complaint = Complaint.objects.filter(
            order_id=OuterRef("pk"),
            customer=user
        ).order_by("-created_at")

        # Retrieve orders with product and complaint details
        orders = Order.objects.filter(customer=user).select_related("product").annotate(
            existing_complaint_id=Subquery(existing_complaint.values("id")[:1])
        ).order_by("-order_date")

        # Retrieve customer's complaints
        complaints = Complaint.objects.filter(customer=user).select_related(
            "order", "order__product", "agent"
        ).order_by("-created_at")

        context = {
            "orders": orders,
            "complaints": complaints,
            "total_orders": orders.count(),
            "total_complaints": complaints.count(),
            "pending_complaints": complaints.filter(status="pending").count(),
            "active_complaints": complaints.filter(
                status__in=["pending", "assigned", "in_progress"]
            ).count(),
            "resolved_complaints": complaints.filter(
                status__in=["resolved", "closed"]
            ).count()
        }

        return render(request, "dashboard/customer.html", context)

    # AGENT DASHBOARD
    elif is_agent(user):
        # Retrieve complaints assigned to logged-in agent
        mine = Complaint.objects.filter(agent=user).select_related(
            "order", "order__product", "customer"
        )

        # Retrieve available complaint statuses
        choices = list(Complaint._meta.get_field("status").flatchoices)

        # Retrieve search and filter values
        q = request.GET.get("q", "").strip()[:100]
        status = request.GET.get("status", "")
        rows = mine

        # Filter complaints according to status
        if status and status in {str(value) for value, label in choices}:
            rows = rows.filter(status=status)
        else:
            status = ""

        # Search complaints
        if q:
            query = (
                Q(description__icontains=q) |
                Q(order__product__name__icontains=q) |
                Q(customer__username__icontains=q)
            )

            # Search using complaint ID
            number = q.upper().removeprefix("CMP").strip()

            if number.isascii() and number.isdigit() and len(number) <= 18:
                query |= Q(pk=int(number))

            # Search using order ID
            if q.upper().startswith("ORD"):
                order_number = q.upper().removeprefix("ORD").strip()

                if order_number.isascii() and order_number.isdigit() and len(order_number) <= 18:
                    query |= Q(order_id=int(order_number))

            rows = rows.filter(query)

        # Display latest complaints first
        rows = rows.order_by("-created_at", "-pk")

        # Pagination
        paginator = Paginator(rows, 12)
        page = paginator.get_page(request.GET.get("page"))

        context = {
            "total": mine.count(),
            "high": mine.filter(priority="high").count(),
            "page": page,
            "choices": choices,
            "status": status,
            "q": q
        }

        return render(request, "resolve_panel/agent.html", context)

    return HttpResponseForbidden("You do not have permission.")


# ==================================================
# RETRIEVE APPROPRIATE AI SUGGESTION
# ==================================================

def get_reply_data(ticket, latest_message):
    # Original complaint without conversation
    if latest_message is None:
        return {
            "message_id": 0,
            "status": "completed" if ticket.suggested_response else "unavailable",
            "suggestion": ticket.suggested_response or ""
        }

    # Latest message sent by customer
    if latest_message.sender_id == ticket.customer_id:
        return {
            "message_id": latest_message.id,
            "status": latest_message.reply_status,
            "suggestion": latest_message.suggested_reply or ""
        }

    # Agent has already responded
    return {
        "message_id": latest_message.id,
        "status": "answered",
        "suggestion": ""
    }


# ==================================================
# INDIVIDUAL COMPLAINT DETAILS
# ==================================================

@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def case(request, pk):
    # Allow only support agents
    if not is_agent(request.user):
        return HttpResponseForbidden("Only support agents can access this page.")

    # Retrieve complaints assigned to current agent
    mine = Complaint.objects.filter(agent=request.user)

    # HANDLE AGENT REPLY
    if request.method == "POST":
        with transaction.atomic():
            # Verify complaint ownership
            ticket = get_object_or_404(mine.select_for_update(), pk=pk)

            # Retrieve agent reply
            body = request.POST.get("reply", "").strip()

            # Validate reply
            if not body or len(body) > 2000:
                messages.error(request, "Reply must contain between 1 and 2000 characters.")

            elif str(ticket.status).lower() in COMPLETED_STATUSES:
                messages.error(request, "This complaint is no longer active.")

            else:
                # Save agent response
                Message.objects.create(
                    complaint=ticket,
                    sender=request.user,
                    content=body
                )

                messages.success(request, "Reply sent successfully.")

        return redirect("resolve_case", pk=pk)

    # DISPLAY COMPLAINT INFORMATION
    ticket = get_object_or_404(
        mine.select_related("order", "order__product", "customer"),
        pk=pk
    )

    # Retrieve conversation history
    thread = Message.objects.filter(
        complaint=ticket
    ).select_related("sender").order_by("sent_at", "pk")

    # Check whether complaint is active
    active = str(ticket.status).lower() not in COMPLETED_STATUSES

    # Retrieve latest conversation message
    latest_message = thread.order_by("-pk").first()

    # Retrieve appropriate AI-generated suggestion
    reply_data = get_reply_data(ticket, latest_message)

    # Send information to HTML template
    context = {
        "ticket": ticket,
        "thread": thread,
        "active": active,
        "suggested_reply": reply_data["suggestion"],
        "reply_status": reply_data["status"],
        "latest_message_id": reply_data["message_id"]
    }

    return render(request, "resolve_panel/case.html", context)


# ==================================================
# AUTOMATIC AI RESPONSE REFRESH
# ==================================================

@never_cache
@login_required
@require_GET
def get_latest_reply(request, pk):
    # Restrict access to support agents
    if not is_agent(request.user):
        return HttpResponseForbidden("Access denied.")

    # Verify assigned agent
    ticket = get_object_or_404(Complaint, pk=pk, agent=request.user)

    # Retrieve latest message
    latest_message = Message.objects.filter(
        complaint=ticket
    ).order_by("-pk").first()

    # Retrieve latest suggestion
    reply_data = get_reply_data(ticket, latest_message)

    # Return response to JavaScript
    return JsonResponse(reply_data)