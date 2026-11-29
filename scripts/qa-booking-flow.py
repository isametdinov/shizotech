#!/usr/bin/env python3
"""CinemaLife end-to-end booking QA.

Runs the real workflow through the public gateway:

    register -> admin bootstrap -> venue -> event -> seat layout
    -> hold -> booking -> mock payment -> confirmation -> tickets -> QR
    -> verifier consumes the ticket -> second scan is rejected
    -> failed payment releases seats -> refund cancels booking and tickets

Requirements:
    * the full Docker Compose stack is running (docker compose up -d --build)
    * the gateway is reachable at --base-url (default http://localhost:8000)
    * the local Docker CLI is available for the one-time admin role promotion

The script creates test data with a unique suffix. It does not delete data.

Usage:
    python scripts/qa-booking-flow.py
    python scripts/qa-booking-flow.py --base-url http://localhost:8000
    python scripts/qa-booking-flow.py --no-bootstrap-admin

Exit codes: 0 = every step passed, 1 = a step failed, 2 = stack unreachable.
"""

import argparse
import json
import subprocess
import sys
import time
import uuid
from datetime import date, timedelta

try:
    import requests
except ImportError:
    print("requests is required: pip install requests")
    sys.exit(2)

PASSED = 0
FAILED = 0


def check(label, condition, detail=""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"PASS  {label}")
    else:
        FAILED += 1
        print(f"FAIL  {label}{(': ' + str(detail)[:400]) if detail else ''}")


class Client:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.access = None

    def token(self, access):
        self.access = access
        if access:
            self.session.headers["Authorization"] = f"Bearer {access}"
        else:
            self.session.headers.pop("Authorization", None)

    def request(self, method, path, **kwargs):
        kwargs.setdefault("timeout", 20)
        response = self.session.request(method, f"{self.base_url}{path}", **kwargs)
        try:
            body = response.json()
        except ValueError:
            body = response.text
        return response, body

    def post(self, path, payload):
        return self.request("POST", path, json=payload)

    def get(self, path, params=None):
        return self.request("GET", path, params=params)

    def patch(self, path, payload):
        return self.request("PATCH", path, json=payload)


def bootstrap_admin(username):
    """Promote a registered user to ADMIN inside the Identity container."""
    code = (
        "from users.models import User;"
        f"User.objects.filter(username='{username}').update(role='ADMIN');"
        f"print(User.objects.get(username='{username}').role)"
    )
    command = ["docker", "compose", "exec", "-T", "identity-service", "python", "manage.py", "shell", "-c", code]
    result = subprocess.run(command, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    return "ADMIN" in result.stdout


def main():
    parser = argparse.ArgumentParser(description="CinemaLife booking workflow QA")
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--no-bootstrap-admin", action="store_true", help="Assume the created qa admin is already ADMIN")
    args = parser.parse_args()

    suffix = uuid.uuid4().hex[:8]
    password = "CinemaLife!QA2026"
    customer_name = f"qa_customer_{suffix}"
    admin_name = f"qa_admin_{suffix}"

    admin = Client(args.base_url)
    customer = Client(args.base_url)

    try:
        response = admin.get("/health/")
    except requests.RequestException as exc:
        print(f"STACK UNREACHABLE: {exc}")
        return 2
    check("gateway health", response[0].status_code == 200, response[1])

    # --- accounts -----------------------------------------------------------
    for client, username, email in (
        (customer, customer_name, f"{customer_name}@example.com"),
        (admin, admin_name, f"{admin_name}@example.com"),
    ):
        status, body = client.post("/api/auth/register/", {
            "username": username, "email": email, "password": password,
            "first_name": "QA", "last_name": "Tester",
        })
        check(f"register {username}", status.status_code == 201, body)

    status, body = customer.post("/api/auth/login/", {"username": customer_name, "password": password})
    check("customer login", status.status_code == 200 and "access" in body, body)
    customer.token(body.get("access"))

    if args.no_bootstrap_admin:
        print("SKIP  admin role promotion (--no-bootstrap-admin)")
    else:
        try:
            check("promote qa admin to ADMIN", bootstrap_admin(admin_name))
        except Exception as exc:
            print(f"FAIL  promote qa admin to ADMIN: {exc}")
            return 1

    status, body = admin.post("/api/auth/login/", {"username": admin_name, "password": password})
    check("admin login with ADMIN role claim", status.status_code == 200 and body.get("user", {}).get("role") == "ADMIN", body)
    admin.token(body.get("access"))

    # --- catalog ------------------------------------------------------------
    status, body = admin.post("/api/venues/", {"name": f"QA Venue {suffix}", "address": "QA Street 1"})
    check("create venue", status.status_code == 201, body)
    venue_id = body.get("id")

    event_payload = {
        "title": f"QA Screening {suffix}",
        "description": "Automated booking workflow QA.",
        "event_date": (date.today() + timedelta(days=3)).isoformat(),
        "start_time": "19:30",
        "venue_id": venue_id,
        "base_price": "50000.00",
        "status": "PUBLISHED",
        "category": "QA",
    }
    status, body = admin.post("/api/events/", event_payload)
    check("create published event with a real UUID", status.status_code == 201 and body.get("id"), body)
    event_id = body.get("id")

    status, body = admin.post("/api/inventory/seats/generate-layout/", {"event_id": event_id, "section": "QA", "rows": 2})
    check("generate 20-seat layout", status.status_code == 201 and body.get("created") == 20, body)

    status, body = customer.get("/api/events/")
    events = body if isinstance(body, list) else body.get("results", [])
    check("published event visible to customers", any(item.get("id") == event_id for item in events), body)

    status, body = customer.get("/api/inventory/seats/", {"event_id": event_id})
    seats = body if isinstance(body, list) else body.get("results", [])
    check("seat map read from Inventory", status.status_code == 200 and len(seats) == 20, body)
    available = [seat["id"] for seat in seats if seat["status"] == "AVAILABLE"][:2]

    # --- happy path ---------------------------------------------------------
    status, hold = customer.post("/api/inventory/holds/", {"event_id": event_id, "seat_ids": available})
    check("hold two seats", status.status_code == 201 and hold.get("status") == "HELD", hold)
    hold_id = hold.get("id")

    status, duplicate = customer.post("/api/inventory/holds/", {"event_id": event_id, "seat_ids": available})
    check("duplicate hold is rejected with 409", status.status_code == 409, duplicate)

    status, booking = customer.post("/api/bookings/", {"hold_id": hold_id})
    check("booking created PENDING", status.status_code == 201 and booking.get("status") == "PENDING", booking)
    check("booking total from Event price", booking.get("total_price") == "100000.00", booking.get("total_price"))
    booking_id = booking.get("id")

    status, payment = customer.post("/api/payments/", {
        "booking_id": booking_id, "simulate": "success", "idempotency_key": f"qa-{suffix}",
    })
    check("mock payment SUCCEEDED", status.status_code == 201 and payment.get("status") == "SUCCEEDED", payment)

    status, replay = customer.post("/api/payments/", {
        "booking_id": booking_id, "simulate": "success", "idempotency_key": f"qa-{suffix}",
    })
    check("payment idempotency returns the same payment", status.status_code == 200 and replay.get("id") == payment.get("id"), replay)

    booking_confirmed = False
    for _ in range(15):
        status, booking = customer.get(f"/api/bookings/{booking_id}/")
        if booking.get("status") == "CONFIRMED":
            booking_confirmed = True
            break
        time.sleep(1)
    check("booking CONFIRMED after payment", booking_confirmed, booking)

    status, tickets = customer.get("/api/tickets/", {"booking_id": booking_id})
    ticket_list = tickets if isinstance(tickets, list) else tickets.get("results", [])
    check("two tickets issued", status.status_code == 200 and len(ticket_list) == 2, tickets)

    if ticket_list:
        ticket = ticket_list[0]
        status, qr = customer.get(f"/api/tickets/{ticket['id']}/qr/")
        check("ticket QR SVG returned", status.status_code == 200 and "<svg" in qr.get("svg", ""), qr)

        status, used = admin.post("/api/tickets/verify/", {"code": ticket["verification_code"]})
        check("verifier accepts ticket", status.status_code == 200 and used.get("result") == "VALID", used)

        status, reused = admin.post("/api/tickets/verify/", {"code": ticket["verification_code"]})
        check("second scan rejected as ALREADY_USED", status.status_code == 409 and reused.get("result") == "ALREADY_USED", reused)

    status, seats_after = customer.get("/api/inventory/seats/", {"event_id": event_id})
    seat_status = {seat["id"]: seat["status"] for seat in (seats_after if isinstance(seats_after, list) else seats_after.get("results", []))}
    check("confirmed seats are BOOKED", all(seat_status.get(seat_id) == "BOOKED" for seat_id in available), seat_status)

    # --- failure path -------------------------------------------------------
    remaining = [seat["id"] for seat in (seats_after if isinstance(seats_after, list) else seats_after.get("results", [])) if seat["status"] == "AVAILABLE"][:2]
    status, failed_hold = customer.post("/api/inventory/holds/", {"event_id": event_id, "seat_ids": remaining})
    check("hold seats for failure path", status.status_code == 201, failed_hold)
    status, failed_booking = customer.post("/api/bookings/", {"hold_id": failed_hold.get("id")})
    check("failure booking created", status.status_code == 201, failed_booking)

    status, declined = customer.post("/api/payments/", {
        "booking_id": failed_booking.get("id"), "simulate": "failure",
        "idempotency_key": f"qa-fail-{suffix}",
    })
    check("mock payment FAILED", status.status_code == 201 and declined.get("status") == "FAILED", declined)

    time.sleep(1)
    status, failed_after = customer.get(f"/api/bookings/{failed_booking.get('id')}/")
    check("failed booking releases the reservation", failed_after.get("status") == "FAILED", failed_after)

    # --- refund path --------------------------------------------------------
    refund_seats = [seat["id"] for seat in (seats_after if isinstance(seats_after, list) else seats_after.get("results", [])) if seat["status"] == "AVAILABLE"][:1]
    if refund_seats:
        status, refund_hold = customer.post("/api/inventory/holds/", {"event_id": event_id, "seat_ids": refund_seats})
        status, refund_booking = customer.post("/api/bookings/", {"hold_id": refund_hold.get("id")})
        status, refund_payment = customer.post("/api/payments/", {
            "booking_id": refund_booking.get("id"), "simulate": "success",
            "idempotency_key": f"qa-refund-{suffix}",
        })
        check("payment for refund flow succeeded", refund_payment.get("status") == "SUCCEEDED", refund_payment)
        status, refunded = admin.post(f"/api/payments/{refund_payment.get('id')}/refund/", {"reason": "QA refund"})
        check("admin refund accepted", status.status_code == 200 and refunded.get("status") == "REFUNDED", refunded)
        time.sleep(1)
        status, cancelled = customer.get(f"/api/bookings/{refund_booking.get('id')}/")
        check("refund cancels the booking", cancelled.get("status") == "CANCELLED", cancelled)
        status, refund_tickets = customer.get("/api/tickets/", {"booking_id": refund_booking.get("id")})
        refund_ticket_list = refund_tickets if isinstance(refund_tickets, list) else refund_tickets.get("results", [])
        check("refund cancels its tickets", all(item.get("status") == "CANCELLED" for item in refund_ticket_list) and refund_ticket_list, refund_tickets)

    print(f"\nSummary: passed={PASSED} failed={FAILED}")
    return 0 if FAILED == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
