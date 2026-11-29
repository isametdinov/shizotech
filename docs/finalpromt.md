# FULL PROJECT IMPLEMENTATION — TRANSFORM THE EXISTING CINEMA/EVENT PLATFORM INTO A FULLY FUNCTIONAL MICROSERVICE SYSTEM

You are acting as a Senior Backend Engineer, Senior Full-Stack Developer, Microservices Architect, DevOps Engineer, QA Engineer, and Security Engineer.

Your task is to take my EXISTING project and transform it into a fully working, properly integrated, production-oriented multiservice application.

**DO NOT create a new project. DO NOT just give me recommendations, a plan, example code, or partially implemented APIs. ACTUALLY IMPLEMENT the required changes in the existing repository.**

---

## 1. PROJECT CONTEXT

My project already has the following architecture:

- React frontend.
- Django REST Framework backend.
- PostgreSQL.
- Docker Compose.
- Nginx API Gateway.
- RabbitMQ.
- Redis infrastructure declared in the project.
- Six independent Django microservices.

Existing services:

1. Identity Service
2. Event Service
3. Inventory Service
4. Booking Service
5. Payment Service
6. Ticket Service

Each service has its own PostgreSQL database and credentials.

The project uses UUIDs for identifiers, JWT authentication, and an Nginx gateway as the public entry point.

The current project is structurally a microservice architecture but functionally incomplete.

---

## 2. CURRENT PROJECT PROBLEMS THAT MUST BE FIXED

Based on the existing codebase audit:

- Identity Service works but requires proper integration with the rest of the system.
- Event Service works and contains events, venues, and external movie API integration.
- Inventory Service works but only manages seat information.
- Booking Service is currently a scaffold with no actual booking functionality.
- Payment Service is currently a scaffold with no actual payment functionality.
- Ticket Service is currently a scaffold with no actual ticket functionality.
- RabbitMQ is declared but no real message publishing or consuming exists.
- Redis is declared but not properly integrated.
- The frontend uses localStorage for simulated bookings, seats, checkout and tickets.
- The frontend does not use the actual Booking, Payment and Ticket services.
- The current demo cinema catalog and database-based event catalog are disconnected.
- There is no complete booking → seat reservation → payment → ticket workflow.
- Cross-service communication is not implemented.
- There is no distributed workflow handling, reliable event processing or proper retry handling.
- There is no comprehensive automated integration test suite.

Fix these problems in the actual project.

---

## 3. FIRST STEP — UNDERSTAND THE EXISTING REPOSITORY

Before modifying files:

1. Inspect the complete repository structure.
2. Read docker-compose.yml.
3. Read all six services.
4. Read their models, serializers, views, URL configurations, settings, migrations and Dockerfiles.
5. Inspect the Nginx gateway.
6. Inspect the React frontend and its routing.
7. Inspect all API clients, authentication handling, localStorage usage and checkout components.
8. Inspect the PostgreSQL initialization scripts.
9. Inspect existing documentation and QA scripts.
10. Inspect the existing environment variables.
11. Identify existing functionality that must be preserved.
12. Identify the actual current state of every service.

Create an internal implementation roadmap based on the actual repository.

Do not overwrite existing functional implementations unnecessarily.

Do not delete working functionality merely to replace it with a new architecture.

Do not assume files, APIs or features exist without inspecting them.

---

## 4. MICROSERVICE ARCHITECTURE REQUIREMENTS

Implement genuine service independence and communication.

Each service must:

- Own its own database.
- Own its own models and business logic.
- Have its own API.
- Have its own authentication and authorization rules.
- Have its own health and readiness endpoints.
- Avoid direct access to another service's database.
- Avoid cross-service database foreign keys.
- Communicate through defined HTTP APIs and/or asynchronous messages.
- Be independently testable.
- Be able to restart independently.
- Have clear API contracts.

Use:

- REST APIs for appropriate synchronous operations.
- RabbitMQ for asynchronous business events.
- Redis for appropriate caching, temporary reservation state or other justified use cases.
- UUIDs for cross-service references.
- Docker Compose for local development.

Do not use RabbitMQ or Redis just to make the architecture look complicated. Implement them where they actually provide functionality.

Do not turn the architecture into a monolith.

---

## 5. IDENTITY SERVICE

Complete and integrate the Identity Service.

Required functionality:

- User registration.
- User login.
- JWT access and refresh tokens.
- Token refresh.
- Token rotation and refresh token invalidation.
- Logout.
- User profile retrieval.
- User profile updates.
- User account management.
- Role-based authorization.
- Admin user management.
- Appropriate validation.
- Password security.
- Proper error handling.

Support the existing roles where applicable and extend them only when required:

- CUSTOMER
- ADMIN
- TICKET_VERIFIER

Requirements:

- Never allow a normal user to change their own role.
- Admin functionality must be protected.
- Validate JWTs consistently across services.
- Avoid giving all services unrestricted access to the shared JWT signing secret if a safer verification architecture can be implemented.
- Prefer asymmetric signing and verification when feasible without unnecessarily breaking the existing system.
- Implement authentication consistently across all protected services.

Do not break the existing login and registration flow.

---

## 6. EVENT SERVICE

Fully implement and preserve the existing Event Service.

It must support:

### Events

- Create events.
- Retrieve all published events.
- Retrieve a single event.
- Search events.
- Filter events by category.
- Filter by venue.
- Filter by date.
- Filter by price where appropriate.
- Update events.
- Delete events.
- Cancel events.
- Publish and unpublish events.
- Event image/poster uploads.
- Event validation.
- Admin-only event management.

### Venues

- Create venues.
- List venues.
- Retrieve venue details.
- Update venues.
- Delete venues.
- Manage venue information.

### Movie API

Preserve existing OMDb functionality:

- Featured movies.
- Movie search.
- Movie details.
- Poster information.

However, eliminate the disconnected frontend demo catalog.

The frontend must use a consistent event and screening data model.

If OMDb movies are used to create bookable cinema events, the backend must create and manage actual event/screening records that the rest of the system can reference.

Do not create fake event IDs in the browser.

Do not treat external movie information alone as a bookable event.

A movie must have a real bookable event or screening record with a UUID, date, time, venue and price.

---

## 7. INVENTORY SERVICE

Transform the Inventory Service from a basic seat-management API into a real seat reservation system.

It must support:

- Seat creation.
- Seat layout generation.
- Seat retrieval.
- Seat status management.
- Seat availability.
- Seat reservation/hold.
- Seat release.
- Seat confirmation.
- Reservation expiration.
- Event-specific seat layouts.
- Seat validation.
- Admin seat management.

Seat states should support a clear lifecycle, for example:

- AVAILABLE
- HELD
- BOOKED
- UNAVAILABLE

Implement safe seat reservation logic.

Prevent two customers from successfully booking the same seat simultaneously.

Use database transactions, appropriate locking or other concurrency-safe mechanisms.

A seat hold must have an expiration time.

An expired hold must not block seats permanently.

The inventory service must not directly access the Event Service database.

Use a defined service API or integration event to validate relevant event information.

Implement idempotent reservation and release operations where appropriate.

---

## 8. BOOKING SERVICE — IMPLEMENT COMPLETELY

Booking Service must no longer be a scaffold.

Create actual models, migrations, serializers, API endpoints, validation, authentication, business logic and tests.

The booking service must support:

- Creating a booking.
- Retrieving a booking.
- Retrieving the user's bookings.
- Retrieving booking details.
- Listing bookings with appropriate pagination.
- Cancelling bookings where permitted.
- Booking status management.
- Booking expiration.
- Booking history.
- Seat associations.
- Event associations.
- Pricing snapshots.
- Booking confirmation.
- Booking failure handling.
- Admin management.

Use a meaningful booking lifecycle, such as:

- PENDING
- CONFIRMED
- CANCELLED
- EXPIRED
- FAILED

Each booking should include appropriate fields such as:

- UUID.
- Customer ID.
- Event ID.
- Selected seat IDs.
- Total price.
- Currency.
- Booking status.
- Creation timestamp.
- Expiration timestamp.
- Confirmation timestamp.
- Cancellation timestamp when appropriate.

Do not use cross-service foreign keys.

Store external service identifiers as UUID references.

The booking service must validate customer ownership.

Customers must not be able to retrieve or modify another customer's booking without appropriate authorization.

---

## 9. PAYMENT SERVICE — IMPLEMENT COMPLETELY

Payment Service must no longer be a scaffold.

Implement a functional payment system suitable for local development and testing.

Create:

- Payment models.
- Payment API.
- Payment validation.
- Payment status management.
- Payment history.
- Payment details.
- Payment failure handling.
- Payment confirmation.
- Refund workflow where appropriate.
- Admin payment management.
- Idempotency protection.
- Payment transaction references.
- Payment provider abstraction.

Payment statuses should include appropriate states such as:

- PENDING
- PROCESSING
- SUCCEEDED
- FAILED
- REFUNDED
- CANCELLED

For local development, implement a deterministic mock payment provider.

The mock provider must support:

- Successful payments.
- Failed payments.
- Simulated processing.
- Idempotent requests.
- Testing without real financial transactions.

Keep the payment provider interface extensible so real payment integrations can be introduced later.

Do not store actual card numbers, CVV codes or sensitive payment credentials.

Do not claim that a mock payment represents a real financial transaction.

---

## 10. TICKET SERVICE — IMPLEMENT COMPLETELY

Ticket Service must no longer be a scaffold.

Implement a real ticket generation and verification system.

Required functionality:

- Ticket generation after successful booking/payment confirmation.
- Ticket retrieval.
- Ticket listing for the authenticated customer.
- Ticket details.
- QR code generation.
- Ticket verification.
- Ticket validation.
- Ticket cancellation or invalidation.
- Ticket status management.
- Admin ticket management.
- Ticket verifier authorization.

Ticket statuses should support a lifecycle such as:

- ACTIVE
- USED
- CANCELLED
- EXPIRED

Each ticket should include:

- Unique UUID.
- Booking ID.
- Customer ID.
- Event ID.
- Seat ID.
- Unique secure verification code.
- Ticket status.
- Issue date.
- Validity information where applicable.

Implement QR codes that contain a secure, verifiable ticket identifier or verification token.

Do not expose unnecessary personal information in QR codes.

Ticket verification must be accessible only to authorized verifiers and administrators where appropriate.

A ticket must not be accepted twice.

If a ticket is successfully used, subsequent verification must return a clear result indicating that it has already been used.

---

## 11. IMPLEMENT A REAL BOOKING → PAYMENT → TICKET WORKFLOW

This is the most important requirement.

The entire business flow must work.

The intended workflow:

1. Customer logs in.
2. Customer browses actual events.
3. Customer opens an event.
4. Customer views the real seat layout.
5. Customer selects available seats.
6. Frontend sends a request to the backend.
7. Inventory Service temporarily holds the selected seats.
8. Booking Service creates a pending booking.
9. Customer proceeds to payment.
10. Payment Service processes the mock payment.
11. Successful payment triggers booking confirmation.
12. Inventory confirms the reserved seats.
13. Ticket Service generates tickets.
14. Tickets are associated with the booking.
15. Customer sees confirmed booking details.
16. Customer can retrieve their tickets.
17. Customer can view or download the QR tickets.
18. Authorized verifier can scan and verify the ticket.
19. Ticket usage is recorded.
20. Cancellation and failure scenarios are handled correctly.

Implement a proper distributed workflow.

Use an appropriate Saga orchestration or choreography architecture.

Clearly define which service owns each state.

Do not rely on a single frontend request pretending to execute every service operation.

Do not allow the frontend to independently mark bookings, seats, payments or tickets as successful.

Implement the actual backend business flow.

---

## 12. DISTRIBUTED FAILURE HANDLING

The distributed workflow must handle failure.

Examples:

- Seat reservation fails.
- Booking creation fails.
- Payment fails.
- Payment processing times out.
- Ticket generation fails.
- Inventory confirmation fails.
- A service becomes temporarily unavailable.
- A message is delivered more than once.
- A consumer crashes.
- A request is retried.
- The frontend refreshes during checkout.
- The customer submits payment multiple times.

Implement appropriate mechanisms:

- Idempotency.
- Retry policies.
- Event deduplication.
- Transaction boundaries.
- Compensation operations.
- Reservation expiration.
- Error handling.
- Dead-letter handling where appropriate.
- Logging.
- Correlation IDs.
- Reliable message publishing.

Consider implementing the transactional outbox pattern for critical business events.

Use RabbitMQ with meaningful events, for example:

- booking.created
- booking.confirmed
- booking.cancelled
- booking.expired
- payment.initiated
- payment.succeeded
- payment.failed
- payment.refunded
- inventory.seats_held
- inventory.seats_released
- inventory.seats_confirmed
- ticket.issued
- ticket.cancelled
- ticket.used

Define event schemas and versioning conventions.

Implement actual publishers and consumers.

Do not just create event-name constants without functional messaging.

---

## 13. REDIS

Integrate Redis where it provides real value.

Possible uses:

- Temporary seat hold coordination where appropriate.
- Caching frequently accessed public event data.
- Rate limiting where suitable.
- Distributed coordination where justified.

However:

- PostgreSQL must remain the durable source of truth for business-critical state.
- Redis must not be the only place where a booking, payment or ticket exists.
- Seat reservation safety must not depend solely on Redis.
- Redis failures must be handled properly.
- Cache invalidation must be implemented.
- Do not add unnecessary Redis dependencies to services that do not need it.

---

## 14. FRONTEND — FULL INTEGRATION

Inspect and modify the existing React frontend.

Preserve the existing design and visual identity unless a change is necessary.

The frontend must become a real application, not a demonstration with browser-local fake data.

Implement and connect:

### Authentication

- Registration.
- Login.
- Logout.
- Refresh tokens.
- Authenticated user state.
- Protected routes.
- Role-based frontend navigation.
- Error handling.

### Event catalog

- Real backend event listing.
- Movie/event details.
- Search.
- Filtering.
- Pagination where appropriate.
- Event dates.
- Venue information.
- Real event UUIDs.

### Seat selection

- Real seat maps from Inventory Service.
- Available seats.
- Held seats.
- Booked seats.
- Unavailable seats.
- Selection controls.
- Seat availability updates.
- Seat reservation.
- Clear error handling for seats that become unavailable.

### Checkout

- Real booking creation.
- Real booking status.
- Real payment API integration.
- Mock payment UI.
- Loading states.
- Success states.
- Failure states.
- Retry behavior.
- Prevent duplicate submissions.

### Customer dashboard

- Profile.
- Booking history.
- Booking details.
- Booking statuses.
- Ticket history.
- Ticket details.

### Tickets

- Display actual generated tickets.
- Display QR codes.
- Ticket verification status.
- Ticket download or printable ticket view.

### Administration

- Event management.
- Venue management.
- Seat layout management.
- Booking management.
- Payment monitoring.
- Ticket management.

### Ticket verification

- Verification interface for authorized users.
- QR scanning if the existing frontend supports a camera library or if a suitable dependency can be added.
- Manual ticket verification fallback.
- Verification result.
- Ticket usage recording.

Remove the demo checkout logic and fake localStorage booking system.

Do not store real bookings, payments, tickets or seat reservation state as the authoritative source in localStorage.

Frontend caching may be used for non-critical UI data, but the backend must be authoritative.

---

## 15. API GATEWAY

Improve the existing Nginx gateway without breaking the current routes.

Ensure the following routes work:

- /api/auth/
- /api/events/
- /api/movies/
- /api/venues/
- /api/inventory/
- /api/bookings/
- /api/payments/
- /api/tickets/
- /media/

Requirements:

- Proper proxy configuration.
- Consistent error handling.
- Request ID.
- Correlation ID.
- CORS configuration.
- Rate limiting.
- Timeout handling.
- Proper request forwarding.
- Correct health checks.
- Avoid returning misleading HTML errors for API failures.
- Protect sensitive routes where appropriate.

The gateway must be the public entry point for the frontend.

Do not unnecessarily expose the internal service ports to the host.

---

## 16. DATABASE AND SECURITY

Review and improve database security.

Maintain six independent databases and service-specific database credentials.

Implement:

- Least privilege.
- Appropriate database permissions.
- PostgreSQL connection security.
- Restriction of unnecessary cross-database access.
- Environment-based credentials.
- Secure secret management for local development.
- Proper .env handling.
- No real credentials in Git.
- No unnecessary shared database permissions.
- Appropriate migrations.

Review:

- JWT security.
- Role-based authorization.
- Object-level authorization.
- IDOR vulnerabilities.
- Input validation.
- API permissions.
- CSRF where applicable.
- CORS.
- Rate limiting.
- File upload validation.
- SQL injection protections.
- Payment security.
- Ticket verification security.
- Admin permissions.

Never trust the frontend to determine customer identity, price, payment status, ticket status or booking ownership.

---

## 17. DOCKER AND INFRASTRUCTURE

Improve the existing Docker Compose system.

Ensure all services can start properly.

Implement:

- Service health checks.
- Dependency readiness.
- Correct startup sequencing.
- Proper environment variables.
- Persistent database volumes.
- RabbitMQ configuration.
- Redis configuration.
- Gateway configuration.
- Frontend configuration.
- Database initialization.
- Reliable migration execution.

Avoid using Django's development server as the production server.

Use an appropriate production-oriented server such as Gunicorn for Django services where appropriate.

Ensure local development remains easy.

Provide commands to:

- Build.
- Start.
- Stop.
- Restart.
- Inspect.
- Run migrations.
- View logs.
- Run tests.
- Reset the local development environment safely.

Do not delete user data or persistent volumes without explicit confirmation.

---

## 18. AUTOMATED TESTING

Implement actual tests across the entire system.

### Unit tests

Test each service's business logic.

### API tests

Test each service's API endpoints.

### Authentication tests

Test:

- Login.
- Registration.
- Refresh.
- Logout.
- Unauthorized access.
- Role restrictions.

### Inventory tests

Test:

- Seat generation.
- Seat availability.
- Seat holds.
- Seat release.
- Expiration.
- Concurrent reservation attempts.
- Duplicate reservations.

### Booking tests

Test:

- Booking creation.
- Booking confirmation.
- Cancellation.
- Expiration.
- Ownership.
- Invalid requests.

### Payment tests

Test:

- Successful payment.
- Failed payment.
- Duplicate payment requests.
- Idempotency.
- Refund workflow where implemented.

### Ticket tests

Test:

- Ticket generation.
- Ticket retrieval.
- QR generation.
- Verification.
- Duplicate verification.
- Invalid tickets.
- Used tickets.

### Integration tests

Test the entire workflow:

CUSTOMER → EVENT → SEAT → BOOKING → PAYMENT → CONFIRMATION → TICKET → VERIFICATION.

Test failure scenarios and compensation logic.

### Docker tests

Verify:

- Services start.
- Health endpoints work.
- Readiness endpoints work.
- Database connections work.
- Gateway routes work.
- RabbitMQ works.
- Redis works where integrated.

Do not write tests that simply assert that a scaffold returns HTTP 200.

Tests must validate actual business functionality.

---

## 19. QA AND VERIFICATION

Update the existing QA scripts or create appropriate new QA scripts.

Create an automated verification suite that checks:

- All six services.
- All databases.
- Service isolation.
- Gateway routes.
- Authentication.
- Event APIs.
- Inventory APIs.
- Booking APIs.
- Payment APIs.
- Ticket APIs.
- RabbitMQ publishers and consumers.
- Redis integrations where applicable.
- Frontend integration.
- Complete checkout workflow.
- Ticket verification.
- Failure scenarios.

Execute tests where possible.

Do not claim a feature works if it has not been tested.

Report clearly:

- Implemented.
- Tested and passed.
- Tested and failed.
- Not tested.
- Blocked.

If Docker is unavailable, continue implementing the code, perform static checks and available unit tests, and explicitly identify the remaining runtime verification steps.

---

## 20. IMPLEMENTATION RULES — DO NOT STOP AT A PLAN

I do not want a report describing what should be implemented.

I want you to actually modify my project.

Follow these rules:

1. Start by inspecting the repository.
2. Create an implementation checklist.
3. Work through the checklist.
4. Implement missing models.
5. Implement migrations.
6. Implement APIs.
7. Implement service communication.
8. Implement RabbitMQ publishers and consumers.
9. Implement the distributed workflow.
10. Implement payment simulation.
11. Implement ticket generation.
12. Integrate the frontend.
13. Remove the fake checkout implementation.
14. Update Docker Compose.
15. Update Nginx.
16. Improve security.
17. Add automated tests.
18. Run tests.
19. Fix discovered bugs.
20. Re-run tests.
21. Verify gateway routes.
22. Verify the complete booking workflow.
23. Update documentation.

Do not stop after implementing one service.

Do not stop after creating models.

Do not stop after creating serializers.

Do not stop after implementing API endpoints.

Do not stop after writing documentation.

Do not stop after writing tests without running them when execution is available.

Do not replace actual implementation with placeholders, fake API responses or TODO comments.

Do not leave Booking, Payment or Ticket as scaffolds.

Do not leave the frontend using localStorage for its actual booking, payment or ticket workflow.

Do not create a parallel alternative application.

Modify the existing codebase.

If implementation is too large for a single execution session, maintain a progress checklist in the repository and continue from the unfinished tasks rather than declaring the project completed prematurely.

---

## 21. DOCUMENTATION

Update the documentation to describe the real implemented architecture.

Create or update:

- README.md.
- Architecture documentation.
- Service responsibilities.
- Database ownership.
- API documentation.
- API contracts.
- RabbitMQ event documentation.
- Booking workflow documentation.
- Saga workflow documentation.
- Payment provider documentation.
- Ticket verification documentation.
- Docker setup.
- Environment variables.
- Testing instructions.
- Troubleshooting instructions.

Documentation must reflect the actual implementation, not planned features.

---

## 22. FINAL ACCEPTANCE CRITERIA

The project is considered successfully implemented only if the following are genuinely functional:

- [ ] All six services are implemented.
- [ ] All six services own separate databases.
- [ ] Identity works.
- [ ] Event management works.
- [ ] Venue management works.
- [ ] Real event IDs are used.
- [ ] Seat layouts are retrieved from the backend.
- [ ] Seats can be reserved safely.
- [ ] Duplicate seat reservation is prevented.
- [ ] Booking creation works.
- [ ] Booking status management works.
- [ ] Payment simulation works.
- [ ] Payment failures are handled.
- [ ] Payment idempotency works.
- [ ] Successful payment confirms the booking.
- [ ] Inventory confirmation works.
- [ ] Ticket generation works.
- [ ] Tickets contain valid QR codes.
- [ ] Tickets can be retrieved by their owner.
- [ ] Ticket verification works.
- [ ] Used tickets cannot be reused.
- [ ] RabbitMQ is used for actual business messaging.
- [ ] Redis has real, justified integrations where needed.
- [ ] Distributed failure handling is implemented.
- [ ] Frontend uses real APIs.
- [ ] Fake localStorage checkout is removed.
- [ ] Admin functionality works.
- [ ] Role-based authorization works.
- [ ] Gateway routing works.
- [ ] Docker Compose works.
- [ ] Health checks work.
- [ ] Automated tests exist.
- [ ] Automated tests have been executed where possible.
- [ ] Integration tests cover the main booking workflow.
- [ ] Security checks have been performed.
- [ ] Documentation is updated.

---

## 23. FINAL REPORT

When you finish implementation, provide a detailed but honest report:

1. What was originally broken or incomplete.
2. What files were changed.
3. What files were created.
4. What was implemented in each service.
5. How the services communicate.
6. How RabbitMQ is used.
7. How Redis is used.
8. How the booking workflow works.
9. How payment works.
10. How ticket generation works.
11. How ticket verification works.
12. What changed in the frontend.
13. What changed in Docker.
14. What security improvements were made.
15. What automated tests were created.
16. Which tests passed.
17. Which tests failed.
18. What remains unimplemented, if anything.
19. Exact commands to start the project.
20. Exact commands to test the entire project.

**My objective is not to have six containers running. My objective is to have six independent, communicating, functional microservices that together provide a complete event/cinema booking platform.**

Begin by inspecting the existing repository and then implement the complete system.