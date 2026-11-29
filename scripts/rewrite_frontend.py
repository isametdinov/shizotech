import pathlib
import re

path = pathlib.Path('frontend/src/App.jsx')
text = path.read_text(encoding='utf-8')


def replace_function(src, name, new_code):
    lines = src.split('\n')
    start = next(i for i, line in enumerate(lines) if re.match(rf'^function {re.escape(name)}\b', line))
    end = next(i for i in range(start + 1, len(lines)) if lines[i] == '}')
    return '\n'.join(lines[:start] + new_code.rstrip('\n').split('\n') + lines[end + 1:])


text = text.replace("import { createDemoScreening, demoSeatsFor, isDemoSeatReserved, saveDemoBooking } from './demoCinema.js';\n", "")

text = text.replace(
    "  const [reducedMotion, setReducedMotion] = useState(false);\n  const dragStart = useRef(null);",
    "  const [reducedMotion, setReducedMotion] = useState(false);\n  const [screenings, setScreenings] = useState([]);\n  const dragStart = useRef(null);")
text = text.replace(
    "  useEffect(() => {\n    const mediaQuery = window.matchMedia('(prefers-reduced-motion: reduce)');",
    "  useEffect(() => {\n    let active = true;\n    api.get('/api/events/').then(({ data }) => { if (active) setScreenings(Array.isArray(data) ? data : data.results || []); }).catch(() => { if (active) setScreenings([]); });\n    return () => { active = false; };\n  }, []);\n  useEffect(() => {\n    const mediaQuery = window.matchMedia('(prefers-reduced-motion: reduce)');", 1)
text = text.replace(
    "{featuredLoading ? <div className=\"loading-grid\" aria-label=\"Loading showtimes\"><i /><i /><i /></div> : upcoming.length ? <EventGrid events={upcoming.slice(0, 3).map(createDemoScreening)} /> : <div className=\"empty-panel\"><span className=\"empty-star\">&#10035;</span><div><b>{featuredError || 'No featured movies available.'}</b><p>OMDb films become bookable demo screenings when the catalog loads.</p></div></div>}",
    "{featuredLoading ? <div className=\"loading-grid\" aria-label=\"Loading showtimes\"><i /><i /><i /></div> : screenings.length ? <EventGrid events={screenings.slice(0, 3)} /> : <div className=\"empty-panel\"><span className=\"empty-star\">&#10035;</span><div><b>No screenings are on sale yet.</b><p>Published cinema events from the Event service will appear here.</p></div></div>}")
text = text.replace("<p className=\"eyebrow\">DEMO CINEMA</p><h2>Choose a film, <span>choose your seat.</span></h2>", "<p className=\"eyebrow\">NOW SHOWING</p><h2>Choose a film, <span>choose your seat.</span></h2>")
text = text.replace("All demo showtimes <span>&#8599;</span>", "All showtimes <span>&#8599;</span>")

text = replace_function(text, 'EventsPage', r'''
function EventsPage() {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [filters, setFilters] = useState(() => ({ search: new URLSearchParams(window.location.search).get('search') || '', category: '', date: '' }));
  async function loadEvents(query = filters) {
    setLoading(true); setError('');
    try {
      const params = { search: query.search.trim(), category: query.category.trim() };
      if (query.date) params.date = query.date;
      const { data } = await api.get('/api/events/', { params });
      setEvents(Array.isArray(data) ? data : data.results || []);
    } catch (requestError) {
      setEvents([]);
      setError(requestError.response?.data?.detail || 'Showtimes could not be loaded from the Event service.');
    } finally { setLoading(false); }
  }
  useEffect(() => { loadEvents({ search: new URLSearchParams(window.location.search).get('search') || '', category: '', date: '' }); }, []);
  function submit(event) { event.preventDefault(); loadEvents(); }
  function clearFilters() { const empty = { search: '', category: '', date: '' }; setFilters(empty); loadEvents(empty); }
  return <main className="content-page">
    <div className="page-intro"><div><p className="eyebrow">REAL SCREENINGS · LIVE SEAT MAPS</p><h1 className="section-title">Find a film, <span>pick a seat.</span></h1><p className="intro">Every screening below is a real bookable event with a UUID, a venue, a price and a live seat map.</p></div><div className="intro-side">Seats are held for 10 minutes<br />while you pay.</div></div>
    <form className="filter-bar" onSubmit={submit}>
      <label className="search-field"><span>&#8981;</span><input aria-label="Search events" placeholder="Movie, genre, or cinema" value={filters.search} onChange={e => setFilters({ ...filters, search: e.target.value })} /></label>
      <label className="filter-field"><span>GENRE</span><input aria-label="Filter by genre" placeholder="Any genre" value={filters.category} onChange={e => setFilters({ ...filters, category: e.target.value })} /></label>
      <label className="filter-field"><span>DATE</span><input aria-label="Filter by date" type="date" value={filters.date} onChange={e => setFilters({ ...filters, date: e.target.value })} /></label>
      <button className="button primary filter-submit" type="submit">Find screenings <span>&#8599;</span></button>
    </form>
    <div className="results-row"><span>{loading ? 'Checking showtimes...' : `${events.length} ${events.length === 1 ? 'screening' : 'screenings'} on sale`}</span>{(filters.search || filters.category || filters.date) && <button className="clear-button" onClick={clearFilters} type="button">Clear filters &times;</button>}</div>
    {error && <div className="notice" role="status">{error}</div>}
    {loading ? <div className="loading-grid" aria-label="Loading screenings"><i /><i /><i /></div> : events.length ? <EventGrid events={events} /> : <div className="empty-panel"><span className="empty-star">&#10035;</span><div><b>No screenings match those filters.</b><p>Try another date, title, or genre.</p></div><button className="text-link" onClick={clearFilters} type="button">Show all screenings &rarr;</button></div>}
  </main>;
}
''')

text = replace_function(text, 'DiscoverMovieDetailPage', r'''
function DiscoverMovieDetailPage() {
  const { movieId } = useParams();
  const [movie, setMovie] = useState(null);
  const [screenings, setScreenings] = useState([]);
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    setMovie(null); setError('');
    Promise.all([api.get(`/api/movies/${movieId}/`), api.get(`/api/movies/${movieId}/screenings/`)])
      .then(([movieResponse, screeningResponse]) => {
        if (!active) return;
        setMovie(movieResponse.data);
        setScreenings(Array.isArray(screeningResponse.data) ? screeningResponse.data : []);
      })
      .catch(requestError => { if (active) setError(requestError.response?.data?.detail || Object.values(requestError.response?.data || {}).flat().join(' ') || 'Movie details could not be loaded.'); });
    return () => { active = false; };
  }, [movieId]);
  if (error) return <main className="content-page"><Link className="back-link" to="/movies">&#8592; Discover movies</Link><div className="empty-panel"><b>{error}</b></div></main>;
  if (!movie) return <main className="content-page"><div className="loading-grid" aria-label="Loading movie"><i /></div></main>;
  const year = movie.release_year || movie.release_date?.slice(-4);
  return <main className="content-page detail-page">
    <Link className="back-link" to="/movies">&#8592; Discover movies</Link>
    <section className="event-hero movie-discovery-hero"><div className={`event-hero-art poster-art ${movie.poster_url ? '' : 'poster-no-image'}`}><span className="poster-fallback"><small>{year || 'CINEMALIFE'}</small><b>{movie.title}</b><i>{movie.original_language?.toUpperCase() || 'MOVIE'}</i></span>{movie.poster_url && <img src={movie.poster_url} alt={`${movie.title} poster`} />}</div><div className="event-hero-copy"><p className="eyebrow">{year || 'MOVIE'} / {movie.runtime ? `${movie.runtime} MIN` : 'FEATURE FILM'} / IMDb {movie.vote_average ? Number(movie.vote_average).toFixed(1) : '—'}</p><h1>{movie.title}</h1><p className="detail-description">{movie.overview || 'Synopsis unavailable.'}</p><div className="price-note"><span>Release date</span><b>{movie.release_date || 'To be announced'}</b></div></div></section>
    <section className="manage-event-list"><div className="section-heading"><div><p className="eyebrow">BOOKABLE SCREENINGS</p><h2>Choose a <span>showtime.</span></h2></div><span>{screenings.length} on sale</span></div>
      {screenings.length ? screenings.map(screening => <div className="manage-event-row" key={screening.id}><div><b>{formatDate(screening.event_date, screening.start_time)}</b><span>{screening.venue_name} · {Number(screening.base_price).toLocaleString()} UZS</span></div><div className="manage-event-actions"><Link className="button primary" to={`/events/${screening.id}`}>Choose seats <span>&#8599;</span></Link></div></div>) : <div className="empty-panel"><span className="empty-star">&#10035;</span><div><b>No screenings scheduled yet.</b><p>This film is in the OMDb catalog but is not on sale. An administrator can create a real screening for it.</p></div></div>}
    </section>
    <p className="demo-note">Movie metadata is provided by OMDb. Only the screenings listed above are bookable CinemaLife events.</p>
  </main>;
}
''')

text = replace_function(text, 'EventDetail', r'''
function EventDetail({ authenticated }) {
  const { eventId } = useParams();
  const navigate = useNavigate();
  const [event, setEvent] = useState(null);
  const [seats, setSeats] = useState([]);
  const [selected, setSelected] = useState([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    setEvent(null); setSeats([]); setSelected([]); setError('');
    Promise.all([api.get(`/api/events/${eventId}/`), api.get('/api/inventory/seats/', { params: { event_id: eventId } })])
      .then(([eventResponse, seatResponse]) => {
        if (!active) return;
        const eventSeats = Array.isArray(seatResponse.data) ? seatResponse.data : seatResponse.data.results || [];
        const availableIds = new Set(eventSeats.filter(seat => seat.status === 'AVAILABLE').map(seat => seat.id));
        setEvent(eventResponse.data); setSeats(eventSeats);
        try {
          const pending = JSON.parse(sessionStorage.getItem('pending_checkout') || 'null');
          setSelected(pending?.eventId === eventId ? (pending.seatIds || []).filter(id => availableIds.has(id)) : []);
        } catch { setSelected([]); }
      })
      .catch(() => { if (active) setError('We could not find that screening. It may have moved or sold out.'); });
    return () => { active = false; };
  }, [eventId]);
  const sections = [...new Set(seats.map(seat => seat.section))];
  const selectedSeats = seats.filter(seat => selected.includes(seat.id));
  const toggleSeat = id => setSelected(current => current.includes(id) ? current.filter(seatId => seatId !== id) : current.length >= 8 ? current : [...current, id]);
  async function continueToPayment() {
    if (!selected.length) return;
    if (!authenticated) { navigate(`/login?next=${encodeURIComponent(`/events/${eventId}`)}`); return; }
    const freshSeats = seats.filter(seat => selected.includes(seat.id));
    if (freshSeats.length !== selected.length || freshSeats.some(seat => seat.status !== 'AVAILABLE')) {
      setError('One or more selected seats are no longer available. Please choose again.');
      return;
    }
    setBusy(true); setError('');
    try {
      const { data: hold } = await api.post('/api/inventory/holds/', { event_id: eventId, seat_ids: selected });
      sessionStorage.setItem('pending_checkout', JSON.stringify({
        holdId: hold.id, eventId, event, seatIds: hold.seat_ids, seats: hold.seats,
        total: Number(event.base_price) * hold.seats.length, expiresAt: hold.expires_at,
      }));
      navigate('/payment');
    } catch (requestError) {
      const detail = requestError.response?.data;
      setError(detail?.detail || Object.values(detail || {}).flat().join(' ') || 'Those seats could not be held. Choose seats again.');
      try {
        const { data } = await api.get('/api/inventory/seats/', { params: { event_id: eventId } });
        setSeats(Array.isArray(data) ? data : data.results || []);
        setSelected([]);
      } catch { /* Keep the original error visible. */ }
    } finally { setBusy(false); }
  }
  if (error && !event) return <main className="content-page"><Link className="back-link" to="/events">&larr; All screenings</Link><div className="empty-panel"><b>{error}</b><Link className="text-link" to="/events">Browse screenings &rarr;</Link></div></main>;
  if (!event) return <main className="content-page"><div className="loading-grid" aria-label="Loading screening"><i /></div></main>;
  return <main className="content-page detail-page">
    <Link className="back-link" to="/events">&larr; All screenings</Link>
    <section className="event-hero"><div className={`event-hero-art poster-art ${event.image_url ? '' : 'poster-no-image'}`}><PosterFallback movie={event} />{event.image_url && <img src={event.image_url} alt={`${event.title} poster`} onError={e => { e.currentTarget.style.display = 'none'; e.currentTarget.parentElement.classList.add('poster-no-image'); }} />}</div><div className="event-hero-copy"><p className="eyebrow">{event.category || 'MOVIE'}</p><h1>{event.title}</h1><p className="detail-date">{formatDate(event.event_date, event.start_time)}</p><div className="venue-card"><span className="venue-icon">&#8982;</span><div><b>{event.venue_name || 'Cinema'}</b><small>Live seat map from the Inventory service</small></div></div><p className="detail-description">{event.description || 'Find your seat and enjoy the show on the big screen.'}</p><div className="price-note"><span>Tickets from</span><b>{Number(event.base_price).toLocaleString()} UZS</b></div></div></section>
    <section className="seat-section"><div className="section-heading"><div><p className="eyebrow">CINEMA HALL</p><h2>Choose your <span>seat.</span></h2></div><span className="availability-count">{seats.filter(seat => seat.status === 'AVAILABLE').length} seats open</span></div>
      {error && <div className="notice" role="alert">{error}</div>}
      {seats.length ? <div className="seat-layout"><div className="seat-map"><div className="cinema-screen"><span>SCREEN</span></div>{sections.map(section => <div className="seat-section-group" key={section}><p>{section}</p>{[...new Set(seats.filter(seat => seat.section === section).map(seat => seat.row))].map(row => <div className="cinema-seat-row" key={row}><span className="seat-row-label">{row}</span><div className="seat-grid">{seats.filter(seat => seat.section === section && seat.row === row).sort((a, b) => compareSeatNumbers(a.seat_number, b.seat_number)).map(seat => <button key={seat.id} type="button" className={`seat ${seat.status.toLowerCase()} ${selected.includes(seat.id) ? 'selected' : ''}`} disabled={seat.status !== 'AVAILABLE'} aria-pressed={selected.includes(seat.id)} aria-label={`Row ${seat.row}, seat ${seat.seat_number}, ${seat.status.toLowerCase()}`} title={`Row ${seat.row}, Seat ${seat.seat_number} (${seat.status.toLowerCase()})`} onClick={() => toggleSeat(seat.id)}>{seat.seat_number}</button>)}</div><span className="seat-row-label">{row}</span></div>)}</div>)}<div className="seat-legend"><span><i className="legend-open" /> Available</span><span><i className="legend-selected" /> Selected</span><span><i className="legend-unavailable" /> Held / taken</span></div></div><aside className="selection-card"><p className="eyebrow">YOUR SELECTION</p><b className="selection-count">{selected.length ? `${selected.length} ${selected.length === 1 ? 'seat' : 'seats'}` : 'Pick your seats'}</b>{selectedSeats.length > 0 && <p className="selected-seat-list">{selectedSeats.map(seat => `${seat.section} · ${seat.row}${seat.seat_number}`).join(', ')}</p>}<p>{selected.length ? `Estimated total ${(Number(event.base_price) * selected.length).toLocaleString()} UZS` : 'Select up to 8 seats on the map.'}</p><button className="button primary" type="button" disabled={!selected.length || busy} onClick={continueToPayment}>{busy ? 'Holding seats…' : !authenticated ? 'Sign in to reserve' : selected.length ? 'Hold seats & continue' : 'Select a seat'} <span>&#8599;</span></button><small>Seats are held for 10 minutes. Price is confirmed by the Booking service.</small></aside></div> : <div className="empty-panel"><span className="empty-star">&#10035;</span><div><b>Seat map coming soon.</b><p>This screening has no seats yet. An administrator can generate the layout.</p></div></div>}
    </section>
  </main>;
}
''')

text = replace_function(text, 'PaymentPage', r'''
function PaymentPage({ profile }) {
  const navigate = useNavigate();
  const [checkout] = useState(() => { try { return JSON.parse(sessionStorage.getItem('pending_checkout') || 'null'); } catch { return null; } });
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [decline, setDecline] = useState(false);
  const [idempotencyKey] = useState(() => (window.crypto?.randomUUID?.() || `checkout-${Date.now()}`));
  if (!checkout?.holdId || !checkout?.event) return <main className="content-page checkout-page"><p className="eyebrow">CHECKOUT</p><h1 className="section-title">No seats <span>to confirm.</span></h1><p className="intro">Choose a screening and hold available seats before starting checkout.</p><Link className="button primary" to="/events">Browse screenings <span>&#8599;</span></Link></main>;
  const selectedSeats = checkout.seats || [];
  const total = Number(checkout.total || 0);
  async function pay() {
    setBusy(true); setError('');
    try {
      const { data: booking } = await api.post('/api/bookings/', { hold_id: checkout.holdId });
      const { data: payment } = await api.post('/api/payments/', {
        booking_id: booking.id,
        simulate: decline ? 'failure' : 'success',
        idempotency_key: `${idempotencyKey}-${decline ? 'decline' : 'pay'}`,
      });
      if (payment.status === 'SUCCEEDED') {
        sessionStorage.removeItem('pending_checkout');
        navigate(`/payment/success/${booking.id}`);
        return;
      }
      if (payment.status === 'PROCESSING') {
        const { data: settled } = await api.post(`/api/payments/${payment.id}/process/`);
        if (settled.status === 'SUCCEEDED') {
          sessionStorage.removeItem('pending_checkout');
          navigate(`/payment/success/${booking.id}`);
          return;
        }
      }
      setError(payment.status === 'FAILED' ? 'The mock payment was declined. Choose seats again.' : `Payment status: ${payment.status}. Try again.`);
    } catch (requestError) {
      const detail = requestError.response?.data;
      setError(detail?.detail || Object.values(detail || {}).flat().join(' ') || 'Checkout failed. Your hold may have expired; choose seats again.');
    } finally { setBusy(false); }
  }
  return <main className="content-page checkout-page"><Link className="back-link" to={`/events/${checkout.eventId}`}>&larr; Back to seat selection</Link><div className="page-intro"><div><p className="eyebrow">CHECKOUT</p><h1 className="section-title">Review your <span>order.</span></h1><p className="intro">The Booking service creates the booking and the Payment service charges the local mock provider.</p></div></div>
    {error && <p className="notice" role="alert">{error}</p>}
    <div className="checkout-layout"><section className="checkout-card checkout-action-card"><p className="eyebrow">MOCK PAYMENT</p><div className="demo-payment-banner"><span className="demo-payment-icon">&#10003;</span><div><b>Mock provider · no real charge</b><small>No card number or CVV is collected, stored or sent.</small></div><span className="payment-tag">TEST MODE</span></div><div className="demo-card-preview"><span>CINEMALIFE MOCK</span><b>•••• &nbsp;•••• &nbsp;•••• &nbsp;4242</b><div><span>TEST CARDHOLDER</span><span>12/30</span></div></div><div className="checkout-notice"><b>What will happen</b><p>1. Booking service creates a pending booking from your hold.<br />2. Payment service settles it with the deterministic mock provider.<br />3. Confirmation reserves seats and the Ticket service issues QR tickets.</p></div><label className="checkout-toggle"><input type="checkbox" checked={decline} onChange={event => setDecline(event.target.checked)} /> Simulate a declined payment (test failure path)</label><button className="button primary checkout-submit" type="button" disabled={busy} onClick={pay}>{busy ? 'Processing payment…' : `Pay ${total.toLocaleString()} UZS (mock)`} <span>&#8599;</span></button><p className="checkout-reassurance">This is a deterministic local mock, not a financial transaction.</p></section>
      <aside className="checkout-card order-summary"><p className="eyebrow">YOUR ORDER</p><h2>{checkout.event.title}</h2><p>{formatDate(checkout.event.event_date, checkout.event.start_time)}</p><p>{checkout.event.venue_name}</p><div className="summary-line"><span>Seats ({selectedSeats.length})</span><b>{selectedSeats.map(seat => seat.label || `${seat.section} · ${seat.row}${seat.seat_number}`).join(', ')}</b></div><div className="summary-line"><span>Hold expires</span><b>{new Date(checkout.expiresAt).toLocaleTimeString()}</b></div><div className="summary-total"><span>Expected total</span><b>{total.toLocaleString()} UZS</b></div>{profile?.email && <p className="checkout-contact">Booking for <b>{profile.email}</b></p>}</aside>
    </div>
  </main>;
}
''')

text = replace_function(text, 'PaymentSuccessPage', r'''
function TicketQr({ ticketId }) {
  const [svg, setSvg] = useState('');
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    api.get(`/api/tickets/${ticketId}/qr/`)
      .then(({ data }) => { if (active) setSvg(data.svg || ''); })
      .catch(() => { if (active) setError('QR unavailable'); });
    return () => { active = false; };
  }, [ticketId]);
  if (error) return <span className="ticket-qr-note">{error}</span>;
  if (!svg) return <span className="ticket-qr-note">Loading QR…</span>;
  return <div className="ticket-qr" dangerouslySetInnerHTML={{ __html: svg }} aria-label="Ticket QR code" />;
}

function PaymentSuccessPage() {
  const { bookingId } = useParams();
  const [booking, setBooking] = useState(null);
  const [tickets, setTickets] = useState([]);
  const [error, setError] = useState('');
  async function load() {
    try {
      const [bookingResponse, ticketResponse] = await Promise.all([
        api.get(`/api/bookings/${bookingId}/`),
        api.get('/api/tickets/', { params: { booking_id: bookingId } }),
      ]);
      setBooking(bookingResponse.data);
      setTickets(Array.isArray(ticketResponse.data) ? ticketResponse.data : ticketResponse.data.results || []);
    } catch { setError('That booking could not be loaded.'); }
  }
  useEffect(() => { load(); }, [bookingId]);
  if (error) return <main className="content-page"><div className="empty-panel"><b>{error}</b><Link className="text-link" to="/events">Browse screenings &rarr;</Link></div></main>;
  if (!booking) return <main className="content-page"><div className="loading-grid" aria-label="Loading booking"><i /></div></main>;
  const confirmed = booking.status === 'CONFIRMED';
  return <main className="content-page payment-success"><div className={`success-mark ${confirmed ? '' : 'is-pending'}`}>{confirmed ? '✓' : '⏳'}</div><p className="eyebrow">{confirmed ? 'BOOKING CONFIRMED' : `BOOKING ${booking.status}`}</p><h1 className="section-title">{confirmed ? <>You're going <span>to the movies.</span></> : <>Payment is <span>being confirmed.</span></>}</h1><p className="intro">{confirmed ? 'Your seats are reserved and your tickets were issued by the Ticket service.' : 'The payment may still be processing. Refresh in a moment.'}</p>
    <div className="ticket-card"><div className="ticket-card-copy"><p className="event-date">{booking.event_date ? formatDate(booking.event_date, booking.start_time) : 'Screening time'} </p><b>{booking.event_title}</b><span>{booking.venue_name}</span><span>Seats {(booking.seat_labels || []).join(', ')} · {Number(booking.total_price).toLocaleString()} {booking.currency}</span><small>BOOKING · {booking.id}</small><small>STATUS · {booking.status}</small></div></div>
    {tickets.length > 0 && <section className="ticket-history"><div className="section-heading"><div><p className="eyebrow">ISSUED TICKETS</p><h2>Your <span>QR passes.</span></h2></div><span>{tickets.length} tickets</span></div><div className="event-grid">{tickets.map(ticket => <article className="ticket-card" key={ticket.id}><TicketQr ticketId={ticket.id} /><div className="ticket-card-copy"><b>{ticket.event_title}</b><span>{ticket.seat_label}</span><small>{ticket.status} · {ticket.verification_code.slice(0, 10)}…</small></div></article>)}</div></section>}
    <div className="actions">{!confirmed && <button className="button" type="button" onClick={load}>Refresh status</button>}<Link className="button primary" to="/account">View my tickets <span>&#8599;</span></Link><Link className="text-link" to="/events">Browse more screenings</Link></div></main>;
}
''')

text = replace_function(text, 'AccountPage', r'''
function AccountPage({ profile, onLogout }) {
  const [bookings, setBookings] = useState([]);
  const [tickets, setTickets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  async function load() {
    setLoading(true); setError('');
    try {
      const [bookingResponse, ticketResponse] = await Promise.all([api.get('/api/bookings/'), api.get('/api/tickets/')]);
      setBookings(Array.isArray(bookingResponse.data) ? bookingResponse.data : bookingResponse.data.results || []);
      setTickets(Array.isArray(ticketResponse.data) ? ticketResponse.data : ticketResponse.data.results || []);
    } catch { setError('Your bookings and tickets could not be loaded.'); }
    finally { setLoading(false); }
  }
  useEffect(() => { if (profile) load(); }, [profile]);
  if (!profile) return <main className="content-page"><div className="loading-grid" aria-label="Loading account"><i /></div></main>;
  async function cancelBooking(id) {
    if (!window.confirm('Cancel this pending booking? Its seats will be released.')) return;
    setMessage(''); setError('');
    try { await api.post(`/api/bookings/${id}/cancel/`, { reason: 'Cancelled by customer' }); setMessage('Booking cancelled and seats released.'); await load(); }
    catch (requestError) { setError(requestError.response?.data?.detail || 'That booking could not be cancelled.'); }
  }
  return <main className="content-page account-page"><p className="eyebrow">YOUR CINEMALIFE</p><h1 className="section-title">Good to have<br /><span>you here.</span></h1><p className="demo-note">Bookings, payments and tickets below come from the backend services, not browser storage.</p><div className="account-card"><div className="account-avatar">{(profile.first_name || profile.username).slice(0, 1).toUpperCase()}</div><div><b>{profile.first_name || profile.username} {profile.last_name}</b><span>{profile.email}</span><small>MEMBER SINCE {new Date(profile.date_joined).toLocaleDateString(undefined, { month: 'long', year: 'numeric' })}</small></div></div>
    {message && <p className="success-message" role="status">✓ {message}</p>}{error && <p className="notice" role="alert">{error}</p>}
    <section className="ticket-history"><div className="section-heading"><div><p className="eyebrow">BOOKINGS</p><h2>Your <span>orders.</span></h2></div><span>{bookings.length} total</span></div>
      {loading ? <div className="loading-grid"><i /></div> : bookings.length ? bookings.map(booking => <article className="ticket-card" key={booking.id}><div className="ticket-card-copy"><p className="event-date">{booking.event_date ? formatDate(booking.event_date, booking.start_time) : 'Screening'}</p><b>{booking.event_title}</b><span>{booking.venue_name}</span><span>Seats {(booking.seat_labels || []).join(', ')} · {Number(booking.total_price).toLocaleString()} {booking.currency}</span><small>{booking.status} · {booking.id}</small></div>{booking.status === 'PENDING' && <button className="button" type="button" onClick={() => cancelBooking(booking.id)}>Cancel booking</button>}</article>) : <div className="history-card"><span className="history-icon">&#10035;</span><div><b>No bookings yet.</b><p>Pick a screening, choose your seats, and your bookings will show up here.</p></div><Link className="text-link" to="/events">Browse screenings &rarr;</Link></div>}
    </section>
    <section className="ticket-history"><div className="section-heading"><div><p className="eyebrow">TICKETS</p><h2>Your <span>QR passes.</span></h2></div><span>{tickets.length} issued</span></div>
      {tickets.length ? <div className="event-grid">{tickets.map(ticket => <article className="ticket-card" key={ticket.id}><TicketQr ticketId={ticket.id} /><div className="ticket-card-copy"><b>{ticket.event_title}</b><span>{ticket.seat_label}</span><span>{ticket.event_date} {ticket.start_time ? `· ${ticket.start_time.slice(0, 5)}` : ''}</span><small>{ticket.status} · code {ticket.verification_code.slice(0, 8)}…</small></div></article>)}</div> : <div className="history-card"><span className="history-icon">&#10035;</span><div><b>No tickets yet.</b><p>Tickets appear here after a payment is confirmed.</p></div></div>}
    </section>
    <button className="button" type="button" onClick={onLogout}>Sign out</button></main>;
}
''')

new_components = r'''
function VerifyTicketPage({ profile }) {
  const [code, setCode] = useState('');
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  if (!profile) return <main className="content-page"><div className="loading-grid" aria-label="Loading profile"><i /></div></main>;
  if (!['ADMIN', 'TICKET_VERIFIER'].includes(profile.role)) return <main className="content-page"><div className="empty-panel"><b>Ticket verification is restricted.</b><p>Ask an administrator for the TICKET_VERIFIER role.</p><Link className="text-link" to="/account">Back to account &rarr;</Link></div></main>;
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError(''); setResult(null);
    try {
      const { data } = await api.post('/api/tickets/verify/', { code: code.trim() });
      setResult(data);
    } catch (requestError) {
      const data = requestError.response?.data;
      if (data?.result) setResult(data);
      else setError(data?.detail || 'That code could not be verified.');
    } finally { setBusy(false); }
  }
  return <main className="content-page"><Link className="back-link" to="/account">&larr; Account</Link><p className="eyebrow">TICKET VERIFICATION</p><h1 className="section-title">Scan or enter <span>a ticket code.</span></h1><p className="intro">Only authorized verifiers and administrators can consume a ticket. A ticket can be accepted once.</p>
    <form className="filter-bar" onSubmit={submit}><label className="search-field"><span>&#9635;</span><input aria-label="Ticket verification code" placeholder="Paste the ticket verification code" value={code} onChange={event => setCode(event.target.value)} required /></label><button className="button primary filter-submit" type="submit" disabled={busy || !code.trim()}>{busy ? 'Checking…' : 'Verify ticket'} <span>&#8599;</span></button></form>
    {error && <p className="notice" role="alert">{error}</p>}
    {result && <div className={`checkout-card ${result.result === 'VALID' ? 'verification-valid' : 'verification-invalid'}`}><p className="eyebrow">RESULT · {result.result}</p><h2>{result.result === 'VALID' ? 'Ticket accepted.' : result.result === 'ALREADY_USED' ? 'Ticket already used.' : 'Ticket not valid.'}</h2><p>{result.detail}</p>{result.ticket && <div className="summary-line"><span>{result.ticket.event_title} · {result.ticket.seat_label}</span><b>{result.ticket.status}</b></div>}{result.result === 'ALREADY_USED' && result.ticket?.used_at && <p className="notice">Used at {new Date(result.ticket.used_at).toLocaleString()}</p>}</div>}
  </main>;
}

function AdminOperations() {
  const [bookings, setBookings] = useState([]);
  const [payments, setPayments] = useState([]);
  const [tickets, setTickets] = useState([]);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  async function load() {
    setError('');
    try {
      const [bookingResponse, paymentResponse, ticketResponse] = await Promise.all([api.get('/api/bookings/'), api.get('/api/payments/'), api.get('/api/tickets/')]);
      setBookings(Array.isArray(bookingResponse.data) ? bookingResponse.data : bookingResponse.data.results || []);
      setPayments(Array.isArray(paymentResponse.data) ? paymentResponse.data : paymentResponse.data.results || []);
      setTickets(Array.isArray(ticketResponse.data) ? ticketResponse.data : ticketResponse.data.results || []);
    } catch { setError('Operations data could not be loaded.'); }
  }
  useEffect(() => { load(); }, []);
  async function act(label, request) {
    setMessage(''); setError('');
    try { await request(); setMessage(label); await load(); }
    catch (requestError) { setError(requestError.response?.data?.detail || `${label} failed.`); }
  }
  return <section className="manage-event-list"><div className="section-heading"><div><p className="eyebrow">OPERATIONS</p><h2>Bookings, payments <span>& tickets.</span></h2></div><span>{bookings.length} bookings · {payments.length} payments · {tickets.length} tickets</span></div>
    {message && <p className="success-message" role="status">✓ {message}</p>}{error && <p className="notice" role="alert">{error}</p>}
    <h3>Bookings</h3>
    {bookings.length ? bookings.map(booking => <div className="manage-event-row" key={booking.id}><div><b>{booking.event_title || booking.event_id}</b><span>{booking.status} · {Number(booking.total_price).toLocaleString()} {booking.currency} · {booking.id}</span></div><div className="manage-event-actions">{['PENDING', 'CONFIRMED'].includes(booking.status) && <button className="danger-action" type="button" onClick={() => window.confirm('Cancel and refund this booking?') && act('Booking cancelled.', () => api.post(`/api/bookings/${booking.id}/cancel/`, { reason: 'Admin cancellation' }))}>Cancel / refund</button>}</div></div>) : <div className="empty-note">No bookings yet.</div>}
    <h3>Payments</h3>
    {payments.length ? payments.map(payment => <div className="manage-event-row" key={payment.id}><div><b>{payment.status} · {Number(payment.amount).toLocaleString()} {payment.currency}</b><span>{payment.provider} · booking {payment.booking_id} · {payment.id}</span></div><div className="manage-event-actions">{payment.status === 'SUCCEEDED' && <button className="danger-action" type="button" onClick={() => window.confirm('Refund this payment?') && act('Payment refunded.', () => api.post(`/api/payments/${payment.id}/refund/`, { reason: 'Admin refund' }))}>Refund</button>}</div></div>) : <div className="empty-note">No payments yet.</div>}
    <h3>Tickets</h3>
    {tickets.length ? tickets.map(ticket => <div className="manage-event-row" key={ticket.id}><div><b>{ticket.status} · {ticket.event_title}</b><span>{ticket.seat_label} · {ticket.customer_id}</span></div><div className="manage-event-actions">{ticket.status === 'ACTIVE' && <button className="danger-action" type="button" onClick={() => window.confirm('Cancel this ticket?') && act('Ticket cancelled.', () => api.post(`/api/tickets/${ticket.id}/cancel/`, { reason: 'Admin cancellation' }))}>Cancel ticket</button>}</div></div>) : <div className="empty-note">No tickets yet.</div>}
  </section>;
}

'''
text = text.replace('export default function App() {', new_components + 'export default function App() {', 1)

lines = text.split('\n')
start = next(i for i, line in enumerate(lines) if line.startswith('function AdminDashboard('))
end = next(i for i in range(start + 1, len(lines)) if lines[i] == '}')
block = lines[start:end]
for i in range(len(block) - 1, -1, -1):
    if '</main>;' in block[i]:
        block[i] = block[i].replace('</main>;', '  <AdminOperations />\n  </main>;')
        break
lines[start:end] = block
text = '\n'.join(lines)

text = text.replace('<Route path="/payment" element={<PaymentPage profile={profile} />} />', '<Route path="/payment" element={authenticated ? <PaymentPage profile={profile} /> : <AuthPage onLogin={() => setAuthenticated(true)} />} />')
text = text.replace('path="/payment/success/:bookingCode" element={<PaymentSuccessPage profile={profile} />}', 'path="/payment/success/:bookingId" element={<PaymentSuccessPage />}')
text = text.replace("profile?.role === 'ADMIN' && <Link className=\"nav-manage\" to=\"/manage\" onClick={() => setMenuOpen(false)}>Manage</Link>", "profile?.role === 'ADMIN' && <Link className=\"nav-manage\" to=\"/manage\" onClick={() => setMenuOpen(false)}>Manage</Link>}{(profile?.role === 'ADMIN' || profile?.role === 'TICKET_VERIFIER') && <Link className=\"nav-manage\" to=\"/verify\" onClick={() => setMenuOpen(false)}>Verify</Link>}")
text = text.replace('<Route path="/manage" element={', '<Route path="/verify" element={authenticated ? <VerifyTicketPage profile={profile} /> : <AuthPage onLogin={() => setAuthenticated(true)} />} /><Route path="/manage" element={')

path.write_text(text, encoding='utf-8')
print('App.jsx rewritten:', len(text.split('\n')), 'lines')
