import stripe
import logging
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from listings.models import Item
from .models import CustomUser

from . import stripe_connect
from .decorators import verified_required
from .forms import StudentRegistrationForm

logger = logging.getLogger(__name__)

def register_view(request):
    if request.user.is_authenticated:
        return redirect('profile')

    if request.method == 'POST':
        form = StudentRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            user.is_verified = True
            user.save(update_fields=['is_verified'])
            login(request, user)
            messages.success(request, 'Account created. Your @appstate.edu address meets the demo requirement.')
            return redirect('profile')
    else:
        form = StudentRegistrationForm()
    return render(request, 'accounts/register.html', {'form': form})


@login_required
def profile_view(request):
    items = Item.objects.filter(owner=request.user).select_related('category').prefetch_related('photos')
    lender_reviews = request.user.received_reviews.filter(
        reviewer__isnull=False,
        booking__item__owner_id=request.user.pk,
    ).select_related('reviewer', 'booking', 'booking__item').order_by('-created_at')
    renter_reviews = request.user.received_reviews.filter(
        reviewer__isnull=False,
        booking__renter_id=request.user.pk,
    ).select_related('reviewer', 'booking', 'booking__item').order_by('-created_at')
    return render(request, 'accounts/profile.html', {
        'my_listings': items,
        'lender_reviews': lender_reviews,
        'renter_reviews': renter_reviews,
    })


@login_required
def public_profile_view(request, user_id):
    """Show community members role-separated feedback without exposing private account data."""
    profile_user = get_object_or_404(CustomUser, pk=user_id, is_active=True)
    received = profile_user.received_reviews.filter(reviewer__isnull=False)
    lender_reviews = received.filter(
        booking__item__owner_id=profile_user.pk,
    ).select_related('reviewer', 'booking', 'booking__item').order_by('-created_at')
    renter_reviews = received.filter(
        booking__renter_id=profile_user.pk,
    ).select_related('reviewer', 'booking', 'booking__item').order_by('-created_at')
    return render(request, 'accounts/public_profile.html', {
        'profile_user': profile_user,
        'lender_reviews': lender_reviews,
        'renter_reviews': renter_reviews,
        'lender_summary': lender_reviews.aggregate(average=Avg('rating'), count=Count('id')),
        'renter_summary': renter_reviews.aggregate(average=Avg('rating'), count=Count('id')),
    })


# ---------------------------------------------------------------------------
# Lender payout setup (Stripe Connect Express)
# ---------------------------------------------------------------------------

def _onboarding_redirect(request):
    """Send the lender to Stripe's hosted onboarding page."""
    user = request.user
    try:
        url = stripe_connect.create_onboarding_link(
            user.stripe_account_id,
            refresh_url=request.build_absolute_uri(reverse('payout_refresh')),
            return_url=request.build_absolute_uri(reverse('payout_return')),
        )
    except stripe.StripeError:
        logger.exception("Stripe Connect onboarding link creation failed")
        messages.error(request, "We couldn't reach Stripe. Please try again in a moment.")
        return redirect('profile')
    return redirect(url)


@verified_required
@require_POST
def payout_start_view(request):
    user = request.user
    if not user.stripe_account_id:
        try:
            user.stripe_account_id = stripe_connect.create_express_account(user)
        except stripe.StripeError:
            logger.exception("Stripe Connect Express account creation failed")
            user.stripe_account_id = ''
            messages.error(request, "We couldn't reach Stripe. Please try again in a moment.")
            return redirect('profile')
        user.save(update_fields=['stripe_account_id'])
    return _onboarding_redirect(request)


@verified_required
def payout_refresh_view(request):
    """Stripe sends people here when their onboarding link expired."""
    if not request.user.stripe_account_id:
        return redirect('profile')
    return _onboarding_redirect(request)


@verified_required
def payout_return_view(request):
    """Stripe sends people here when they leave onboarding (finished or not)."""
    user = request.user
    if not user.stripe_account_id:
        return redirect('profile')
    try:
        ready = stripe_connect.is_account_ready(user.stripe_account_id)
    except stripe.StripeError:
        messages.error(request, "We couldn't check your payout status. Please try again.")
        return redirect('profile')

    if ready != user.stripe_payouts_ready:
        user.stripe_payouts_ready = ready
        user.save(update_fields=['stripe_payouts_ready'])

    if ready:
        messages.success(request, "Payouts are set up. You can now receive payments for your listings.")
    else:
        messages.info(request, "Payout setup isn't finished yet. You can continue it from your profile.")
    return redirect('profile')
