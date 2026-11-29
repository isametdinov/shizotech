import pathlib
import re

path = pathlib.Path('frontend/src/App.jsx')
text = path.read_text(encoding='utf-8')

text = text.replace('Verify</Link>}}<Link className="nav-account', 'Verify</Link>}<Link className="nav-account')

# About page no longer links to demo screenings.
text = text.replace(
    'Discover real films, explore a cinema-style seat map, and try a complete demo checkout without a charge.',
    'Discover real films, explore a live cinema seat map, and complete a real booking with the local mock payment provider.')
text = text.replace('OMDb films<br />Â· Demo seats Â·<br />No real payments', 'OMDb films<br />Â· Live seats Â·<br />Mock payments')
text = text.replace('<Link to={`/events/demo-${trailer.imdbId}`}>Book demo seats <span>&#8599;</span></Link>',
                    '<Link to={`/movies/${trailer.imdbId}`}>View screenings <span>&#8599;</span></Link>')
text = text.replace('Trailers are embedded from YouTube. Film details and posters come from OMDb. Demo showtimes and seat availability are illustrative only.',
                    'Trailers are embedded from YouTube. Film details and posters come from OMDb. Only real published events can be booked.')

text = text.replace("phase: 'SCAFFOLD', note: 'Reserved for the booking lifecycle and Saga. Endpoints return a Phase 0 scaffold.'",
                    "phase: 'LIVE', note: 'Booking lifecycle, price snapshots, ownership, expiry and the confirmation saga.'")
text = text.replace("phase: 'SCAFFOLD', note: 'Reserved for payments and refunds. Nothing is charged; checkout is a browser demo.'",
                    "phase: 'LIVE', note: 'Mock provider, idempotency, refunds and payment status history.'")
text = text.replace("phase: 'SCAFFOLD', note: 'Reserved for ticket issue and validation. Demo tickets live in localStorage.'",
                    "phase: 'LIVE', note: 'Ticket issuance, SVG QR codes, one-time verification and cancellation.'")

text = text.replace("detail: 'results drives the poster carousel and demo screenings. The response request id can be matched with gateway and service logs if something looks wrong.'",
                    "detail: 'results drives the poster carousel. The /events grid reads published events from a separate, cached endpoint.'")

text = text.replace("summary: 'The seat map is a read from the Inventory database. Demo screenings add a browser-only overlay on top of it.'",
                    "summary: 'The seat map is a read from Inventory. Holding selected seats is a write that locks rows, writes a SeatHold and starts a ten-minute TTL.'")
text = text.replace("detail: 'A demo screening carries OMDb metadata and an id beginning with demo-. A real screening uses the event UUID returned by /api/events/.'",
                    "detail: 'The route carries a real event UUID returned by /api/events/. OMDb metadata alone is never a bookable screening.'")
text = text.replace("{ layer: 'client', actor: 'Demo overlay', title: 'Local reservations stay local', code: 'demo_reserved_seats', detail: 'For demo screenings the browser marks locally reserved seats as taken. No hold and no reservation is posted anywhere.' }",
                    "{ layer: 'service', actor: 'Inventory service', title: 'Holds are database-backed', code: 'SeatHold · expires_at', detail: 'A hold marks its seats HELD for ten minutes. The expiry worker returns abandoned seats to AVAILABLE; confirmed holds become BOOKED.' }")

checkout_start = text.index("  {\n    id: 'checkout',")
checkout_end = text.index("  {\n    id: 'publish',", checkout_start)
new_checkout = """  {
    id: 'checkout',
    label: 'Hold, pay & ticket',
    summary: 'Seats are held in Inventory, a pending booking is created, the mock Payment provider settles it, Booking confirms the seats, and Ticket issues one QR per seat.',
    failure: 'Seats taken by someone else return 409 before a booking exists. An expired hold fails booking creation. A declined mock payment marks the booking failed and releases seats. Ticket issue failures are retried from booking.confirmed.',
    steps: [
      { layer: 'client', actor: 'Seat picker', title: 'Pick up to eight seats', detail: 'Continue stays disabled unless every chosen seat reads AVAILABLE and the customer is signed in.' },
      { layer: 'service', actor: 'Inventory', title: 'Hold seats with row locks', code: 'POST /api/inventory/holds/', detail: 'PostgreSQL SELECT … FOR UPDATE checks every seat, a Redis hint lock rejects obvious contention, and a SeatHold with a TTL marks the seats HELD. A second request gets 409.' },
      { layer: 'service', actor: 'Booking', title: 'Snapshot the order', code: 'POST /api/bookings/', detail: 'Booking verifies the hold through the internal Inventory API, reads the authoritative price from Event, stores a PENDING booking with its expiry, and emits booking.created from the outbox.' },
      { layer: 'service', actor: 'Payment', title: 'Deterministic mock charge', code: 'POST /api/payments/', detail: 'Payment reads the amount from Booking, enforces an idempotency key, charges the mock provider and records SUCCEEDED or FAILED. A new key cannot charge an already-paid booking.' },
      { layer: 'service', actor: 'Booking saga', title: 'Confirm seats and publish', code: 'payment.succeeded → booking.confirmed', detail: 'Booking confirms the hold in Inventory, marks CONFIRMED, writes booking.confirmed to its outbox and calls Ticket as a synchronous fallback.' },
      { layer: 'service', actor: 'Ticket', title: 'One QR per seat', code: 'POST /internal/tickets/issue/', detail: 'Ticket creates one row per seat with a random verification code, idempotent on booking + seat, and renders an SVG QR that contains only that code.' },
      { layer: 'client', actor: 'Account', title: 'Tickets come from the backend', code: 'GET /api/bookings/ · GET /api/tickets/', detail: 'History is read from Booking and Ticket. Clearing browser storage no longer loses a ticket; PostgreSQL is authoritative.' },
    ],
  },
"""
text = text[:checkout_start] + new_checkout + text[checkout_end:]

text = replace_phases = re.sub(
    r"const SYSTEM_PHASES = \[.*?\n\];",
    """const SYSTEM_PHASES = [
  { tag: 'LIVE', title: 'Implemented end to end', items: ['Identity auth, profiles, roles and admin user management', 'Event and venue catalog with real OMDb-derived screenings', 'Seat layout, row-locked holds, expiry and confirmation', 'Booking lifecycle, mock payments and refunds', 'Ticket QR issue, one-time verification and usage'] },
  { tag: 'LIVE', title: 'Reliable messaging', items: ['Transactional outbox in every service database', 'RabbitMQ topic exchange with an inbox dedupe table and dead-letter queue', 'booking.confirmed → tickets; booking.cancelled → seat release'] },
  { tag: 'DATA', title: 'Redis where it earns its place', items: ['Versioned public event catalog cache with invalidation', 'Seat-contention hint locks; PostgreSQL remains authoritative', 'Graceful fallback when Redis is unavailable'] },
  { tag: 'RESERVED', title: 'Intentionally local', items: ['Mock payment provider, never a real financial charge', 'One PostgreSQL server with six isolated databases', 'Nginx gateway with per-IP rate limits and JSON errors'] },
];""",
    text, flags=re.S)

text = text.replace('LIVE = implemented · DEMO = browser-only · SCAFFOLD = placeholder endpoint · RESERVED = provisioned but not wired',
                    'LIVE = implemented · DATA = cache and persistence · RESERVED = local-only infrastructure')
text = text.replace('<span className="arch-chip">localStorage demo tickets</span>', '<span className="arch-chip">real bookings + QR tickets</span>')
text = text.replace('<span>7 route prefixes · authorization happens inside each service</span>', '<span>8 public prefixes · authorization happens inside each service</span>')
text = text.replace('Planned event bus with a versioned, at-least-once envelope. No producer or consumer is wired yet, so nothing is published today.',
                    'Business event bus: a transactional outbox publishes a versioned envelope, consumers deduplicate by event id, and failed handlers reach a dead-letter queue.')
text = text.replace('<span className="arch-phase phase-reserved">RESERVED</span></article>\n        <article className="arch-fact"><b>Redis</b>',
                    '<span className="arch-phase phase-live">LIVE</span></article>\n        <article className="arch-fact"><b>Redis</b>')
text = text.replace('Provisioned for cache and temporary coordination. Service code does not connect to it yet; OMDb caching uses Django\'s per-process cache.',
                    'Django cache backend for OMDb and public event lists, plus best-effort seat-contention locks. An outage only costs a cache miss.')
text = text.replace('<span className="arch-phase phase-reserved">RESERVED</span></article>\n        <article className="arch-fact"><b>OMDb</b>',
                    '<span className="arch-phase phase-live">LIVE</span></article>\n        <article className="arch-fact"><b>OMDb</b>')
text = text.replace("SimpleJWT signs both tokens with the shared JWT_SIGNING_KEY. The access token carries the user role as a claim so other services can validate it without calling Identity.",
                    "Identity signs RS256 tokens when the keypair is provisioned; every other service only holds the public key. The access token carries the user role so services validate it without calling Identity.")
text = text.replace("{ status: '409', source: 'Deleting an event whose status is not DRAFT', ui: 'The dashboard shows the API detail message.', recovery: 'Move it to draft first.' }",
                    "{ status: '409', source: 'Seat already held, booking state conflict, or deleting a non-draft event', ui: 'The seat map refreshes and shows the conflict; the dashboard shows the API detail.', recovery: 'Choose another seat, refresh the booking, or move the event to draft.' }")
text = text.replace('The map above is the design. This is the implemented truth behind it, so nobody mistakes a demo ticket for a reservation.',
                    'The map above is the design. This is the implemented truth behind it, including the async and cache layers.')

path.write_text(text, encoding='utf-8')
print('copy updated')
