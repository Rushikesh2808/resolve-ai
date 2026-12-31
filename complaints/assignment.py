# Import logging
import logging

# Retrieve custom User model
from django.contrib.auth import get_user_model

# Database aggregation functions
from django.db.models import Count, Q

# Retrieve current date and time
from django.utils import timezone

# Configure logger
logger = logging.getLogger(__name__)

# ==================================================
# SELECT LEAST BUSY AGENT
# ==================================================

def choose_agent():

    # Retrieve custom User model
    User = get_user_model()

    # Retrieve active support agents
    agents = User.objects.filter(

        role="agent",

        is_active=True,

        is_superuser=False

    )

    # Calculate active workload
    agents = agents.annotate(

        load=Count(

            "assigned_complaints",

            filter=Q(

                assigned_complaints__status__in=[

                    "pending",

                    "assigned",

                    "in_progress"

                ]

            )

        )

    )

    # Select least busy agent
    agent = agents.order_by(

        "load",

        "pk"

    ).first()

    return agent

# ==================================================
# ASSIGN PREVIOUSLY PENDING COMPLAINTS
# ==================================================

def assign_pending():

    # Import locally to prevent circular imports
    from .models import Complaint

    # Retrieve pending complaints
    pending = Complaint.objects.filter(

        status="pending"

    )

    # Correct complaints that already have an agent
    # but are still marked as pending
    fixed = pending.filter(

        agent__isnull=False

    ).update(

        status="assigned",

        updated_at=timezone.now()

    )

    # Retrieve unassigned complaints
    waiting = pending.filter(

        agent__isnull=True

    )

    # Retrieve complaint IDs
    complaint_ids = list(

        waiting.order_by("pk").values_list(

            "pk",

            flat=True

        )

    )

    # Assign complaints one by one
    for complaint_id in complaint_ids:

        # Find least busy agent
        agent = choose_agent()

        # Stop if no agents are available
        if agent is None:

            logger.warning(
                "No active support agents available."
            )

            break

        # Assign agent and update status
        fixed += waiting.filter(

            pk=complaint_id

        ).update(

            agent=agent,

            status="assigned",

            updated_at=timezone.now()

        )

    # Return number of updated complaints
    return fixed