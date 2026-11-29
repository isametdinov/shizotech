function dateOffset(days) {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return [date.getFullYear(), String(date.getMonth() + 1).padStart(2, '0'), String(date.getDate()).padStart(2, '0')].join('-');
}

export function createDemoScreening(movie, index = 0) {
  return {
    ...movie,
    id: `demo-${movie.imdb_id || movie.id}`,
    category: movie.genres?.[0] || movie.type?.toUpperCase() || 'MOVIE',
    event_date: dateOffset((index % 20) + 1),
    start_time: ['18:00', '19:30', '20:00', '21:00'][index % 4],
    venue_name: `CinemaLife Demo · ${index % 2 ? 'Riverside' : 'City Center'}`,
    base_price: String(55000 + (index % 5) * 5000),
    image_url: movie.poster_url || '',
    description: movie.overview || 'A featured film from the OMDb catalog.',
    hall: `Hall ${(index % 3) + 1}`,
    is_demo: true,
  };
}

export function demoSeatsFor(movieId) {
  const reserved = JSON.parse(localStorage.getItem('demo_reserved_seats') || '{}')[movieId] || [];
  return Array.from({ length: 8 }, (_, rowIndex) => String.fromCharCode(65 + rowIndex)).flatMap((row, rowIndex) =>
    Array.from({ length: 10 }, (_, seatIndex) => {
      const seat_number = String(rowIndex * 10 + seatIndex + 1);
      const id = `${movieId}-${row}-${seat_number}`;
      const key = `Standard-${row}-${seat_number}`;
      const blocked = !reserved.includes(key) && (rowIndex === 3 && seatIndex === 4 || (rowIndex * 7 + seatIndex * 3) % 17 === 0);
      return { id, section: 'Standard', row, seat_number, status: reserved.includes(key) || blocked ? 'UNAVAILABLE' : 'AVAILABLE' };
    }),
  );
}

export function isDemoSeatReserved(movieId, seat) {
  const reserved = JSON.parse(localStorage.getItem('demo_reserved_seats') || '{}')[movieId] || [];
  return reserved.includes(`${seat.section}-${seat.row}-${seat.seat_number}`);
}

export function saveDemoBooking(movie, seats, profile) {
  const reservedByMovie = JSON.parse(localStorage.getItem('demo_reserved_seats') || '{}');
  const booked = seats.map(seat => `${seat.section}-${seat.row}-${seat.seat_number}`);
  const ticketSeats = seats.map(seat => `Section ${seat.section}, row ${seat.row}, seat ${seat.seat_number}`);
  reservedByMovie[movie.id] = [...new Set([...(reservedByMovie[movie.id] || []), ...booked])];
  localStorage.setItem('demo_reserved_seats', JSON.stringify(reservedByMovie));
  const bookings = JSON.parse(localStorage.getItem('demo_bookings') || '[]');
  const booking = {
    code: `CL-${Math.random().toString(36).slice(2, 8).toUpperCase()}`,
    movieId: movie.id, username: profile.username, title: movie.title, image_url: movie.image_url, venue_name: movie.venue_name,
    event_date: movie.event_date, start_time: movie.start_time, seats: ticketSeats, total: (Number(movie.base_price) * booked.length).toFixed(2),
    created_at: new Date().toISOString(), payment_status: 'DEMO_PAID', payment_method: 'DEMO_CARD',
  };
  localStorage.setItem('demo_bookings', JSON.stringify([booking, ...bookings]));
  return booking;
}
