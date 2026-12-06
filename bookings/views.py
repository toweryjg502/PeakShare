from django.contrib import messages
import logging
from django.db import transaction
from django.db.models import F
from django.http import Http404, HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
import stripe
from django.conf import settings

from accounts.decorators import verified_required
from listings.models import Item

from .availability import is_available
from .forms import (
    BlackoutDateForm, BookingCancelForm, BookingMessageForm, BookingRequestForm,
    BookingReviewForm, ConditionPhotoForm, DisputeForm,
)
from .models import (
    BlackoutDate, Booking, BookingAlert, BookingMessage, BookingReview, ConditionPhoto,
)
from .stripe_payments import create_checkout_session, create_lender_transfer

logger = logging.getLogger(__name__)

@verified_required
def booking_request(request, item_pk):
    item = get_object_or_404(Item, pk=item_pk, is_active=True)
    if item.owner_id == request.user.pk:
        messages.error(request, "You can't book your own listing.")
        return redirect('item_detail', pk=item.pk)

    if request.method == 'POST':
        form = BookingRequestForm(request.POST, item=item)
        if form.is_valid():
            with transaction.atomic():
                # Serialize requests for this listing so a double click or retry
                # cannot create the same active booking twice.
                locked_item = Item.objects.select_for_update().get(pk=item.pk)
                existing_request = Booking.objects.filter(
                    item=locked_item,
                    renter=request.user,
                    start_date=form.cleaned_data['start_date'],
                    end_date=form.cleaned_data['end_date'],
                    status__in=(Booking.Status.PENDING, Booking.Status.APPROVED),
                ).first()
                if existing_request:
                    messages.info(request, 'You already have an active request for these dates.')
                    return redirect('my_bookings')

                if not is_available(
                    locked_item,
                    form.cleaned_data['start_date'],
                    form.cleaned_data['end_date'],
                ):
                    form.add_error(None, 'Those dates are no longer available. Please choose different dates.')
                    return render(request, 'bookings/booking_form.html', {
                        'form': form,
                        'item': item,
                        'max_days': Booking.MAX_DAYS,
                    })

                booking = form.save(commit=False)
                booking.item = locked_item
                booking.renter = request.user
                booking.total_price = locked_item.daily_price * booking.days
                booking.agreement_accepted_at = timezone.now()
                booking.agreement_version = 'ski-risk-demo-v1'
                booking.save()
                BookingAlert.objects.create(
                    recipient=locked_item.owner,
                    booking=booking,
                    kind=BookingAlert.Kind.GEAR_REQUESTED,
                    message=(
                        f'{request.user.get_full_name() or request.user.username} '
                        f'requested {locked_item.title} for {booking.start_date} to {booking.end_date}.'
                    )[:320],
                )
            messages.success(
                request, 'Request sent! The lender will approve or decline it.'
            )
            return redirect('my_bookings')
    else:
        form = BookingRequestForm(item=item)
    return render(request, 'bookings/booking_form.html', {
        'form': form,
        'item': item,
        'max_days': Booking.MAX_DAYS,
    })


@verified_required
def my_bookings(request):
    open_messages_for = request.GET.get('open_messages', '')
    mine = Booking.objects.filter(renter=request.user).exclude(
        status=Booking.Status.DECLINED
    ).select_related(
        'item', 'item__owner'
    ).prefetch_related(
        'condition_photos', 'condition_photos__uploaded_by', 'messages', 'messages__sender'
    )
    incoming = Booking.objects.filter(item__owner=request.user).exclude(
        status=Booking.Status.DECLINED
    ).select_related(
        'item', 'renter'
    ).prefetch_related(
        'condition_photos', 'condition_photos__uploaded_by', 'messages', 'messages__sender'
    )
    def prepare_bookings(queryset):
        bookings = list(queryset)
        for booking in bookings:
            booking.review_submitted = booking.reviews.filter(reviewer=request.user).exists()
            photos = list(booking.condition_photos.all())
            booking.pickup_photo = next(
                (photo for photo in photos if photo.stage == ConditionPhoto.Stage.PICKUP
                 and photo.uploaded_by_id == booking.renter_id), None
            )
            booking.return_photo = next(
                (photo for photo in photos if photo.stage == ConditionPhoto.Stage.RETURN
                 and photo.uploaded_by_id == booking.item.owner_id), None
            )
            booking.booking_messages = list(booking.messages.all())
            booking.open_messages = str(booking.pk) == open_messages_for
        return bookings

    return render(request, 'bookings/my_bookings.html', {
        'my_requests': prepare_bookings(mine.exclude(
            rental_status=Booking.RentalStatus.COMPLETED
        ).order_by('-start_date', '-id')),
        'past_requests': prepare_bookings(mine.filter(
            rental_status=Booking.RentalStatus.COMPLETED
        ).order_by('-updated_at', '-id')),
        'incoming': prepare_bookings(incoming.exclude(
            rental_status=Booking.RentalStatus.COMPLETED
        ).order_by('-start_date', '-id')),
        'past_incoming': prepare_bookings(incoming.filter(
            rental_status=Booking.RentalStatus.COMPLETED
        ).order_by('-updated_at', '-id')),
        'dispute_form': DisputeForm(),
    })


@verified_required
@require_POST
def booking_review(request, pk):
    booking = _booking_for_participant(request, pk)
    if booking.rental_status not in (
        Booking.RentalStatus.RETURNED, Booking.RentalStatus.COMPLETED
    ):
        messages.error(request, 'Reviews are available after the lender confirms receipt of the return.')
        return redirect('my_bookings')
    form = BookingReviewForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Choose a rating from 1 to 5 and try again.')
        return redirect('my_bookings')
    reviewee = booking.item.owner if request.user.pk == booking.renter_id else booking.renter
    _, created = BookingReview.objects.get_or_create(
        booking=booking,
        reviewer=request.user,
        defaults={
            'reviewee': reviewee,
            'rating': int(form.cleaned_data['rating']),
            'comment': form.cleaned_data['comment'],
        },
    )
    messages.success(request, 'Review submitted.') if created else messages.info(
        request, 'You already reviewed this rental.'
    )
    return redirect('my_bookings')


@verified_required
def booking_alert_list(request):
    BookingAlert.objects.filter(
        recipient=request.user,
        read_at__isnull=True,
    ).update(read_at=timezone.now())
    alerts = BookingAlert.objects.filter(recipient=request.user).select_related(
        'booking', 'booking__item'
    ).order_by(F('read_at').asc(nulls_first=True), '-created_at', '-id')
    return render(request, 'bookings/alert_list.html', {'alerts': alerts})


@verified_required
def booking_alert_status(request):
    alerts = BookingAlert.objects.filter(recipient=request.user)
    latest = alerts.order_by('-id').values('id', 'message').first()
    return JsonResponse({
        'unread_count': alerts.filter(read_at__isnull=True).count(),
        'latest': latest,
    })


@verified_required
@require_POST
def booking_alert_open(request, alert_pk):
    alert = get_object_or_404(BookingAlert, pk=alert_pk, recipient=request.user)
    if alert.read_at is None:
        alert.read_at = timezone.now()
        alert.save(update_fields=['read_at'])
    if alert.kind == BookingAlert.Kind.MESSAGE:
        return redirect(
            f"{reverse('my_bookings')}?open_messages={alert.booking_id}"
            f"#messages-{alert.booking_id}"
        )
    if alert.kind == BookingAlert.Kind.REQUEST_DECLINED:
        return redirect('booking_alert_list')
    return redirect(f"{reverse('my_bookings')}#booking-{alert.booking_id}")


@verified_required
@require_POST
def booking_message_send(request, pk):
    booking = _booking_for_participant(request, pk)
    if not booking.messaging_active:
        messages.error(request, 'Messaging is available only while a booking is active.')
        return redirect(f"{reverse('my_bookings')}#booking-{booking.pk}")

    form = BookingMessageForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Enter a message of up to 2,000 characters.')
        return redirect(f"{reverse('my_bookings')}#booking-{booking.pk}")

    with transaction.atomic():
        booking = Booking.objects.select_for_update().select_related(
            'item', 'item__owner', 'renter'
        ).get(pk=booking.pk)
        if request.user.pk not in (booking.renter_id, booking.item.owner_id):
            raise Http404
        if not booking.messaging_active:
            messages.error(request, 'Messaging is available only while a booking is active.')
            return redirect(f"{reverse('my_bookings')}#booking-{booking.pk}")

        BookingMessage.objects.create(
            booking=booking,
            sender=request.user,
            body=form.cleaned_data['body'],
        )
        recipient = booking.item.owner if request.user.pk == booking.renter_id else booking.renter
        sender_name = request.user.get_full_name() or request.user.get_username()
        BookingAlert.objects.create(
            recipient=recipient,
            booking=booking,
            kind=BookingAlert.Kind.MESSAGE,
            message=f'New message from {sender_name} about {booking.item.title}.'[:320],
        )

    messages.success(request, 'Message sent.')
    return redirect(
        f"{reverse('my_bookings')}?open_messages={booking.pk}#messages-{booking.pk}"
    )


def _booking_for_participant(request, pk):
    booking = get_object_or_404(
        Booking.objects.select_related('item', 'item__owner', 'renter'), pk=pk
    )
    if request.user.pk not in (booking.renter_id, booking.item.owner_id):
        raise Http404
    return booking


def _notify_booking_cancelled(booking, actor=None, refund_pending=False, refunded=False):
    if refund_pending:
        message = f'{booking.item.title} was cancelled. The refund is processing.'
    elif refunded:
        message = f'{booking.item.title} was cancelled and the payment was refunded.'
    else:
        message = f'{booking.item.title} was cancelled.'
    participants = (booking.renter, booking.item.owner)
    for participant in participants:
        if actor is None or participant.pk != actor.pk:
            BookingAlert.objects.create(
                recipient=participant,
                booking=booking,
                kind=BookingAlert.Kind.CANCELLATION,
                message=message[:320],
            )


@verified_required
@require_POST
def booking_photo_upload(request, pk, stage):
    if stage not in (ConditionPhoto.Stage.PICKUP, ConditionPhoto.Stage.RETURN):
        raise Http404
    booking = _booking_for_participant(request, pk)
    required_status = (
        Booking.RentalStatus.READY if stage == ConditionPhoto.Stage.PICKUP
        else Booking.RentalStatus.PICKED_UP
    )
    if booking.rental_status != required_status:
        messages.error(request, 'Photos can only be added during the matching handoff stage.')
        return redirect('my_bookings')

    designated_uploader_id = (
        booking.renter_id if stage == ConditionPhoto.Stage.PICKUP
        else booking.item.owner_id
    )
    if request.user.pk != designated_uploader_id:
        messages.error(
            request,
            'The renter adds the pickup photo; the lender adds the return photo.',
        )
        return redirect('my_bookings')
    if ConditionPhoto.objects.filter(booking=booking, stage=stage).exists():
        messages.error(request, 'A photo has already been added for this handoff.')
        return redirect('my_bookings')

    form = ConditionPhotoForm(request.POST, request.FILES)
    if form.is_valid():
        photo = form.save(commit=False)
        photo.booking = booking
        photo.uploaded_by = request.user
        photo.stage = stage
        photo.save()
        recipient = (
            booking.item.owner if stage == ConditionPhoto.Stage.PICKUP
            else booking.renter
        )
        kind = (
            BookingAlert.Kind.PICKUP_PHOTO if stage == ConditionPhoto.Stage.PICKUP
            else BookingAlert.Kind.RETURN_PHOTO
        )
        uploader_name = request.user.get_full_name() or request.user.get_username()
        BookingAlert.objects.create(
            recipient=recipient,
            booking=booking,
            kind=kind,
            message=(
                f'{uploader_name} added the {stage} photo for {booking.item.title}. '
                'Review it and confirm or flag an issue.'
            )[:320],
        )
        messages.success(request, f'{stage.title()} condition photo added.')
    else:
        messages.error(request, 'Choose a valid image file and try again.')
    return redirect('my_bookings')


def _complete_lender_transfer(booking_id, retry_processing=False):
    with transaction.atomic():
        booking = Booking.objects.select_for_update().select_related(
            'item', 'item__owner', 'renter'
        ).get(pk=booking_id)
        lender_confirmed_return = booking.return_lender_confirmed_at
        if (booking.rental_status != Booking.RentalStatus.RETURNED or not lender_confirmed_return
                or booking.payment_status != Booking.PaymentStatus.PAID):
            return False
        if booking.payout_status == Booking.PayoutStatus.TRANSFERRED:
            return True
        if (booking.payout_status == Booking.PayoutStatus.PROCESSING
                and not retry_processing):
            return False
        booking.payout_status = Booking.PayoutStatus.PROCESSING
        booking.save(update_fields=['payout_status', 'updated_at'])

    try:
        transfer = create_lender_transfer(booking)
    except (stripe.StripeError, ValueError):
        logger.exception('Lender transfer failed for booking %s', booking.pk)
        Booking.objects.filter(pk=booking.pk).update(
            payout_status=Booking.PayoutStatus.FAILED,
            updated_at=timezone.now(),
        )
        return False

    with transaction.atomic():
        booking = Booking.objects.select_for_update().get(pk=booking.pk)
        booking.stripe_transfer_id = transfer.id
        booking.payout_status = Booking.PayoutStatus.TRANSFERRED
        booking.rental_status = Booking.RentalStatus.COMPLETED
        booking.save(update_fields=[
            'stripe_transfer_id', 'payout_status', 'rental_status', 'updated_at'
        ])
    return True


@verified_required
@require_POST
def booking_rental_action(request, pk, action):
    if action not in ('pickup', 'return', 'dispute', 'retry-payout'):
        raise Http404
    booking = _booking_for_participant(request, pk)
    is_lender = booking.item.owner_id == request.user.pk
    if action == 'retry-payout' and not is_lender:
        raise Http404
    if action == 'return' and not is_lender:
        messages.error(request, 'The lender confirms receipt of returned gear.')
        return redirect('my_bookings')

    dispute_form = DisputeForm(request.POST) if action == 'dispute' else None
    if dispute_form is not None and not dispute_form.is_valid():
        messages.error(request, 'Enter a short reason before flagging an issue.')
        return redirect('my_bookings')

    if action == 'retry-payout':
        if booking.rental_status != Booking.RentalStatus.RETURNED:
            messages.error(request, 'The item must be returned before a payout can be retried.')
        elif _complete_lender_transfer(booking.pk, retry_processing=True):
            messages.success(request, 'The lender transfer is complete.')
        else:
            messages.error(request, 'The transfer is still processing or failed again.')
        return redirect('my_bookings')

    should_release = False
    with transaction.atomic():
        booking = Booking.objects.select_for_update().select_related(
            'item', 'item__owner', 'renter'
        ).get(pk=booking.pk)
        is_lender = booking.item.owner_id == request.user.pk
        if action == 'dispute':
            if (booking.rental_status == Booking.RentalStatus.DISPUTED
                    or booking.payout_status == Booking.PayoutStatus.PROCESSING):
                messages.error(request, 'A dispute can no longer be opened for this booking.')
            else:
                booking.dispute_previous_status = booking.rental_status
                booking.rental_status = Booking.RentalStatus.DISPUTED
                booking.dispute_reason = dispute_form.cleaned_data['reason']
                booking.dispute_reported_by = request.user
                booking.disputed_at = timezone.now()
                booking.dispute_review_status = Booking.DisputeReviewStatus.OPEN
                booking.dispute_resolution_notes = ''
                booking.dispute_resolved_at = None
                booking.dispute_resolved_by = None
                booking.save(update_fields=[
                    'dispute_previous_status', 'rental_status', 'dispute_reason',
                    'dispute_reported_by', 'disputed_at', 'dispute_review_status',
                    'dispute_resolution_notes', 'dispute_resolved_at',
                    'dispute_resolved_by', 'updated_at',
                ])
                other_party = booking.item.owner if request.user.pk == booking.renter_id else booking.renter
                reporter_name = request.user.get_full_name() or request.user.get_username()
                BookingAlert.objects.create(
                    recipient=other_party,
                    booking=booking,
                    kind=BookingAlert.Kind.DISPUTE,
                    message=(
                        f'{reporter_name} flagged an issue with {booking.item.title}. '
                        + ('The lender transfer is on hold.'
                           if booking.payout_status != Booking.PayoutStatus.TRANSFERRED
                           else 'The lender transfer was already sent; admin review is required.')
                    )[:320],
                )
                messages.success(
                    request,
                    'Issue flagged for admin review.' if booking.payout_status == Booking.PayoutStatus.TRANSFERRED
                    else 'Dispute flagged. The lender transfer is on hold.',
                )
        else:
            stage_status, renter_field, lender_field, required_photo_stage = (
                (Booking.RentalStatus.READY, 'pickup_renter_confirmed_at',
                 'pickup_lender_confirmed_at', ConditionPhoto.Stage.PICKUP)
                if action == 'pickup' else
                (Booking.RentalStatus.PICKED_UP, 'return_renter_confirmed_at',
                 'return_lender_confirmed_at', ConditionPhoto.Stage.RETURN)
            )
            if booking.payment_status != Booking.PaymentStatus.PAID:
                messages.error(request, 'Payment must be confirmed before the handoff.')
            elif booking.rental_status != stage_status:
                messages.error(request, 'The booking is not at that handoff stage.')
            elif not ConditionPhoto.objects.filter(
                booking=booking,
                stage=required_photo_stage,
                uploaded_by=(booking.renter if action == 'pickup' else booking.item.owner),
            ).exists():
                messages.error(
                    request,
                    f'The {"renter" if action == "pickup" else "lender"} must add the '
                    f'{required_photo_stage} photo before either person can confirm.',
                )
            else:
                confirm_field = lender_field if is_lender else renter_field
                already_confirmed = bool(getattr(booking, confirm_field))
                recover_confirmed_return = (
                    action == 'return' and is_lender and already_confirmed
                )
                if already_confirmed and not recover_confirmed_return:
                    messages.info(request, 'You already confirmed this step.')
                else:
                    other_confirmed = action == 'return' or bool(getattr(
                        booking, lender_field if not is_lender else renter_field
                    ))
                    update_fields = ['updated_at']
                    if not already_confirmed:
                        setattr(booking, confirm_field, timezone.now())
                        update_fields.insert(0, confirm_field)
                    if action == 'return':
                        booking.rental_status = Booking.RentalStatus.RETURNED
                        update_fields.append('rental_status')
                        should_release = True
                    elif other_confirmed:
                        booking.rental_status = (
                            Booking.RentalStatus.PICKED_UP
                        )
                        update_fields.append('rental_status')
                    booking.save(update_fields=update_fields)
                    recipient = booking.renter if is_lender else booking.item.owner
                    actor_role = 'lender' if is_lender else 'renter'
                    step = 'pickup' if action == 'pickup' else 'drop-off'
                    if action == 'return':
                        alert_message = (
                            f'The lender confirmed receipt of {booking.item.title}. '
                            'The return is complete.'
                        )
                    elif other_confirmed:
                        alert_message = f'Both sides have confirmed {step} for {booking.item.title}.'
                    else:
                        alert_message = (
                            f'The {actor_role} confirmed {step} for {booking.item.title}. '
                            'Please confirm your side.'
                        )
                    BookingAlert.objects.create(
                        recipient=recipient,
                        booking=booking,
                        kind=(
                            BookingAlert.Kind.PICKUP_CONFIRMED if action == 'pickup'
                            else BookingAlert.Kind.DROPOFF_CONFIRMED
                        ),
                        message=alert_message[:320],
                    )
                    messages.success(
                        request,
                        'Pickup confirmed.' if action == 'pickup' else
                        'Return confirmed.' if not already_confirmed else
                        'Return completion resumed.',
                    )

    if should_release:
        if _complete_lender_transfer(booking.pk):
            messages.success(
                request,
                'Return confirmed. 90% was transferred to the lender’s Stripe balance; '
                'PeakShare retains 10% before Stripe processing fees.'
            )
        else:
            messages.error(
                request,
                'Return is confirmed, but the lender transfer needs a retry. The booking is not completed yet.',
            )
    return redirect('my_bookings')


@verified_required
@require_POST
def booking_checkout(request, pk):
    booking = get_object_or_404(
        Booking.objects.select_related('item', 'item__owner'),
        pk=pk,
        renter=request.user,
    )
    if booking.status != Booking.Status.APPROVED:
        messages.error(request, 'Only approved bookings can be paid.')
        return redirect('my_bookings')
    if booking.payment_status in (
        Booking.PaymentStatus.PAID,
        Booking.PaymentStatus.REFUNDING,
        Booking.PaymentStatus.REFUNDED,
    ):
        messages.info(request, 'This booking has already been paid or refunded.')
        return redirect('my_bookings')
    if not booking.item.owner.stripe_account_id or not booking.item.owner.stripe_payouts_ready:
        messages.error(request, 'The lender must finish Stripe payout setup before you can pay.')
        return redirect('my_bookings')
    if not settings.STRIPE_SECRET_KEY:
        messages.error(request, 'Payments are not configured yet.')
        return redirect('my_bookings')

    try:
        with transaction.atomic():
            booking = Booking.objects.select_for_update().select_related(
                'item', 'item__owner'
            ).get(pk=booking.pk)
            if booking.status != Booking.Status.APPROVED:
                messages.error(request, 'This booking is no longer approved.')
                return redirect('my_bookings')

            stripe.api_key = settings.STRIPE_SECRET_KEY
            if booking.stripe_checkout_session_id:
                existing = stripe.checkout.Session.retrieve(
                    booking.stripe_checkout_session_id
                )
                if existing.status == 'open' and existing.url:
                    return redirect(existing.url)
                if existing.status == 'complete':
                    # The browser can return from Checkout before Stripe's webhook
                    # reaches this app (or when the local listener is not running).
                    # Reconcile a completed, paid session here so the booking does
                    # not remain pending indefinitely.
                    payment_intent = existing.payment_intent
                    if hasattr(payment_intent, 'id'):
                        payment_intent = payment_intent.id
                    if existing.payment_status == 'paid':
                        booking.payment_status = Booking.PaymentStatus.PAID
                        booking.stripe_payment_intent_id = payment_intent or ''
                        booking.rental_status = Booking.RentalStatus.READY
                        booking.save(update_fields=[
                            'payment_status', 'stripe_payment_intent_id',
                            'rental_status', 'updated_at',
                        ])
                        messages.success(request, 'Payment received. Your booking is ready.')
                    else:
                        messages.info(request, 'Payment confirmation is still processing.')
                    return redirect('my_bookings')

            session = create_checkout_session(request, booking)
            booking.stripe_checkout_session_id = session.id
            booking.payment_status = Booking.PaymentStatus.PENDING
            booking.save(update_fields=[
                'stripe_checkout_session_id', 'payment_status', 'updated_at'
            ])
        return redirect(session.url)
    except stripe.StripeError:
        logger.exception('Could not create Checkout Session for booking %s', booking.pk)
        messages.error(request, 'We could not start checkout. Please try again.')
        return redirect('my_bookings')


@csrf_exempt
@require_POST
def stripe_webhook(request):
    if not settings.STRIPE_WEBHOOK_SECRET:
        return HttpResponse('Webhook is not configured.', status=503)
    signature = request.META.get('HTTP_STRIPE_SIGNATURE', '')
    try:
        event = stripe.Webhook.construct_event(
            request.body, signature, settings.STRIPE_WEBHOOK_SECRET
        )
    except (ValueError, stripe.error.SignatureVerificationError):
        return HttpResponseBadRequest('Invalid webhook signature or payload.')

    event_type = event['type']
    if event_type == 'charge.refunded':
        charge = event['data']['object'].to_dict()
        payment_intent = charge.get('payment_intent')
        if isinstance(payment_intent, dict):
            payment_intent = payment_intent.get('id')
        if (payment_intent and charge.get('amount', 0) > 0
                and charge.get('amount_refunded', 0) >= charge.get('amount', 0)):
            with transaction.atomic():
                booking = Booking.objects.select_for_update().filter(
                    stripe_payment_intent_id=payment_intent
                ).first()
                if booking:
                    already_refunded = (
                        booking.payment_status == Booking.PaymentStatus.REFUNDED
                    )
                    booking.payment_status = Booking.PaymentStatus.REFUNDED
                    updates = ['payment_status', 'updated_at']
                    if booking.status == Booking.Status.APPROVED:
                        pickup_started = any((
                            booking.pickup_renter_confirmed_at,
                            booking.pickup_lender_confirmed_at,
                        )) or booking.rental_status not in (
                            Booking.RentalStatus.NOT_STARTED, Booking.RentalStatus.READY
                        )
                        if pickup_started:
                            previous_status = booking.rental_status
                            booking.rental_status = Booking.RentalStatus.DISPUTED
                            booking.dispute_previous_status = previous_status
                            booking.dispute_reason = (
                                'Full Stripe refund was issued after pickup began; admin review required.'
                            )
                            booking.disputed_at = timezone.now()
                            updates.extend([
                                'rental_status', 'dispute_previous_status',
                                'dispute_reason', 'disputed_at',
                            ])
                        else:
                            booking.status = Booking.Status.CANCELLED
                            booking.cancelled_at = timezone.now()
                            booking.cancellation_reason = booking.cancellation_reason or (
                                'Full refund issued through Stripe.'
                            )
                            updates.extend([
                                'status', 'cancelled_at', 'cancellation_reason',
                            ])
                    booking.save(update_fields=updates)
                    if booking.status == Booking.Status.CANCELLED and not already_refunded:
                        _notify_booking_cancelled(booking, refunded=True)
        return HttpResponse(status=200)

    if event_type not in {
        'checkout.session.completed',
        'checkout.session.async_payment_succeeded',
        'checkout.session.async_payment_failed',
        'checkout.session.expired',
    }:
        return HttpResponse(status=200)

    # StripeObject isn't a dict; convert its nested event data before using
    # dictionary helpers such as .get().
    session = event['data']['object'].to_dict()
    booking_id = (session.get('metadata') or {}).get('booking_id')
    if not booking_id:
        return HttpResponse(status=200)

    with transaction.atomic():
        try:
            booking = Booking.objects.select_for_update().get(pk=booking_id)
        except (Booking.DoesNotExist, ValueError, TypeError):
            return HttpResponse(status=200)
        # Ignore old/forged sessions after a newer checkout session was created.
        if booking.stripe_checkout_session_id != session.get('id'):
            return HttpResponse(status=200)
        if booking.payment_status in (
            Booking.PaymentStatus.REFUNDING, Booking.PaymentStatus.REFUNDED
        ):
            return HttpResponse(status=200)

        payment_intent = session.get('payment_intent')
        if isinstance(payment_intent, dict):
            payment_intent = payment_intent.get('id')
        if payment_intent:
            booking.stripe_payment_intent_id = payment_intent

        if event_type in (
            'checkout.session.completed',
            'checkout.session.async_payment_succeeded',
        ) and session.get('payment_status') == 'paid':
            booking.payment_status = Booking.PaymentStatus.PAID
            if booking.status == Booking.Status.APPROVED:
                booking.rental_status = Booking.RentalStatus.READY
        elif event_type == 'checkout.session.async_payment_failed':
            booking.payment_status = Booking.PaymentStatus.FAILED
        elif event_type == 'checkout.session.expired' and booking.payment_status != Booking.PaymentStatus.PAID:
            booking.payment_status = Booking.PaymentStatus.UNPAID

        booking.save(update_fields=[
            'payment_status', 'rental_status', 'stripe_payment_intent_id', 'updated_at'
        ])
    return HttpResponse(status=200)


@verified_required
@require_POST
def booking_action(request, pk, action):
    if action not in ('approve', 'decline', 'cancel'):
        raise Http404
    booking = get_object_or_404(Booking.objects.select_related('item'), pk=pk)
    is_owner = booking.item.owner_id == request.user.pk
    is_renter = booking.renter_id == request.user.pk
    # Strangers get a 404, and only the lender can approve or decline
    if not (is_owner or is_renter):
        raise Http404
    if action in ('approve', 'decline') and not is_owner:
        raise Http404

    cancel_form = BookingCancelForm(request.POST) if action == 'cancel' else None
    if cancel_form is not None and not cancel_form.is_valid():
        messages.error(request, 'Check the cancellation reason and try again.')
        return redirect('my_bookings')

    with transaction.atomic():
        # Lock the item so two approvals can't race (enforced on PostgreSQL)
        Item.objects.select_for_update().get(pk=booking.item_id)
        booking = Booking.objects.select_for_update().select_related(
            'item', 'item__owner', 'renter'
        ).get(pk=booking.pk)

        if action == 'approve':
            if booking.status != Booking.Status.PENDING:
                messages.error(request, 'That request is no longer pending.')
            elif not is_available(booking.item, booking.start_date, booking.end_date,
                                  exclude=booking):
                messages.error(
                    request, 'Those dates are no longer available. Decline this request.'
                )
            else:
                booking.status = Booking.Status.APPROVED
                booking.save(update_fields=['status', 'updated_at'])
                BookingAlert.objects.create(
                    recipient=booking.renter,
                    booking=booking,
                    kind=BookingAlert.Kind.REQUEST_APPROVED,
                    message=f'Your request for {booking.item.title} was approved.',
                )
                messages.success(request, 'Request approved.')

        elif action == 'decline':
            if booking.status != Booking.Status.PENDING:
                messages.error(request, 'That request is no longer pending.')
            else:
                booking.status = Booking.Status.DECLINED
                booking.save(update_fields=['status', 'updated_at'])
                BookingAlert.objects.create(
                    recipient=booking.renter,
                    booking=booking,
                    kind=BookingAlert.Kind.REQUEST_DECLINED,
                    message=f'The lender declined your request for {booking.item.title}.',
                )
                messages.success(request, 'Request declined.')

        else:  # cancel
            if booking.status not in (Booking.Status.PENDING, Booking.Status.APPROVED):
                messages.error(request, "That booking can't be cancelled.")
            elif booking.payment_status == Booking.PaymentStatus.PENDING:
                if not settings.STRIPE_SECRET_KEY or not booking.stripe_checkout_session_id:
                    messages.error(request, 'The open checkout could not be closed. Contact support.')
                else:
                    try:
                        stripe.api_key = settings.STRIPE_SECRET_KEY
                        session = stripe.checkout.Session.retrieve(
                            booking.stripe_checkout_session_id
                        )
                        if session.status == 'open':
                            session = stripe.checkout.Session.expire(session.id)
                    except stripe.StripeError:
                        logger.exception('Could not close checkout for booking %s', booking.pk)
                        messages.error(request, 'Stripe could not close checkout. Try again or contact support.')
                    else:
                        if session.status == 'complete' and session.payment_status == 'paid':
                            payment_intent = session.payment_intent
                            if hasattr(payment_intent, 'id'):
                                payment_intent = payment_intent.id
                            booking.payment_status = Booking.PaymentStatus.PAID
                            booking.stripe_payment_intent_id = payment_intent or ''
                            booking.rental_status = Booking.RentalStatus.READY
                            booking.save(update_fields=[
                                'payment_status', 'stripe_payment_intent_id',
                                'rental_status', 'updated_at',
                            ])
                            messages.info(
                                request,
                                'Payment just completed. Submit the cancellation again to request a refund.',
                            )
                        elif session.status in ('expired', 'complete'):
                            booking.status = Booking.Status.CANCELLED
                            booking.payment_status = Booking.PaymentStatus.UNPAID
                            booking.cancelled_by = request.user
                            booking.cancelled_at = timezone.now()
                            booking.cancellation_reason = cancel_form.cleaned_data['reason']
                            booking.save(update_fields=[
                                'status', 'payment_status', 'cancelled_by', 'cancelled_at',
                                'cancellation_reason', 'updated_at',
                            ])
                            _notify_booking_cancelled(booking, actor=request.user)
                            messages.success(request, 'Checkout closed and booking cancelled.')
                        else:
                            messages.error(request, 'Stripe has not confirmed checkout is closed. Try again shortly.')
            elif booking.payment_status == Booking.PaymentStatus.PAID:
                pickup_started = any((
                    booking.pickup_renter_confirmed_at,
                    booking.pickup_lender_confirmed_at,
                )) or booking.rental_status not in (
                    Booking.RentalStatus.NOT_STARTED, Booking.RentalStatus.READY
                )
                if pickup_started:
                    messages.error(
                        request,
                        'This rental has entered the pickup stage. Flag an issue for admin review instead.',
                    )
                elif not settings.STRIPE_SECRET_KEY or not booking.stripe_payment_intent_id:
                    messages.error(
                        request,
                        'A refund could not be started because payment details are unavailable. Contact support.',
                    )
                else:
                    booking.refund_attempt_count += 1
                    booking.refund_last_attempt_at = timezone.now()
                    booking.refund_last_error = ''
                    booking.save(update_fields=[
                        'refund_attempt_count', 'refund_last_attempt_at',
                        'refund_last_error', 'updated_at',
                    ])
                    try:
                        stripe.api_key = settings.STRIPE_SECRET_KEY
                        # A prior request may have reached Stripe even if our
                        # connection failed. Reconcile before creating another.
                        existing = stripe.Refund.list(
                            payment_intent=booking.stripe_payment_intent_id, limit=100
                        )
                        refund = next((r for r in existing.data if r.status != 'failed'), None)
                        if refund is None:
                            refund = stripe.Refund.create(
                                payment_intent=booking.stripe_payment_intent_id,
                                reason='requested_by_customer',
                                metadata={'booking_id': str(booking.pk)},
                                idempotency_key=(
                                    f'peakshare_booking_{booking.pk}_full_refund_'
                                    f'{booking.refund_attempt_count}'
                                ),
                            )
                    except stripe.StripeError:
                        logger.exception('Refund failed for booking %s', booking.pk)
                        booking.refund_last_error = 'Stripe could not confirm or start the refund.'
                        booking.save(update_fields=['refund_last_error', 'updated_at'])
                        messages.error(
                            request,
                            'Stripe could not start the refund. The booking is unchanged; try again or contact support.',
                        )
                    else:
                        booking.status = Booking.Status.CANCELLED
                        booking.payment_status = (
                            Booking.PaymentStatus.REFUNDED
                            if refund.status == 'succeeded'
                            else Booking.PaymentStatus.REFUNDING
                        )
                        booking.stripe_refund_id = refund.id
                        booking.refund_last_error = ''
                        booking.cancelled_by = request.user
                        booking.cancelled_at = timezone.now()
                        booking.cancellation_reason = cancel_form.cleaned_data['reason']
                        booking.save(update_fields=[
                            'status', 'payment_status', 'stripe_refund_id', 'refund_last_error', 'cancelled_by',
                            'cancelled_at', 'cancellation_reason', 'updated_at',
                        ])
                        _notify_booking_cancelled(
                            booking, actor=request.user,
                            refund_pending=refund.status != 'succeeded',
                            refunded=refund.status == 'succeeded',
                        )
                        messages.success(
                            request,
                            'Booking cancelled and refund issued.' if refund.status == 'succeeded'
                            else 'Booking cancelled. The refund is processing and will update when Stripe confirms it.',
                        )
            elif booking.payment_status in (
                Booking.PaymentStatus.REFUNDING, Booking.PaymentStatus.REFUNDED
            ):
                messages.info(request, 'A refund is already processing or has been issued.')
            else:
                booking.status = Booking.Status.CANCELLED
                booking.cancelled_by = request.user
                booking.cancelled_at = timezone.now()
                booking.cancellation_reason = cancel_form.cleaned_data['reason']
                booking.save(update_fields=[
                    'status', 'cancelled_by', 'cancelled_at', 'cancellation_reason',
                    'updated_at',
                ])
                _notify_booking_cancelled(booking, actor=request.user)
                messages.success(request, 'Booking cancelled.')

    return redirect('my_bookings')

@verified_required
def blackout_manage(request, item_pk):
    # Filtering by owner means other users get a 404
    item = get_object_or_404(Item, pk=item_pk, owner=request.user)
    if request.method == 'POST':
        form = BlackoutDateForm(request.POST, item=item)
        if form.is_valid():
            blackout = form.save(commit=False)
            blackout.item = item
            blackout.save()
            messages.success(request, 'Dates blocked.')
            return redirect('blackout_manage', item_pk=item.pk)
    else:
        form = BlackoutDateForm(item=item)
    upcoming = item.blackout_dates.filter(end_date__gte=timezone.localdate())
    return render(request, 'bookings/blackout_manage.html', {
        'item': item,
        'form': form,
        'blackouts': upcoming,
    })


@verified_required
@require_POST
def blackout_delete(request, pk):
    blackout = get_object_or_404(
        BlackoutDate, pk=pk, item__owner=request.user
    )
    item_pk = blackout.item_id
    blackout.delete()
    messages.success(request, 'Dates are available again.')
    return redirect('blackout_manage', item_pk=item_pk)
