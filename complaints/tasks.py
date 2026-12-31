import logging
from concurrent.futures import ThreadPoolExecutor
from django.db import close_old_connections
from django.db.models import Case, When, F, Value
from django.utils import timezone
from .models import Complaint, Message
from .ai_service import analyze_complaint, generate_fallback_response, generate_followup_reply

# Configure logger and background executor
logger = logging.getLogger(__name__)
executor = ThreadPoolExecutor(max_workers=2)

# Process complaint in background
def process_complaint(complaint_id):
    close_old_connections()

    try:
        # Retrieve complaint and associated order
        complaint = Complaint.objects.select_related("order").get(id=complaint_id)
        print(f"AI analysis started for CMP{complaint_id}", flush=True)

        # Analyze complaint using Gemini
        result = analyze_complaint(complaint.description, order=complaint.order)

        if not result:
            logger.warning("AI analysis failed for CMP%s", complaint_id)
            return

        # Generate fallback response if required
        if not result.get("suggested_response"):
            result["suggested_response"] = generate_fallback_response(result)
            logger.warning("Fallback generated for CMP%s", complaint_id)

        # AI-related database fields
        ai_fields = ["category", "priority", "sentiment", "summary", "suggested_response"]
        updates = {}

        for field in ai_fields:
            value = result.get(field)

            if value is None:
                continue

            original_value = getattr(complaint, field)

            # Prevent overwriting fields modified during AI processing
            updates[field] = Case(
                When(**{field: original_value}, then=Value(value)),
                default=F(field),
                output_field=Complaint._meta.get_field(field)
            )

        # Save AI results independently of complaint status changes
        if updates:
            updates["updated_at"] = timezone.now()

            updated = Complaint.objects.filter(
                id=complaint_id,
                description=complaint.description,
                order_id=complaint.order_id
            ).update(**updates)

            if updated:
                print(f"AI analysis saved for CMP{complaint_id}", flush=True)
            else:
                logger.warning("Complaint CMP%s changed during analysis.", complaint_id)

    except Complaint.DoesNotExist:
        logger.error("Complaint CMP%s does not exist.", complaint_id)

    except Exception:
        logger.exception("Complaint analysis failed for CMP%s", complaint_id)

    finally:
        close_old_connections()

# Start background processing
def start_complaint_analysis(complaint_id):
    try:
        executor.submit(process_complaint, complaint_id)
    except RuntimeError:
        logger.exception("Unable to start AI analysis for CMP%s", complaint_id)
        
# Generate AI suggestion for a customer follow-up
def process_followup(message_id):
    close_old_connections()

    try:
        # Retrieve customer message and associated information
        message = Message.objects.select_related(
            "complaint", "complaint__order", "complaint__order__product", "sender"
        ).get(id=message_id)

        complaint = message.complaint

        # Process only customer messages
        if message.sender_id != complaint.customer_id:
            return

        if message.reply_status != "pending":
            return

        print(f"Generating AI reply for Message {message_id}", flush=True)

        # Retrieve the previous 10 messages
        previous_messages = Message.objects.filter(
            complaint=complaint,
            pk__lt=message.pk
        ).order_by("-pk")[:10]

        # Arrange messages chronologically
        history = []
        for msg in reversed(list(previous_messages)):
            history.append({
                "sender": "customer" if msg.sender_id == complaint.customer_id else "agent",
                "message": msg.content
            })

        # Generate contextual reply
        reply = generate_followup_reply(complaint, history, message.content)

        if reply:
            Message.objects.filter(pk=message_id, reply_status="pending").update(
                suggested_reply=reply,
                reply_status="completed"
            )
            print(f"AI reply generated for Message {message_id}", flush=True)
        else:
            Message.objects.filter(pk=message_id, reply_status="pending").update(
                reply_status="failed"
            )
            logger.warning("AI reply unavailable for Message %s", message_id)

    except Message.DoesNotExist:
        logger.error("Message %s does not exist.", message_id)

    except Exception:
        logger.exception("Follow-up processing failed for Message %s", message_id)
        Message.objects.filter(pk=message_id, reply_status="pending").update(
            reply_status="failed"
        )

    finally:
        close_old_connections()

# Submit follow-up generation to existing background executor
def start_followup_analysis(message_id):
    try:
        executor.submit(process_followup, message_id)
    except RuntimeError:
        Message.objects.filter(pk=message_id, reply_status="pending").update(
            reply_status="failed"
        )
        logger.exception("Unable to start follow-up processing.")