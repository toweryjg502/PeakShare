from django.contrib import admin
from django.contrib import messages
from django.conf import settings
from django import forms
from django.utils import timezone
import stripe
from django.utils.html import format_html

from .models import (
    BlackoutDate, Booking, BookingAlert, BookingMessage, BookingReview, ConditionPhoto,
)


class BookingAdminForm(forms.ModelForm):
    class Meta:
        model = Booking
        fields = '__all__'

    def clean(self):
        cleaned = super().clean()
        if (cleaned.get('dispute_review_status') == Booking.DisputeReviewStatus.RESOLVED
                and not cleaned.get('dispute_resolution_notes', '').strip()):
            self.add_error(
                'dispute_resolution_notes',
                'Add an internal resolution note before marking the dispute resolved.',
            )
        return cleaned


class ConditionPhotoInline(admin.TabularInline):
    model = ConditionPhoto
    extra = 0
    can_delete = False
    fields = ('stage', 'uploaded_by', 'created_at', 'preview')
    readonly_fields = fields

    @admin.display(description='Photo')
    def preview(self, obj):
        if not obj.image:
            return 'No photo'
        return format_html(
            '<a href="{}" target="_blank" rel="noopener">'
            '<img src="{}" alt="Condition photo" style="max-width: 140px; max-height: 110px;">'
            '</a>', obj.image.url, obj.image.url,
        )


class NeedsReviewFilter(admin.SimpleListFilter):
    title = 'review queue'
    parameter_name = 'review_queue'

    def lookups(self, request, model_admin):
        return (('needs_review', 'Needs review'),)

    def queryset(self, request, queryset):
        if self.value() == 'needs_review':
            return queryset.filter(dispute_review_status__in=(
                Booking.DisputeReviewStatus.OPEN,
                Booking.DisputeReviewStatus.IN_REVIEW,
            ))
        return queryset


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    form = BookingAdminForm
    actions = ('retry_or_reconcile_refunds',)
    list_display = (
        'item', 'renter', 'start_date', 'end_date', 'status',
        'payment_status', 'rental_status', 'payout_status', 'total_price',
        'stripe_refund_id', 'refund_attempt_count', 'refund_last_attempt_at',
        'refund_last_error', 'cancelled_by', 'cancelled_at',
        'dispute_previous_status', 'dispute_reported_by', 'disputed_at',
        'dispute_review_status', 'dispute_resolved_at', 'dispute_resolved_by',
        'dispute_summary',
    )
    list_filter = (
        NeedsReviewFilter, 'dispute_review_status', 'status', 'payment_status',
        'rental_status', 'payout_status', 'cancelled_at',
    )
    search_fields = (
        'item__title', 'renter__username', 'dispute_reason',
        'cancellation_reason', 'stripe_refund_id',
    )
    inlines = (ConditionPhotoInline,)
    list_select_related = ('item', 'renter', 'dispute_reported_by', 'cancelled_by')
    exclude = ('renter_height_cm', 'renter_weight_lb', 'renter_shoe_size_us')
    readonly_fields = (
        'refund_attempt_count',
        'refund_last_attempt_at', 'refund_last_error', 'dispute_resolved_at',
        'dispute_resolved_by',
    )

    def save_model(self, request, obj, form, change):
        if obj.dispute_review_status == Booking.DisputeReviewStatus.RESOLVED:
            if not obj.dispute_resolved_at:
                obj.dispute_resolved_at = timezone.now()
                obj.dispute_resolved_by = request.user
        else:
            obj.dispute_resolved_at = None
            obj.dispute_resolved_by = None
        super().save_model(request, obj, form, change)

    @admin.action(description='Retry or reconcile full Stripe refund')
    def retry_or_reconcile_refunds(self, request, queryset):
        stripe.api_key = settings.STRIPE_SECRET_KEY
        succeeded = pending = failed = 0
        for booking in queryset.select_related('item'):
            if (booking.payment_status not in (
                    Booking.PaymentStatus.PAID, Booking.PaymentStatus.REFUNDING)
                    or not booking.stripe_payment_intent_id):
                failed += 1
                continue
            try:
                existing = stripe.Refund.list(
                    payment_intent=booking.stripe_payment_intent_id, limit=100
                )
                full_amount = int(booking.total_price * 100)
                refund = next((
                    r for r in existing.data
                    if r.status != 'failed' and r.amount == full_amount
                ), None)
                if refund is None:
                    booking.refund_attempt_count += 1
                    booking.refund_last_attempt_at = timezone.now()
                    booking.save(update_fields=[
                        'refund_attempt_count', 'refund_last_attempt_at', 'updated_at'
                    ])
                    refund = stripe.Refund.create(
                        payment_intent=booking.stripe_payment_intent_id,
                        reason='requested_by_customer',
                        metadata={'booking_id': str(booking.pk), 'admin_retry': 'true'},
                        idempotency_key=(
                            f'peakshare_booking_{booking.pk}_full_refund_'
                            f'{booking.refund_attempt_count}'
                        ),
                    )
                booking.stripe_refund_id = refund.id
                booking.refund_last_error = ''
                if refund.status == 'succeeded':
                    booking.payment_status = Booking.PaymentStatus.REFUNDED
                    succeeded += 1
                else:
                    booking.payment_status = Booking.PaymentStatus.REFUNDING
                    pending += 1
                booking.save(update_fields=[
                    'stripe_refund_id', 'refund_last_error', 'payment_status', 'updated_at'
                ])
            except stripe.StripeError as exc:
                booking.refund_last_error = str(exc)[:500] or 'Stripe refund retry failed.'
                booking.save(update_fields=['refund_last_error', 'updated_at'])
                failed += 1
        self.message_user(
            request,
            f'Refunds: {succeeded} confirmed, {pending} processing, {failed} need review.',
            level=messages.WARNING if failed else messages.SUCCESS,
        )

    @admin.display(description='Dispute reason')
    def dispute_summary(self, obj):
        if not obj.dispute_reason:
            return '—'
        return obj.dispute_reason[:90] + ('…' if len(obj.dispute_reason) > 90 else '')


@admin.register(BlackoutDate)
class BlackoutDateAdmin(admin.ModelAdmin):
    list_display = ('item', 'start_date', 'end_date', 'reason')


@admin.register(ConditionPhoto)
class ConditionPhotoAdmin(admin.ModelAdmin):
    list_display = ('booking', 'stage', 'uploaded_by', 'created_at')
    list_filter = ('stage',)


@admin.register(BookingAlert)
class BookingAlertAdmin(admin.ModelAdmin):
    list_display = ('recipient', 'booking', 'kind', 'created_at', 'read_at')
    list_filter = ('kind', 'read_at')
    search_fields = ('recipient__username', 'booking__item__title', 'message')


@admin.register(BookingMessage)
class BookingMessageAdmin(admin.ModelAdmin):
    list_display = ('booking', 'sender', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('booking__item__title', 'sender__username', 'body')
    readonly_fields = ('booking', 'sender', 'body', 'created_at')


@admin.register(BookingReview)
class BookingReviewAdmin(admin.ModelAdmin):
    list_display = ('booking', 'reviewer', 'reviewee', 'rating', 'created_at')
    list_filter = ('rating', 'created_at')
    search_fields = ('booking__item__title', 'reviewer__username', 'reviewee__username', 'comment')
    readonly_fields = ('booking', 'reviewer', 'reviewee', 'rating', 'comment', 'created_at')
