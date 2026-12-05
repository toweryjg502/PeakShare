<div align="center">

# 🏔️ PeakShare

### Peer-to-peer ski and snowboard rentals for the App State community

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-092E20?style=for-the-badge&logo=django&logoColor=white)
![Status](https://img.shields.io/badge/status-early%20development-orange?style=for-the-badge)

[About](#about) · [Features](#features) · [Tech stack](#tech-stack) · [Get started](#get-started) · [Stripe testing](#test-stripe-checkout) · [Roadmap](#roadmap) · [Team](#team)

</div>

---

> PeakShare is an early-development Information Systems senior project at Appalachian State University. The app is intended for App State students, faculty, and staff. It is not affiliated with or endorsed by Appalachian State University.

## About

Skiing and snowboarding can be expensive, while useful gear often sits unused in closets and storage units. PeakShare is a campus-focused marketplace concept that helps Appalachian State community members rent skis, snowboards, boots, and related winter sports equipment from one another. The project scope is limited to winter sports gear.

Lenders can list gear and set availability. Renters can browse listings, request dates, and pay through a Stripe test-mode checkout flow. The project is being developed as an MVP and is not ready for public, live-payment use.

## Features

- **Campus accounts:** registration accepts email addresses ending in `@appstate.edu`; the class demo does not verify inbox ownership.
- **Winter gear listings:** categories, descriptions, daily prices, condition, pickup instructions, photos, equipment length, boot size, and optional rider fit ranges.
- **Browse and search:** filter by keyword, category, condition, price range, and availability dates; sort by newest, price, or title.
- **Booking and availability:** date requests, lender approval, blackout dates, and conflict checks.
- **Booking alerts:** alerts for new gear requests, approvals, and confirmed pickup and drop-off milestones.
- **Booking messages:** private text conversations between the renter and lender while the booking is active.
- **Stripe Connect test flow:** lender onboarding, card checkout, webhook payment updates, and lender transfers after both sides confirm return.
- **Rental handoff records:** renter pickup photos and lender return photos are required before both sides can confirm each handoff.
- **Dispute reporting:** participants can flag an issue; the transfer is held for admin review.
- **Reviews:** renter and lender can review each other after a completed rental.
- **Price guidance:** listing forms suggest $20/day for fair-condition gear, $25/day for good-condition gear, and $30/day for like-new gear. These class-demo guide prices do not restrict the lender's final price.
- **Admin:** Django admin pages for listings, bookings, condition photos, alerts, reviews, and disputes.
- **Demo winter-sports risk acknowledgment:** booking requests record acceptance time and a terms version. The draft is for class demonstration only and has not been reviewed for real rentals.
- **Return deadline:** renters are asked to return gear by 8:00 p.m. local time on the final rental date. The demo displays this rule but does not automatically enforce the cutoff.
- **Equipment-specific details:** snowboard listings use board length, included US snowboard boot size, and the existing approximate board-length fit estimate. Ski listings use ski length, waist width, optional ski boot Mondo size and sole length, and the binding's marked DIN range. Lenders may add skier height and weight guidance; the app does not calculate ski fit or binding settings.

## Tech stack

| Area | Technology |
|---|---|
| Application | Python, Django |
| Local database | SQLite |
| Hosted database option | PostgreSQL through `DATABASE_URL` (for example, Neon) |
| Payments | Stripe Checkout and Connect |
| Images | Django file storage and Pillow |
| Configuration | Environment variables loaded from a local `.env` file |

## Get started

### Requirements

- Python compatible with the pinned dependencies in `requirements.txt`
- Git
- A Stripe account and Stripe CLI only if you want to try checkout

### Install and run

```bash
git clone https://github.com/toweryjg502/PeakShare.git
cd PeakShare

python3 -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
python -m pip install -r requirements.txt
```

Create a fresh Django secret key:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Create a `.env` file in the project root and add the generated value:

```dotenv
SECRET_KEY='paste-your-new-secret-key-here'
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost
```

Apply database migrations and start Django:

```bash
python manage.py migrate
python manage.py runserver
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/) to browse, or [http://127.0.0.1:8000/accounts/register/](http://127.0.0.1:8000/accounts/register/) to create an account. Registration activates accounts with an `@appstate.edu` address immediately for the class demo.

To create a Django admin account, run `python manage.py createsuperuser` and visit [http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/).

The app uses a local SQLite database unless `DATABASE_URL` is set. A new local database does not include accounts or records from another computer. Keep `.env` and any database credentials private; `.env` is excluded from Git.

## Production configuration (not yet deployed)

Production settings default to HTTPS redirects and secure session/CSRF cookies when `DEBUG=False`. Before deploying, configure the environment with a strong `SECRET_KEY`, `DEBUG=False`, the production `ALLOWED_HOSTS`, a persistent PostgreSQL `DATABASE_URL`, and the public site origin in `CSRF_TRUSTED_ORIGINS` (include the scheme, such as `https://peakshare.example`). Keep Stripe keys in test mode until payment handling and marketplace terms are approved.

The class demo uses an `@appstate.edu` address suffix check and does not send or verify email. This is a demo eligibility rule, not proof of inbox ownership. A public launch would need an email provider and an authenticated sender domain; Render Free blocks outbound SMTP ports. Configure persistent `MEDIA_ROOT` storage before launch; user-uploaded photos must survive application restarts and deployments. Set `STATIC_ROOT` and run `python manage.py collectstatic` as part of deployment.

`SECURE_HSTS_SECONDS` defaults to `0`. Enable HSTS only after HTTPS works reliably for the production domain; use `SECURE_HSTS_INCLUDE_SUBDOMAINS` or `SECURE_HSTS_PRELOAD` only after confirming every affected host is HTTPS-ready. Set `TRUST_PROXY_SSL_HEADER=True` only when the trusted reverse proxy overwrites `X-Forwarded-Proto`. Run `python manage.py check --deploy` against the actual production environment before launch.

## Deploy the class demo to Render

The repository includes a `render.yaml` Blueprint for a free Django web service. In Render, create a **Blueprint** from the GitHub repository containing this file and provide the Neon `DATABASE_URL` and Cloudinary `CLOUDINARY_URL` when prompted. After deployment, set `STRIPE_PUBLISHABLE_KEY` and `STRIPE_SECRET_KEY` to test-mode values in the service's Environment settings. Create a test-mode Stripe webhook for `https://<your-service>.onrender.com/bookings/stripe/webhook/` with the events listed in the Stripe testing instructions above, then add its `whsec_...` signing secret as `STRIPE_WEBHOOK_SECRET` in Render. Registration checks that the address ends in `@appstate.edu` for the class demo.

When `CLOUDINARY_URL` is set, listing and handoff photos use Cloudinary; local development without that variable continues to use local media storage. Render's free service uses an ephemeral filesystem, so do not use local media storage on Render. The first request after the service has been idle can also take about a minute because the free instance sleeps.

## Test Stripe checkout

Stripe checkout is optional for running the site. Use test-mode credentials only while developing.

1. Add your Stripe test keys to the project-root `.env`:

   ```dotenv
   STRIPE_SECRET_KEY=sk_test_...
   STRIPE_PUBLISHABLE_KEY=pk_test_...
   ```

2. Install the [Stripe CLI](https://docs.stripe.com/stripe-cli) and authenticate:

   ```bash
   stripe login
   ```

3. Start a local webhook listener in a second terminal:

   ```bash
   stripe listen --events checkout.session.completed,checkout.session.async_payment_succeeded,checkout.session.async_payment_failed,checkout.session.expired,charge.refunded --forward-to 127.0.0.1:8000/bookings/stripe/webhook/
   ```

4. Copy the `whsec_...` value printed by the CLI into `.env` as `STRIPE_WEBHOOK_SECRET`, then restart Django.
5. Use two accounts registered with `@appstate.edu` addresses. The lender must finish Stripe Connect payout setup. The lender approves a booking; the renter selects **Pay now**.
6. Use a Stripe test card such as `4242 4242 4242 4242`, with any future expiry and any three-digit CVC.

The current test flow charges the rental amount at checkout. A renter or lender can cancel before pickup; for paid bookings, PeakShare requests a full Stripe refund and updates the booking when Stripe confirms it. After pickup and return are confirmed by both participants, the app attempts to transfer 90% of the rental amount to the lender's Stripe balance; the platform retains 10% before Stripe processing fees. The transfer is held if a participant flags a dispute. Refunds after pickup or lender payout are exceptional admin matters, not part of the normal cancellation flow. Test payouts and checkout do not mean the flow is ready for live payments.

Security deposits are not part of the launch plan. The app does not yet provide complete refund, cancellation, or dispute-resolution workflows. Do not use live payment keys or accept real payments until payment handling and the applicable marketplace terms have been reviewed and completed.

## Roadmap

### Built

- Registration restricted to `@appstate.edu` address suffixes
- Listings, listing photos, and category browsing
- Booking requests, availability calendars, and blackout dates
- Search, filters, and sorting
- Stripe test checkout, Connect onboarding, webhook payment updates, and delayed lender transfer
- Pickup and return photo records with two-party confirmation
- Dispute flagging and admin review
- Dual-sided reviews and category-based price suggestions

### Demo readiness checklist

- [x] Deploy the demo to Render with Neon, HTTPS, and static files configured.
- [ ] Confirm `CLOUDINARY_URL` is set in Render and that a listing photo displays after upload.
- [x] Keep Stripe in test mode and configure the public test webhook endpoint.
- [x] Complete Stripe Connect test onboarding.
- [x] Allow demo accounts with an `@appstate.edu` address suffix; this does not verify inbox ownership.
- [ ] Test checkout and webhook delivery, cancellation/refund, pickup/return, dispute review, and test payout without moving real money.
- [ ] Create snowboard and ski listings plus renter/lender demo accounts, then rehearse the full journey before presenting. The migration seeds only the Snowboards and Skis categories for this demo.

### Deferred unless PeakShare becomes a real public marketplace

- Have the demo winter-sports waiver and complete marketplace terms reviewed by qualified counsel and the university before any real rental or payment. The demo text is not approved for real rentals or minors and does not guarantee legal protection.
- Finish policy and operational decisions for claims after pickup or lender payout, including how administrators communicate outcomes and handle any refund or transfer recovery. Current tooling records claims and admin review but does not automatically reverse a lender transfer.
- Configure live payment credentials and the full production operations plan, including paid hosting as needed, backups, monitoring, incident response, and deployment rollback. Do not accept real payments until these items and the applicable terms have been reviewed.

### Out of scope for the current MVP

Real-time chat, native push notifications, and machine-learning-based pricing.

## Team

| Name | Role |
|---|---|
| Jared Towery | Project Manager |
| Max Phillips | Developer |

Appalachian State University · Walker College of Business · Fall 2026

---

<sub>PeakShare is a student project and is not officially affiliated with or endorsed by Appalachian State University. Listing, rental, payment, and liability terms require review before public launch.</sub>
