<div align="center">

# 🏔️ PeakShare

### Peer-to-peer ski and snowboard rentals for the App State community

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-092E20?style=for-the-badge&logo=django&logoColor=white)
![Status](https://img.shields.io/badge/status-class%20demo-green?style=for-the-badge)

[About](#about) · [Features](#features) · [Tech stack](#tech-stack) · [Get started](#get-started) · [Stripe testing](#test-stripe-checkout) · [Roadmap](#roadmap) · [Team](#team)

</div>

---

> PeakShare is a semester-long Information Systems project for the Appalachian State University community. This repository supports a deployed class demonstration. PeakShare is a student project and is not affiliated with or endorsed by Appalachian State University.

## About

PeakShare is a campus-focused peer-to-peer rental web app for skis and snowboards. Lenders can list equipment and its availability; renters can request dates and coordinate with lenders through booking messages.

The app is deployed for a class demonstration. Checkout and transfers use Stripe test mode. The site does not take real payments or security deposits and is not ready to operate as a public marketplace.

## Features

- **Demo accounts:** registration accepts an address ending in `@appstate.edu`. This suffix check does not verify inbox ownership.
- **Two gear categories:** the demo is limited to skis and snowboards. Lenders can add descriptions, prices, condition, pickup instructions, photos, and equipment-specific details.
- **Category-specific measurements:** snowboard listings ask for board length and included snowboard boot size in US sizing. Ski listings ask for ski length and included ski boot size in Mondo Point sizing. Snowboard listings may show an approximate rider height and weight range; the app does not calculate ski fit or binding settings.
- **Browse and availability:** search by keyword and filter by category, condition, price, and dates. Lenders can set blackout dates; the app checks booking date conflicts.
- **Requests and booking messages:** renters request inclusive dates. Lenders approve or decline requests. Renter and lender can message while the booking is active.
- **Booking alerts:** participants receive alerts for gear requests, approvals, declined requests, messages, photos, and pickup or drop-off confirmations. Viewed alerts leave the unread list and remain in alert history.
- **Stripe Connect test flow:** lender onboarding, test checkout, webhook payment updates, and a 90% test transfer to the lender's Stripe balance after return confirmation. The platform share is 10% before Stripe fees.
- **Pickup and return records:** the renter adds the pickup photo and both participants confirm pickup. The lender adds the return photo and confirms receipt.
- **Issues and administration:** participants can flag an issue. Django admin provides booking and payment status, condition photos, dispute review fields, and full-refund retry or reconciliation.
- **Role-specific reviews and community profiles:** renters and lenders can review each other after a completed rental. Signed-in users can open a member profile from a listing or rental request and see separate renter and lender feedback without seeing private account details.
- **Suggested starting prices:** $20/day for fair condition, $25/day for good condition, and $30/day for like-new gear. Lenders choose the final price.
- **Class-demo risk acknowledgment:** the app records the accepted terms version and time. The acknowledgment is an unreviewed draft and does not guarantee legal protection.
- **Return time:** the site displays an 8:00 p.m. local return time on the final rental date. The demo does not automatically enforce the cutoff.

## Tech stack

| Area | Technology |
|---|---|
| Web application | Python, Django templates, HTML, CSS, and JavaScript |
| Local development database | SQLite |
| Deployed database | Neon PostgreSQL |
| Hosting | Render |
| Listing and handoff photos | Cloudinary on the deployed demo; local Django storage in development |
| Test payments and transfers | Stripe Checkout and Connect |
| Configuration | Environment variables; local development values may be stored in `.env` |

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

## Current demo deployment

The class demo is hosted at [peakshare-demo.onrender.com](https://peakshare-demo.onrender.com/). Render serves the Django app, Neon stores database records, Cloudinary stores uploaded photos, and Stripe remains in test mode. The deployed site does not send email or verify inbox ownership. Registration only checks that the address ends in `@appstate.edu`.

The repository includes a `render.yaml` Blueprint for the class-demo service. The deployed environment uses a PostgreSQL `DATABASE_URL`, a `CLOUDINARY_URL`, Django settings such as `SECRET_KEY` and `ALLOWED_HOSTS`, and Stripe test keys plus a webhook signing secret. Keep all credentials in the hosting provider's environment settings. Never commit them to GitHub.

The demo uses Cloudinary for uploaded media so listing and handoff photos are stored outside Render's application filesystem. The first request after an idle period may take longer while the hosted service wakes.

## Public-launch work (deferred)

The deployed app is a class demonstration, not a production-ready rental marketplace. Before any public launch or real payment, the team would need to:

- Configure a real email provider and authenticate a sender domain before claiming to verify inbox ownership.
- Have complete marketplace terms and the winter-sports risk acknowledgment reviewed by qualified counsel and the university.
- Define and operate procedures for disputes, refunds, and claims after pickup or lender payout. The app can hold a transfer before it is sent and supports refund retry or reconciliation, but it does not automatically reverse a lender transfer already sent.
- Prepare production operations, including database backups, monitoring, incident response, secure configuration, and deployment rollback.
- Complete a production readiness review before changing Stripe from test mode. Security deposits are not part of the class-demo scope.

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

The test flow charges the rental amount after lender approval. Before pickup, either participant can cancel; the app requests a full Stripe refund and updates the booking when Stripe confirms it. An administrator can retry or reconcile a full refund from Django admin. After both participants confirm pickup and the lender confirms return, the app attempts to transfer 90% of the rental amount to the lender's Stripe balance. The platform share is 10% before Stripe fees; Stripe handles any later bank payout on the lender's account schedule.

An issue can hold a transfer before it is sent, and administrators can record a dispute review and resolution. If the transfer has already been sent, PeakShare does not automatically reverse it. The lender can retry a failed transfer after return. All of these payment flows use Stripe test mode for the class demo. No real charges or security deposits are used.

## Roadmap

### Built

- Registration restricted to `@appstate.edu` address suffixes
- Ski and snowboard listings, listing photos, and category browsing
- Booking requests, availability calendars, and blackout dates
- Search, filters, and sorting
- Active-booking messages and booking alerts with unread state and history
- Stripe test checkout, Connect onboarding, webhook payment updates, and delayed lender transfer
- Pickup photo and two-party pickup confirmation; lender return photo and receipt confirmation
- Dispute flagging, admin review, and role-specific renter and lender reviews
- Condition-based suggested starting prices

### Demo readiness checklist

- [x] Deploy the demo to Render with Neon, HTTPS, and static files configured.
- [x] Store listing and handoff photos with Cloudinary on the deployed demo.
- [x] Keep Stripe in test mode and configure the public test webhook endpoint.
- [x] Complete Stripe Connect test onboarding.
- [x] Allow demo accounts with an `@appstate.edu` address suffix; this does not verify inbox ownership.
- [x] Complete an end-to-end test rental transaction without moving real money.
- [x] Check the site layout on a phone.
- [ ] Before presenting, confirm that demo accounts and sample ski and snowboard listings are ready, then rehearse the renter and lender roles.

### Deferred unless PeakShare becomes a real public marketplace

- Add real email delivery and inbox verification using an authenticated sender domain.
- Obtain qualified review of complete marketplace terms and the winter-sports risk acknowledgment.
- Complete the operational policy for claims and payment recovery after pickup or lender payout.
- Prepare production hosting, backups, monitoring, incident response, and deployment rollback before using live payment credentials.

### Out of scope for the current MVP

WebSocket-based live chat, native push notifications, machine-learning-based pricing, and a native mobile app. Booking messages are available for active rentals.

## Team

| Name | Role |
|---|---|
| Jared Towery | Project Manager |
| Max Phillips | Developer |

Appalachian State University · Walker College of Business · Fall 2026

---

<sub>PeakShare is a student project and is not officially affiliated with or endorsed by Appalachian State University. The class demo uses Stripe test mode, does not verify email inbox ownership, and is not approved for real rentals or payments.</sub>
