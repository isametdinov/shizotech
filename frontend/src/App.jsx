import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link, Route, Routes, useLocation, useNavigate, useParams } from 'react-router-dom';
import { api, clearTokens, saveTokens, tokenStore } from './api.js';
import { createDemoScreening, demoSeatsFor, isDemoSeatReserved, saveDemoBooking } from './demoCinema.js';

function formatDate(date, time) {
  const value = new Date(`${date}T${time || '00:00:00'}`);
  return new Intl.DateTimeFormat(undefined, {
    weekday: 'short', month: 'long', day: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit',
  }).format(value);
}

function compareSeatNumbers(left, right) {
  return String(left).localeCompare(String(right), undefined, { numeric: true, sensitivity: 'base' });
}

const ABOUT_TRAILERS = [
  { imdbId: 'tt0111161', title: 'The Shawshank Redemption', videoId: 'PLl99DlL6b4', label: 'Warner Bros. official trailer' },
  { imdbId: 'tt0468569', title: 'The Dark Knight', videoId: 'kmJLuwP3MbY', label: 'Warner Bros. official trailer' },
  { imdbId: 'tt1375666', title: 'Inception', videoId: 'Qwe6qXFTdgc', label: 'Warner Bros. digital trailer' },
  { imdbId: 'tt0110912', title: 'Pulp Fiction', videoId: 'tGpTpVyI_OQ', label: 'Miramax official trailer' },
];

function ParticleOcean() {
  const canvasRef = useRef(null);
  useEffect(() => {
    const canvas = canvasRef.current;
    const context = canvas?.getContext('2d');
    if (!canvas || !context) return undefined;
    const motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
    let width = 0;
    let height = 0;
    let pixelRatio = 1;
    let frame = 0;
    let columns = 0;
    let rows = 0;
    const spacing = 19;
    function resize() {
      const bounds = canvas.getBoundingClientRect();
      pixelRatio = Math.min(window.devicePixelRatio || 1, 1.5);
      width = bounds.width;
      height = bounds.height;
      canvas.width = Math.round(width * pixelRatio);
      canvas.height = Math.round(height * pixelRatio);
      context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
      columns = Math.ceil(width / spacing) + 1;
      rows = Math.ceil(height / spacing) + 1;
      draw(0);
    }
    function draw(time) {
      context.clearRect(0, 0, width, height);
      const phase = time * 0.00022;
      for (let row = 0; row < rows; row += 1) {
        for (let column = 0; column < columns; column += 1) {
          const x = column * spacing;
          const y = row * spacing;
          const swell = Math.sin(x * 0.008 + phase + Math.sin(y * 0.012 - phase) * 1.6);
          const ripple = Math.cos(x * 0.017 - y * 0.014 + phase * 1.7);
          const crest = Math.max(0, swell * 0.65 + ripple * 0.35);
          const driftY = swell * 10 + ripple * 3;
          const fade = Math.min(1, x / 150, (width - x) / 150, (height - y) / 150);
          const alpha = Math.max(0, (0.045 + crest * crest * 0.42) * fade);
          if (alpha < 0.025) continue;
          context.beginPath();
          context.fillStyle = `rgba(214, 244, 119, ${alpha})`;
          context.arc(x + Math.sin(row * 0.11 + phase) * 2, y + driftY, 0.65 + crest * 1.05, 0, Math.PI * 2);
          context.fill();
        }
      }
    }
    function animate(time) {
      draw(time);
      if (!motionQuery.matches && !document.hidden) frame = window.requestAnimationFrame(animate);
    }
    function start() {
      window.cancelAnimationFrame(frame);
      if (!motionQuery.matches && !document.hidden) frame = window.requestAnimationFrame(animate);
      else draw(0);
    }
    resize();
    start();
    const observer = new ResizeObserver(resize);
    observer.observe(canvas.parentElement);
    motionQuery.addEventListener('change', start);
    document.addEventListener('visibilitychange', start);
    return () => {
      window.cancelAnimationFrame(frame);
      observer.disconnect();
      motionQuery.removeEventListener('change', start);
      document.removeEventListener('visibilitychange', start);
    };
  }, []);
  return <canvas ref={canvasRef} className="particle-ocean" aria-hidden="true" />;
}

function GhostCursor() {
  const canvasRef = useRef(null);
  useEffect(() => {
    const canvas = canvasRef.current;
    const context = canvas?.getContext('2d');
    if (!canvas || !context) return undefined;
    const hero = canvas.parentElement;
    const motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
    const smallScreen = window.matchMedia('(max-width: 650px)');
    const particles = [];
    const maxParticles = 72;
    let width = 0;
    let height = 0;
    let ratio = 1;
    let frame = 0;
    let lastFrame = 0;
    let lastEmit = 0;
    let pointer = { x: 0, y: 0, inside: false };
    let ghost = { x: 0, y: 0, initialized: false };
    let previousGhost = { x: 0, y: 0 };

    function resize() {
      const bounds = hero.getBoundingClientRect();
      width = bounds.width;
      height = bounds.height;
      ratio = Math.min(window.devicePixelRatio || 1, 1.5);
      canvas.width = Math.round(width * ratio);
      canvas.height = Math.round(height * ratio);
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
    }
    function onPointerMove(event) {
      const bounds = hero.getBoundingClientRect();
      pointer = { x: event.clientX - bounds.left, y: event.clientY - bounds.top,
        inside: event.clientX >= bounds.left && event.clientX <= bounds.right && event.clientY >= bounds.top && event.clientY <= bounds.bottom };
      if (pointer.inside && !frame && !motionQuery.matches && !smallScreen.matches && !document.hidden) frame = requestAnimationFrame(animate);
    }
    function emit(x, y, count) {
      for (let i = 0; i < count && particles.length < maxParticles; i += 1) {
        const angle = Math.random() * Math.PI * 2;
        const speed = 0.12 + Math.random() * 0.28;
        particles.push({ x: x + (Math.random() - 0.5) * 9, y: y + (Math.random() - 0.5) * 9,
          vx: Math.cos(angle) * speed, vy: -0.12 - Math.random() * 0.3, age: 0,
          life: 0.85 + Math.random() * 0.8, size: 7 + Math.random() * 13,
          phase: Math.random() * Math.PI * 2, curl: (Math.random() - 0.5) * 0.9 });
      }
    }
    function drawParticle(particle) {
      const progress = particle.age / particle.life;
      const alpha = Math.sin(Math.PI * progress) * 0.115;
      const radius = particle.size * (0.55 + progress * 1.15);
      const gradient = context.createRadialGradient(particle.x, particle.y, 0, particle.x, particle.y, radius);
      gradient.addColorStop(0, `rgba(214, 244, 119, ${alpha})`);
      gradient.addColorStop(0.42, `rgba(169, 207, 91, ${alpha * 0.48})`);
      gradient.addColorStop(1, 'rgba(169, 207, 91, 0)');
      context.fillStyle = gradient;
      context.beginPath();
      context.arc(particle.x, particle.y, radius, 0, Math.PI * 2);
      context.fill();
    }
    function animate(time) {
      frame = 0;
      const dt = Math.min((time - (lastFrame || time)) / 16.67, 2.5);
      lastFrame = time;
      context.clearRect(0, 0, width, height);
      if (pointer.inside && !smallScreen.matches) {
        if (!ghost.initialized) { ghost = { x: pointer.x, y: pointer.y, initialized: true }; previousGhost = { ...ghost }; }
        ghost.x += (pointer.x - ghost.x) * (1 - Math.pow(0.78, dt));
        ghost.y += (pointer.y - ghost.y) * (1 - Math.pow(0.78, dt));
        const distance = Math.hypot(ghost.x - previousGhost.x, ghost.y - previousGhost.y);
        if (distance > 1.4 && time - lastEmit > 24) {
          emit(ghost.x, ghost.y, Math.min(2, Math.ceil(distance / 13)));
          lastEmit = time;
          previousGhost = { ...ghost };
        }
      }
      for (let i = particles.length - 1; i >= 0; i -= 1) {
        const p = particles[i];
        p.age += dt / 60;
        const curl = Math.sin(p.age * 5 + p.phase) * p.curl;
        p.x += (p.vx + curl * 0.22) * dt;
        p.y += (p.vy - Math.cos(p.age * 3 + p.phase) * 0.06) * dt;
        p.vx += Math.sin(p.age * 4 + p.phase) * 0.003 * dt;
        if (p.age >= p.life) particles.splice(i, 1);
        else drawParticle(p);
      }
      if (!motionQuery.matches && !document.hidden && !smallScreen.matches && (pointer.inside || particles.length)) frame = requestAnimationFrame(animate);
    }
    function start() {
      cancelAnimationFrame(frame);
      particles.length = 0;
      lastFrame = 0;
      if (!motionQuery.matches && !smallScreen.matches && !document.hidden) frame = requestAnimationFrame(animate);
      else context.clearRect(0, 0, width, height);
    }
    resize();
    start();
    const observer = new ResizeObserver(resize);
    observer.observe(hero);
    window.addEventListener('pointermove', onPointerMove, { passive: true });
    motionQuery.addEventListener('change', start);
    smallScreen.addEventListener('change', start);
    document.addEventListener('visibilitychange', start);
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      window.removeEventListener('pointermove', onPointerMove);
      motionQuery.removeEventListener('change', start);
      smallScreen.removeEventListener('change', start);
      document.removeEventListener('visibilitychange', start);
    };
  }, []);
  return <canvas ref={canvasRef} className="ghost-cursor" aria-hidden="true" />;
}

function Starfield() {
  const stars = useMemo(() => {
    function layer(count, seed, minAlpha, maxAlpha, blur) {
      let state = seed;
      const random = () => {
        state = (state * 16807) % 2147483647;
        return (state - 1) / 2147483646;
      };
      return Array.from({ length: count }, () => {
        const x = (random() * 100).toFixed(2);
        const y = (random() * 100).toFixed(2);
        const alpha = (minAlpha + random() * (maxAlpha - minAlpha)).toFixed(2);
        return `${x}vw ${y}vh ${blur}px 0 rgba(255,255,255,${alpha})`;
      }).join(',');
    }
    return [layer(150, 841, 0.05, 0.3, 0), layer(18, 1949, 0.35, 0.7, 1.2)];
  }, []);
  return <div className="starfield" aria-hidden="true"><i style={{ boxShadow: stars[0] }} /><i style={{ boxShadow: stars[1] }} /></div>;
}

function Home() {
  const [upcoming, setUpcoming] = useState([]);
  const [featuredLoading, setFeaturedLoading] = useState(true);
  const [featuredError, setFeaturedError] = useState('');
  const [activeMovieIndex, setActiveMovieIndex] = useState(0);
  const [paused, setPaused] = useState(false);
  const [hovered, setHovered] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(false);
  const dragStart = useRef(null);
  const dragged = useRef(false);
  useEffect(() => {
    api.get('/api/movies/featured/').then(({ data }) => setUpcoming(data.results || [])).catch(() => { setUpcoming([]); setFeaturedError('Featured movies are temporarily unavailable.'); }).finally(() => setFeaturedLoading(false));
  }, []);
  useEffect(() => {
    const mediaQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
    const updateMotionPreference = () => setReducedMotion(mediaQuery.matches);
    updateMotionPreference();
    mediaQuery.addEventListener('change', updateMotionPreference);
    return () => mediaQuery.removeEventListener('change', updateMotionPreference);
  }, []);
  useEffect(() => {
    if (paused || hovered || reducedMotion || upcoming.length < 2) return undefined;
    const timer = window.setInterval(() => {
      setActiveMovieIndex(index => (index + 1) % upcoming.length);
    }, 6000);
    return () => window.clearInterval(timer);
  }, [paused, hovered, reducedMotion, upcoming.length]);
  useEffect(() => {
    setActiveMovieIndex(index => Math.min(index, Math.max(upcoming.length - 1, 0)));
  }, [upcoming.length]);
  function showMovie(index) {
    setActiveMovieIndex((index + upcoming.length) % upcoming.length);
  }
  function handlePointerDown(event) { dragStart.current = event.clientX; dragged.current = false; }
  function handlePointerUp(event) {
    if (dragStart.current === null) return;
    const distance = event.clientX - dragStart.current;
    if (Math.abs(distance) > 45) { dragged.current = true; showMovie(activeMovieIndex + (distance < 0 ? 1 : -1)); }
    dragStart.current = null;
  }
  const activeMovie = upcoming[activeMovieIndex];
  const ringCount = Math.max(20, upcoming.length);
  const ringStep = 360 / ringCount;
  return <>
    <main className="home-hero carousel-hero" onMouseEnter={() => setHovered(true)} onMouseLeave={() => setHovered(false)}>
      <Starfield />
      <div className="landing-copy">
        <div className="landing-badge"><span aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M5 8.5h14v11H5zM8 5v3.5M16 5v3.5M5 12h14M9 12v7M15 12v7" /></svg></span><b>MOVIE NIGHTS, MADE SIMPLE</b></div>
        <h1>Find your next<br /><span>movie night.</span></h1>
        <p className="intro">Discover a film, choose the seats you love, and make the big screen part of your plans.</p>
        <Link className="button primary cinema-cta" to="/events">Explore showtimes <span>&#8599;</span></Link>
      </div>
      <div className="poster-ring-scene" onPointerDown={handlePointerDown} onPointerUp={handlePointerUp} onPointerCancel={() => { dragStart.current = null; }} aria-hidden="true">
        <div className="poster-ring">
          {upcoming.length > 0 && Array.from({ length: ringCount }, (_, index) => {
            const movie = upcoming[index % upcoming.length];
            const degrees = ((index * ringStep - activeMovieIndex * ringStep + 540) % 360) - 180;
            const radians = degrees * Math.PI / 180;
            const cosine = Math.cos(radians);
            const visible = Math.abs(degrees) <= 54;
            const x = 760 * Math.sin(radians);
            const z = 760 * (1 - cosine);
            return <div key={`${movie.id}-${index}`} className={`ring-card ${visible ? '' : 'is-culled'} ${index === activeMovieIndex ? 'is-front' : ''}`} style={{ transform: `translate3d(${x.toFixed(2)}px,0,${z.toFixed(2)}px) rotateY(${-degrees}deg)`, filter: `brightness(${(0.68 + cosine * 0.32).toFixed(2)})` }}>
              <div className={`ring-card-art ${movie.poster_url ? '' : 'poster-no-image'}`}>
                <PosterFallback movie={movie} />
                {movie.poster_url && <img src={movie.poster_url} alt={`${movie.title} poster`} loading="lazy" onError={event => { event.currentTarget.style.display = 'none'; event.currentTarget.parentElement.classList.add('poster-no-image'); }} />}
                <span className="ring-card-edge" />
              </div>
            </div>;
          })}
        </div>
      </div>
      <div className="slideshow-controls carousel-controls" aria-label="Featured movie controls">
        <button type="button" aria-label="Previous movie" disabled={upcoming.length < 2} onClick={() => showMovie(activeMovieIndex - 1)}>&larr;</button>
        <div className="slideshow-dots">{upcoming.map((movie, index) => <button key={movie.id} type="button" className={index === activeMovieIndex ? 'active' : ''} aria-label={`Show ${movie.title}`} aria-current={index === activeMovieIndex ? 'true' : undefined} onClick={() => showMovie(index)} />)}</div>
        <button type="button" aria-label={paused ? 'Play carousel' : 'Pause carousel'} onClick={() => setPaused(!paused)}>{paused ? <>&#9654;</> : <>&#10074;&#10074;</>}</button>
        <button type="button" aria-label="Next movie" disabled={upcoming.length < 2} onClick={() => showMovie(activeMovieIndex + 1)}>&rarr;</button>
      </div>
      <div className="hero-meta"><span><i className="dot" /> MOVIES, CINEMAS, SEATS</span><span>DISCOVER Â· CHOOSE Â· WATCH</span></div>
    </main>
    <section className="home-upcoming"><div className="section-heading"><div><p className="eyebrow">DEMO CINEMA</p><h2>Choose a film, <span>choose your seat.</span></h2></div><Link className="text-link" to="/events">All demo showtimes <span>&#8599;</span></Link></div>
      {featuredLoading ? <div className="loading-grid" aria-label="Loading showtimes"><i /><i /><i /></div> : upcoming.length ? <EventGrid events={upcoming.slice(0, 3).map(createDemoScreening)} /> : <div className="empty-panel"><span className="empty-star">&#10035;</span><div><b>{featuredError || 'No featured movies available.'}</b><p>OMDb films become bookable demo screenings when the catalog loads.</p></div></div>}
    </section>
    <FeaturedMoviesShowcase movies={upcoming} loading={featuredLoading} error={featuredError} />
  </>;
}

function PosterFallback({ movie }) {
  return <span className="poster-fallback">
    <small>{movie.release_year || 'CINEMALIFE ORIGINAL'}</small>
    <b>{movie.title}</b>
    <i>{movie.category || movie.genres?.[0] || (movie.id?.startsWith('tt') ? 'FEATURED FILM' : 'NOW SHOWING')}</i>
  </span>;
}

function EventGrid({ events }) {
  return <div className="event-grid">{events.map((event, index) => <Link className="event-card" to={`/events/${event.id}`} key={event.id}>
    <div className={`event-art art-tone-${index % 3} ${event.image_url ? '' : 'poster-no-image'}`}><PosterFallback movie={event} />{event.image_url && <img src={event.image_url} alt={`${event.title} movie poster`} onError={e => { e.currentTarget.style.display = 'none'; e.currentTarget.parentElement.classList.add('poster-no-image'); }} />}<span className="card-arrow">&#8599;</span></div>
    <div className="event-info"><p className="event-date">{formatDate(event.event_date, event.start_time)}</p><p className="event-format">{event.category || 'MOVIE'}{event.release_year ? ` Â· ${event.release_year}` : ''}</p><h3>{event.title}</h3><div className="event-bottom"><span>{event.venue_name || 'Cinema'}</span><span>From {Number(event.base_price).toLocaleString()} UZS</span></div></div>
  </Link>)}</div>;
}

function FeaturedMoviesShowcase({ movies, loading, error }) {
  return <section className="home-upcoming"><div className="section-heading"><div><p className="eyebrow">FEATURED MOVIES Â· OMDb</p><h2>Real films, <span>ready to discover.</span></h2></div><Link className="text-link" to="/movies">Explore movies <span>&#8599;</span></Link></div>
    {loading ? <div className="loading-grid" aria-label="Loading featured movies"><i /><i /><i /></div> : movies.length ? <div className="event-grid">{movies.map((movie, index) => <Link className="event-card" to={`/movies/${movie.id}`} key={movie.id}><div className={`event-art art-tone-${index % 3} ${movie.poster_url ? '' : 'poster-no-image'}`}><span className="poster-fallback"><small>{movie.release_year || 'OMDb'}</small><b>{movie.title}</b><i>{movie.genres?.[0] || 'FEATURED FILM'}</i></span>{movie.poster_url && <img src={movie.poster_url} alt={`${movie.title} poster`} loading="lazy" onError={event => { event.currentTarget.style.display = 'none'; event.currentTarget.parentElement.classList.add('poster-no-image'); }} />}<span className="card-arrow">&#8599;</span></div><div className="event-info"><p className="event-date">{movie.release_year || 'Release year unavailable'}</p><p className="event-format">{movie.vote_average ? `IMDb Â· ${Number(movie.vote_average).toFixed(1)}/10` : 'FEATURED MOVIE'}</p><h3>{movie.title}</h3><div className="event-bottom"><span>{movie.genres?.[0] || 'Movie'}</span><span>View details &#8594;</span></div></div></Link>)}</div> : <div className="empty-panel"><span className="empty-star">&#10035;</span><div><b>{error || 'Featured movies are unavailable.'}</b><p>Movie posters and details are provided by OMDb.</p></div></div>}
  </section>;
}

function DiscoverMoviesPage() {
  const [movies, setMovies] = useState([]);
  const initialQuery = new URLSearchParams(window.location.search).get('query') || '';
  const [query, setQuery] = useState(initialQuery);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  async function loadMovies(search = '') {
    setLoading(true); setError('');
    try {
      const { data } = search.trim()
        ? await api.get('/api/movies/search/', { params: { query: search.trim(), page: 1 } })
        : await api.get('/api/movies/featured/');
      setMovies(data.results || []);
    } catch (requestError) {
      setMovies([]);
      setError(requestError.response?.data?.detail || 'The movie catalog could not be loaded. Please try again later.');
    } finally { setLoading(false); }
  }
  useEffect(() => { loadMovies(initialQuery); }, []);
  function submit(event) { event.preventDefault(); loadMovies(query); }
  return <main className="content-page">
    <div className="page-intro"><div><p className="eyebrow">POWERED BY OMDb</p><h1 className="section-title">Discover <span>movies.</span></h1><p className="intro">Browse featured films or search any title in the OMDb movie database.</p></div></div>
    <form className="filter-bar" onSubmit={submit}><label className="search-field"><span>&#8981;</span><input aria-label="Search movies" placeholder="Search movie titles" value={query} onChange={event => setQuery(event.target.value)} /></label><button className="button primary filter-submit" type="submit">Search movies <span>&#8599;</span></button></form>
    <div className="results-row"><span>{loading ? 'Loading movie catalog...' : `${movies.length} ${movies.length === 1 ? 'movie' : 'movies'}`}</span></div>
    {error && <div className="notice" role="status">{error}</div>}
    {loading ? <div className="loading-grid" aria-label="Loading movies"><i /><i /><i /></div> : movies.length ? <div className="event-grid">{movies.map((movie, index) => <Link className="event-card" to={`/movies/${movie.id}`} key={movie.id}><div className={`event-art art-tone-${index % 3} ${movie.poster_url ? '' : 'poster-no-image'}`}><span className="poster-fallback"><small>{movie.release_year || 'OMDb'}</small><b>{movie.title}</b><i>{movie.genres?.[0] || movie.type || 'MOVIE'}</i></span>{movie.poster_url && <img src={movie.poster_url} alt={`${movie.title} poster`} loading="lazy" onError={event => { event.currentTarget.style.display = 'none'; event.currentTarget.parentElement.classList.add('poster-no-image'); }} />}<span className="card-arrow">&#8599;</span></div><div className="event-info"><p className="event-date">{movie.release_year || 'Release year unavailable'}</p><p className="event-format">OMDb RATING {movie.vote_average ? `Â· ${Number(movie.vote_average).toFixed(1)}` : ''}</p><h3>{movie.title}</h3><div className="event-bottom"><span>{movie.type || 'Movie'}</span><span>Movie details &#8594;</span></div></div></Link>)}</div> : error ? <div className="empty-panel"><span className="empty-star">&#10035;</span><div><b>{error}</b><p>Movie information is temporarily unavailable from OMDb.</p></div></div> : query.trim() ? <div className="empty-panel"><span className="empty-star">&#10035;</span><div><b>No movies found.</b><p>Try another title.</p></div></div> : null}
    <p className="demo-note">Movie information provided by OMDb. A movie search result is not a CinemaLife screening; see Events for local showtimes.</p>
  </main>;
}

function DiscoverMovieDetailPage() {
  const { movieId } = useParams();
  const [movie, setMovie] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    setMovie(null); setError('');
    api.get(`/api/movies/${movieId}/`).then(({ data }) => { if (active) setMovie(data); })
      .catch(requestError => { if (active) setError(requestError.response?.data?.detail || Object.values(requestError.response?.data || {}).flat().join(' ') || 'Movie details could not be loaded.'); });
    return () => { active = false; };
  }, [movieId]);
  if (error) return <main className="content-page"><Link className="back-link" to="/movies">&#8592; Discover movies</Link><div className="empty-panel"><b>{error}</b></div></main>;
  if (!movie) return <main className="content-page"><div className="loading-grid" aria-label="Loading movie"><i /></div></main>;
  const year = movie.release_year || movie.release_date?.slice(-4);
  return <main className="content-page detail-page">
    <Link className="back-link" to="/movies">&#8592; Discover movies</Link>
    <section className="event-hero movie-discovery-hero"><div className={`event-hero-art poster-art ${movie.poster_url ? '' : 'poster-no-image'}`}><span className="poster-fallback"><small>{year || 'CINEMALIFE'}</small><b>{movie.title}</b><i>{movie.original_language?.toUpperCase() || 'MOVIE'}</i></span>{movie.poster_url && <img src={movie.poster_url} alt={`${movie.title} poster`} />}</div><div className="event-hero-copy"><p className="eyebrow">{year || 'MOVIE'} / {movie.runtime ? `${movie.runtime} MIN` : 'FEATURE FILM'} / IMDb {movie.vote_average ? Number(movie.vote_average).toFixed(1) : 'â€”'}</p><h1>{movie.title}</h1><p className="detail-description">{movie.overview || 'Synopsis unavailable.'}</p><div className="price-note"><span>Release date</span><b>{movie.release_date || 'To be announced'}</b></div><div className="actions"><Link className="button primary" to={`/events/demo-${movie.imdb_id || movie.id}`}>Book demo seats <span>&#8599;</span></Link></div></div></section>
    <p className="demo-note">Movie information provided by OMDb. This OMDb film is available as a sample screening with demo seats.</p>
  </main>;
}

function AboutPage() {
  const [movies, setMovies] = useState([]);
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    api.get('/api/movies/featured/').then(({ data }) => { if (active) setMovies(data.results || []); })
      .catch(requestError => { if (active) setError(requestError.response?.data?.detail || 'Movie posters could not be loaded.'); });
    return () => { active = false; };
  }, []);
  return <main className="content-page about-page">
    <div className="page-intro"><div><p className="eyebrow">ABOUT CINEMALIFE</p><h1 className="section-title">A better night <span>at the movies.</span></h1><p className="intro">Discover real films, explore a cinema-style seat map, and try a complete demo checkout without a charge.</p></div><div className="intro-side">OMDb films<br />Â· Demo seats Â·<br />No real payments</div></div>
    <section className="about-trailers"><div className="section-heading"><div><p className="eyebrow">TRAILERS ON YOUTUBE</p><h2>Take a look <span>before you book.</span></h2></div></div>
      <div className="trailer-grid">{ABOUT_TRAILERS.map(trailer => {
        const movie = movies.find(item => item.imdb_id === trailer.imdbId);
        return <article className="trailer-card" key={trailer.imdbId}><div className="trailer-frame"><iframe src={`https://www.youtube-nocookie.com/embed/${trailer.videoId}?rel=0`} title={`${trailer.title} trailer on YouTube`} loading="lazy" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerPolicy="strict-origin-when-cross-origin" allowFullScreen /></div><div className="trailer-copy">{movie?.poster_url && <img src={movie.poster_url} alt="" loading="lazy" />}<div><h3>{movie?.title || trailer.title}</h3><p>{trailer.label} Â· via YouTube</p><Link to={`/events/demo-${trailer.imdbId}`}>Book demo seats <span>&#8599;</span></Link></div></div></article>;
      })}</div>
      {error && <p className="notice" role="status">{error} Trailer videos remain available below.</p>}
      <p className="demo-note">Trailers are embedded from YouTube. Film details and posters come from OMDb. Demo showtimes and seat availability are illustrative only.</p>
    </section>
  </main>;
}

function EventsPage() {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [filters, setFilters] = useState(() => ({ search: new URLSearchParams(window.location.search).get('search') || '', category: '', date: '' }));
  async function loadEvents(query = filters) {
    setLoading(true); setError('');
    const normalizedQuery = { ...query, search: query.search.trim(), category: query.category.trim() };
    const search = normalizedQuery.search.toLowerCase();
    const category = normalizedQuery.category.toLowerCase();
    try {
      const { data } = await api.get('/api/movies/featured/');
      const screenings = (data.results || []).map(createDemoScreening);
      setEvents(screenings.filter(movie => (!search || `${movie.title} ${movie.category} ${movie.venue_name}`.toLowerCase().includes(search)) && (!category || movie.category.toLowerCase().includes(category)) && (!query.date || movie.event_date === query.date)));
    } catch (requestError) {
      setEvents([]);
      setError(requestError.response?.data?.detail || 'OMDb films and demo showtimes could not be loaded.');
    } finally { setLoading(false); }
  }
  useEffect(() => { loadEvents({ search: new URLSearchParams(window.location.search).get('search') || '', category: '', date: '' }); }, []);
  function submit(event) { event.preventDefault(); loadEvents(); }
  function clearFilters() { const empty = { search: '', category: '', date: '' }; setFilters(empty); loadEvents(empty); }
  return <main className="content-page">
    <div className="page-intro"><div><p className="eyebrow">OMDb FILMS Â· DEMO SHOWTIMES</p><h1 className="section-title">Find a movie, <span>pick a seat.</span></h1><p className="intro">Every featured film has a sample screening and a cinema seat map.</p></div><div className="intro-side">Try the full booking<br />and demo payment flow.</div></div>
    <form className="filter-bar" onSubmit={submit}>
      <label className="search-field"><span>&#8981;</span><input aria-label="Search movies or cinemas" placeholder="Movie, genre, or cinema" value={filters.search} onChange={e => setFilters({ ...filters, search: e.target.value })} /></label>
      <label className="filter-field"><span>GENRE</span><input aria-label="Filter by genre" placeholder="Any genre" value={filters.category} onChange={e => setFilters({ ...filters, category: e.target.value })} /></label>
      <label className="filter-field"><span>DATE</span><input aria-label="Filter by date" type="date" value={filters.date} onChange={e => setFilters({ ...filters, date: e.target.value })} /></label>
      <button className="button primary filter-submit" type="submit">Find movies <span>&#8599;</span></button>
    </form>
    <div className="results-row"><span>{loading ? 'Checking showtimes...' : `${events.length} ${events.length === 1 ? 'movie' : 'movies'} to explore`}</span>{(filters.search || filters.category || filters.date) && <button className="clear-button" onClick={clearFilters} type="button">Clear filters &times;</button>}</div>
    {error && <div className="notice" role="status">{error}</div>}
    {loading ? <div className="loading-grid" aria-label="Loading movies"><i /><i /><i /></div> : events.length ? <><EventGrid events={events} />{events.some(movie => movie.id.startsWith('demo-')) && <p className="demo-note">DEMO SHOWTIMES â€” Sample screening details and seats only. Demo bookings stay in this browser; no real seats are reserved and no payment is processed.</p>}</> : <div className="empty-panel"><span className="empty-star">&#10035;</span><div><b>No movies match those filters.</b><p>Try another date, title, or genre.</p></div><button className="text-link" onClick={clearFilters} type="button">Show all movies &rarr;</button></div>}
  </main>;
}

function EventDetail() {
  const { eventId } = useParams();
  const navigate = useNavigate();
  const [event, setEvent] = useState(null);
  const [seats, setSeats] = useState([]);
  const [selected, setSelected] = useState([]);
  const [error, setError] = useState('');
  const isDemo = eventId.startsWith('demo-');
  useEffect(() => {
    let active = true;
    setEvent(null); setSeats([]); setSelected([]); setError('');
    if (isDemo) {
      const imdbId = eventId.slice('demo-'.length);
      api.get('/api/movies/featured/').then(({ data }) => {
        if (!active) return;
        const movies = data.results || [];
        const movieIndex = movies.findIndex(item => (item.imdb_id || item.id) === imdbId);
        if (movieIndex < 0) { setError('We could not find that OMDb movie.'); return; }
        const screening = createDemoScreening(movies[movieIndex], movieIndex);
        const availableSeats = demoSeatsFor(screening.id);
        setEvent(screening); setSeats(availableSeats);
        try {
          const pending = JSON.parse(sessionStorage.getItem('pending_checkout') || 'null');
          const availableIds = new Set(availableSeats.filter(seat => seat.status === 'AVAILABLE').map(seat => seat.id));
          setSelected(pending?.movieId === screening.id ? (pending.seatIds || []).filter(id => availableIds.has(id)) : []);
        } catch { setSelected([]); }
      }).catch(requestError => { if (active) setError(requestError.response?.data?.detail || 'The OMDb movie could not be loaded.'); });
      return () => { active = false; };
    }
    Promise.all([api.get(`/api/events/${eventId}/`), api.get('/api/inventory/seats/', { params: { event_id: eventId } })])
      .then(([eventResponse, seatResponse]) => {
        if (active) {
          const eventSeats = seatResponse.data.map(seat => isDemoSeatReserved(eventId, seat) ? { ...seat, status: 'UNAVAILABLE' } : seat);
          const availableIds = new Set(eventSeats.filter(seat => seat.status === 'AVAILABLE').map(seat => seat.id));
          setEvent(eventResponse.data); setSeats(eventSeats);
          try {
            const pending = JSON.parse(sessionStorage.getItem('pending_checkout') || 'null');
            setSelected(pending?.movieId === eventId ? (pending.seatIds || []).filter(id => availableIds.has(id)) : []);
          } catch { setSelected([]); }
        }
      })
      .catch(() => { if (active) setError('We could not find that movie. It may have moved or sold out.'); });
    return () => { active = false; };
  }, [eventId, isDemo]);
  const sections = [...new Set(seats.map(seat => seat.section))];
  const selectedSeats = seats.filter(seat => selected.includes(seat.id));
  const toggleSeat = id => setSelected(current => current.includes(id) ? current.filter(seatId => seatId !== id) : current.length >= 8 ? current : [...current, id]);
  function continueToPayment() {
    if (!selected.length) return;
    const selectedSeats = seats.filter(seat => selected.includes(seat.id));
    if (selectedSeats.length !== selected.length || selectedSeats.some(seat => seat.status !== 'AVAILABLE')) return;
    sessionStorage.setItem('pending_checkout', JSON.stringify({ movieId: event.id, movie: event, seatIds: selected, seats: selectedSeats }));
    navigate('/payment');
  }
  if (error) return <main className="content-page"><Link className="back-link" to="/events">&larr; All movies</Link><div className="empty-panel"><b>{error}</b><Link className="text-link" to="/events">Browse movies &rarr;</Link></div></main>;
  if (!event) return <main className="content-page"><div className="loading-grid" aria-label="Loading movie"><i /></div></main>;
  return <main className="content-page detail-page">
    <Link className="back-link" to="/events">&larr; All movies</Link>
    <section className="event-hero"><div className={`event-hero-art poster-art ${event.image_url ? '' : 'poster-no-image'}`}><PosterFallback movie={event} />{event.image_url && <img src={event.image_url} alt={`${event.title} movie poster`} onError={e => { e.currentTarget.style.display = 'none'; e.currentTarget.parentElement.classList.add('poster-no-image'); }} />}</div><div className="event-hero-copy"><p className="eyebrow">{event.category || 'MOVIE'}{event.release_year ? ` / ${event.release_year}` : ''}{event.runtime ? ` / ${event.runtime} / ${event.rating}` : ''}</p><h1>{event.title}</h1><p className="detail-date">{formatDate(event.event_date, event.start_time)}</p><div className="venue-card"><span className="venue-icon">&#8982;</span><div><b>{event.venue_name || 'Cinema'}</b><small>{event.hall || 'Cinema hall'} &middot; Choose your seat below</small></div></div><p className="detail-description">{event.description || 'Find your seat and enjoy the show on the big screen.'}</p><div className="price-note"><span>Tickets from</span><b>{Number(event.base_price).toLocaleString()} UZS</b></div></div></section>
    <section className="seat-section"><div className="section-heading"><div><p className="eyebrow">{event.hall || 'CINEMA HALL'}</p><h2>Choose your <span>seat.</span></h2></div><span className="availability-count">{seats.filter(seat => seat.status === 'AVAILABLE').length} seats open</span></div>
      {seats.length ? <div className="seat-layout"><div className="seat-map"><div className="cinema-screen"><span>SCREEN</span></div>{sections.map(section => <div className="seat-section-group" key={section}><p>{section}</p>{[...new Set(seats.filter(seat => seat.section === section).map(seat => seat.row))].map(row => <div className="cinema-seat-row" key={row}><span className="seat-row-label">{row}</span><div className="seat-grid">{seats.filter(seat => seat.section === section && seat.row === row).sort((a, b) => compareSeatNumbers(a.seat_number, b.seat_number)).map(seat => <button key={seat.id} type="button" className={`seat ${seat.status.toLowerCase()} ${selected.includes(seat.id) ? 'selected' : ''}`} disabled={seat.status !== 'AVAILABLE'} aria-pressed={selected.includes(seat.id)} aria-label={`Row ${seat.row}, seat ${seat.seat_number}, ${seat.status.toLowerCase()}`} title={`Row ${seat.row}, Seat ${seat.seat_number}`} onClick={() => toggleSeat(seat.id)}>{seat.seat_number}</button>)}</div><span className="seat-row-label">{row}</span></div>)}</div>)}<div className="seat-legend"><span><i className="legend-open" /> Available</span><span><i className="legend-selected" /> Selected</span><span><i className="legend-unavailable" /> Taken</span></div></div><aside className="selection-card"><p className="eyebrow">YOUR SELECTION</p><b className="selection-count">{selected.length ? `${selected.length} ${selected.length === 1 ? 'seat' : 'seats'}` : 'Pick your seats'}</b>{selectedSeats.length > 0 && <p className="selected-seat-list">{selectedSeats.map(seat => `${seat.section} Â· ${seat.row}${seat.seat_number}`).join(', ')}</p>}<p>{selected.length ? `Estimated total ${(Number(event.base_price) * selected.length).toLocaleString()} UZS` : 'Select up to 8 seats on the map.'}</p><button className="button primary" type="button" disabled={!selected.length} onClick={continueToPayment}>{selected.length ? 'Continue to demo checkout' : 'Select a seat'} <span>&#8599;</span></button><small aria-live="polite">{selected.length === 8 ? 'Maximum 8 seats selected. Remove a seat to choose another.' : 'Up to 8 seats per demo booking. No real seats are reserved.'}</small></aside></div> : <div className="empty-panel"><span className="empty-star">&#10035;</span><div><b>Seat map coming soon.</b><p>We are getting the cinema ready for this screening.</p></div></div>}
    </section>
  </main>;
}

function AdminDashboard() {
  const [venues, setVenues] = useState([]);
  const [events, setEvents] = useState([]);
  const [seats, setSeats] = useState([]);
  const [selectedEvent, setSelectedEvent] = useState('');
  const [editingEvent, setEditingEvent] = useState(null);
  const [layoutSection, setLayoutSection] = useState('A');
  const [layoutRows, setLayoutRows] = useState(1);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const seatRows = Object.values(seats.reduce((groups, seat) => {
    const key = `${seat.section}-${seat.row}`;
    if (!groups[key]) groups[key] = { section: seat.section, row: seat.row, seats: [] };
    groups[key].seats.push(seat);
    return groups;
  }, {}));
  seatRows.forEach(group => group.seats.sort((a, b) => compareSeatNumbers(a.seat_number, b.seat_number)));
  async function loadCatalog() {
    const [venueResponse, eventResponse] = await Promise.all([api.get('/api/venues/'), api.get('/api/events/')]);
    setVenues(venueResponse.data); setEvents(eventResponse.data);
    setSelectedEvent(current => eventResponse.data.some(item => item.id === current) ? current : eventResponse.data[0]?.id || '');
  }
  useEffect(() => { loadCatalog().catch(() => setError('Could not load the management data. Check your admin access.')); }, []);
  useEffect(() => {
    if (!selectedEvent) { setSeats([]); return; }
    api.get('/api/inventory/seats/', { params: { event_id: selectedEvent } }).then(({ data }) => setSeats(data)).catch(() => setError('Could not load seats for this event.'));
  }, [selectedEvent]);
  async function submitForm(event, endpoint, onSuccess) {
    event.preventDefault(); setError(''); setMessage('');
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form).entries());
    try { await api.post(endpoint, data); form.reset(); await onSuccess(); setMessage('Saved. Your changes are live.'); }
    catch (requestError) { setError(Object.values(requestError.response?.data || {}).flat().join(' ') || 'Could not save that yet. Check the fields and try again.'); }
  }
  async function addVenue(event) { await submitForm(event, '/api/venues/', loadCatalog); }
  async function saveMovie(event) {
    event.preventDefault(); setError(''); setMessage('');
    const form = event.currentTarget;
    const data = new FormData(form);
    const poster = data.get('poster');
    if (!poster?.name) data.delete('poster');
    try {
      if (editingEvent) await api.patch(`/api/events/${editingEvent.id}/`, data);
      else await api.post('/api/events/', data);
      form.reset(); setEditingEvent(null); await loadCatalog();
      setMessage(editingEvent ? 'Movie details updated.' : 'Movie added to the lineup.');
    } catch (requestError) {
      setError(Object.values(requestError.response?.data || {}).flat().join(' ') || 'Could not save this movie. Check the fields and try again.');
    }
  }
  function editMovie(movie) { setEditingEvent(movie); setMessage(''); setError(''); }
  async function addSeat(event) {
    event.preventDefault(); setError(''); setMessage('');
    const form = event.currentTarget;
    const fields = Object.fromEntries(new FormData(form).entries());
    try {
      await api.post('/api/inventory/seats/', { ...fields, event_id: selectedEvent });
      form.reset(); const { data } = await api.get('/api/inventory/seats/', { params: { event_id: selectedEvent } }); setSeats(data); setMessage('Seat added to the map.');
    } catch (requestError) { setError(Object.values(requestError.response?.data || {}).flat().join(' ') || 'Could not add that seat.'); }
  }
  async function generateSeatLayout(event) {
    event.preventDefault(); setError(''); setMessage('');
    try {
      const { data: result } = await api.post('/api/inventory/seats/generate-layout/', {
        event_id: selectedEvent,
        section: layoutSection.trim(),
        rows: Number(layoutRows),
      });
      const { data } = await api.get('/api/inventory/seats/', { params: { event_id: selectedEvent } });
      setSeats(data);
      setMessage(result.created
        ? `Added ${result.created} seats to section ${layoutSection.trim()}. Existing seats were kept.`
        : `Those seats already exist in section ${layoutSection.trim()}; nothing changed.`);
    } catch (requestError) {
      setError(Object.values(requestError.response?.data || {}).flat().join(' ') || 'Could not generate this seat layout.');
    }
  }
  async function updateStatus(eventId, status) {
    setError('');
    try { await api.patch(`/api/events/${eventId}/`, { status }); await loadCatalog(); setMessage('Event status updated.'); }
    catch { setError('Could not update that event.'); }
  }
  async function deleteMovie(movie) {
    if (movie.status !== 'DRAFT') return;
    if (!window.confirm(`Delete the draft â€œ${movie.title}â€ and its seat layout? This cannot be undone.`)) return;
    setError(''); setMessage('');
    try {
      await api.delete(`/api/events/${movie.id}/`);
    } catch (requestError) {
      setError(requestError.response?.data?.detail || 'Could not delete this draft movie.');
      return;
    }
    let seatsRemoved = true;
    try { await api.delete('/api/inventory/seats/for-event/', { params: { event_id: movie.id } }); }
    catch { seatsRemoved = false; }
    try { await loadCatalog(); }
    catch { setError('The draft was deleted, but the catalog could not be refreshed.'); }
    setMessage(seatsRemoved ? `Draft â€œ${movie.title}â€ and its seats were deleted.` : `Draft â€œ${movie.title}â€ was deleted, but its seat layout could not be removed.`);
  }
  async function deleteSeat(id) {
    try { await api.delete(`/api/inventory/seats/${id}/`); setSeats(current => current.filter(seat => seat.id !== id)); }
    catch { setError('Could not remove that seat.'); }
  }

  return <main className="content-page manage-page">
    <p className="eyebrow">THE CONTROL ROOM</p><h1 className="section-title">Set the stage<span>.</span></h1><p className="intro">Create the place, publish the plan, and lay out the seats.</p>
    <Link className="system-map-link" to="/manage/system"><span className="system-map-link-icon" aria-hidden="true">&#9638;</span><span><b>System map</b><small>Trace the gateway, six services, live health and every error path.</small></span><span aria-hidden="true">&rarr;</span></Link>
    {message && <p className="success-message" role="status">âœ“ {message}</p>}{error && <p className="notice" role="alert">{error}</p>}
    <div className="manage-grid">
      <section className="manage-card"><p className="eyebrow">01 / PLACE</p><h2>Add a <span>venue.</span></h2><form className="manage-form" onSubmit={addVenue}><label>Venue name<input name="name" required maxLength="200" /></label><label>Address<input name="address" required maxLength="300" /></label><label>About this place<textarea name="description" rows="3" /></label><button className="button primary" type="submit">Save venue <span>â†—</span></button></form></section>
      <section className="manage-card"><p className="eyebrow">02 / MOVIE DETAILS</p><h2>{editingEvent ? <>Edit the <span>movie.</span></> : <>Add a <span>movie.</span></>}</h2><form className="manage-form" key={editingEvent?.id || 'new-movie'} onSubmit={saveMovie} encType="multipart/form-data"><label>Movie name<input name="title" required maxLength="250" defaultValue={editingEvent?.title || ''} placeholder="e.g. Interstellar" /></label><label>Cinema venue<select name="venue_id" required defaultValue={editingEvent?.venue_id || ''}><option value="" disabled>Select a venue</option>{venues.map(venue => <option value={venue.id} key={venue.id}>{venue.name}</option>)}</select></label><div className="form-pair"><label>Screening date<input type="date" name="event_date" required defaultValue={editingEvent?.event_date || ''} /></label><label>Start time<input type="time" name="start_time" required defaultValue={editingEvent?.start_time?.slice(0, 5) || ''} /></label></div><div className="form-pair"><label>Genre<input name="category" required maxLength="80" placeholder="Drama, sci-fi, thriller" defaultValue={editingEvent?.category || ''} /></label><label>Ticket price (UZS)<input type="number" name="base_price" min="0" step="1000" required defaultValue={editingEvent?.base_price || ''} /></label></div><label>About the movie<textarea name="description" rows="4" required placeholder="Write a short movie descriptionâ€¦" defaultValue={editingEvent?.description || ''} /></label>{editingEvent?.image_url && <div className="poster-current"><img src={editingEvent.image_url} alt="Current movie poster" /><span>Current poster</span></div>}<label>Upload poster<input type="file" name="poster" accept="image/jpeg,image/png,image/webp" /><small>JPG, PNG, or WebP Â· up to 5 MB. Leave empty to keep the current poster.</small></label><label>Visibility<select name="status" defaultValue={editingEvent?.status || 'DRAFT'}><option value="DRAFT">Draft</option><option value="PUBLISHED">Published</option><option value="CANCELLED">Cancelled</option></select></label><div className="form-actions"><button className="button primary" type="submit" disabled={!venues.length}>{editingEvent ? 'Save movie' : 'Add movie'} <span>â†—</span></button>{editingEvent && <button className="button" type="button" onClick={() => setEditingEvent(null)}>Cancel edit</button>}</div>{!venues.length && <small>Add a cinema venue first.</small>}</form></section>
      <section className="manage-card manage-seats"><p className="eyebrow">03 / THE ROOM</p><h2>Lay out the <span>seats.</span></h2>{events.length ? <><label className="event-picker">Choose movie<select value={selectedEvent} onChange={event => setSelectedEvent(event.target.value)}>{events.map(item => <option value={item.id} key={item.id}>{item.title} Â· {item.status.toLowerCase()}</option>)}</select></label><div className="seat-layout-builder"><p className="eyebrow">BUILD BY ROW</p><p className="empty-note">Choose a section and row count. Each row gets 10 seats with unique numbers across the section: row 1 is 1â€“10, row 2 is 11â€“20, up to 60 seats.</p><form className="layout-form" onSubmit={generateSeatLayout}><label>Section category<input name="layout-section" value={layoutSection} onChange={event => setLayoutSection(event.target.value)} maxLength="80" required placeholder="A" /></label><label>Rows (1â€“6)<input name="rows" type="number" min="1" max="6" value={layoutRows} onChange={event => setLayoutRows(Math.max(1, Math.min(6, Number(event.target.value) || 1)))} required /></label><div className="layout-preview"><b>{layoutRows * 10} seats</b><span>Section {layoutSection.trim() || 'â€”'} Â· Seat numbers 1â€“{layoutRows * 10} across rows 1â€“{layoutRows}</span></div><button className="button primary" type="submit" disabled={!selectedEvent || !layoutSection.trim()}>Generate section <span>â†—</span></button></form></div><details className="manual-seat-editor"><summary>Add individual seat</summary><form className="seat-form" onSubmit={addSeat}><label>Section<input name="section" placeholder="A" required /></label><label>Row<input name="row" placeholder="1" required /></label><label>Seat number<input name="seat_number" placeholder="1" required /></label><button className="button primary" type="submit">Add seat</button></form></details>{seats.length ? <div className="admin-seat-list">{seatRows.map(group => <div className="admin-seat-row-group" key={`${group.section}-${group.row}`}><b>Section {group.section} Â· Row {group.row} Â· {group.seats.length} seats</b><div className="admin-seat-row-items">{group.seats.map(seat => <button type="button" key={seat.id} onClick={() => deleteSeat(seat.id)} aria-label={`Remove seat ${seat.seat_number} from section ${seat.section}, row ${seat.row}`} title={`Remove seat ${seat.seat_number}`}>{seat.seat_number}</button>)}</div></div>)}</div> : <p className="empty-note">No seats on this map yet.</p>}</> : <p className="empty-note">Create a movie first, then add seats here.</p>}</section>
    </div>
    <section className="manage-event-list"><div className="section-heading"><div><p className="eyebrow">YOUR LINEUP</p><h2>Movie <span>catalog.</span></h2></div><span>{events.length} total</span></div>{events.length ? events.map(event => <div className="manage-event-row" key={event.id}><div><b>{event.title}</b><span>{event.category || 'Movie'} Â· {event.venue_name} Â· {new Date(`${event.event_date}T00:00:00`).toLocaleDateString()}</span></div><div className="manage-event-actions"><button type="button" onClick={() => editMovie(event)}>Edit movie</button><select value={event.status} onChange={e => updateStatus(event.id, e.target.value)} aria-label={`Status for ${event.title}`}><option value="DRAFT">Draft</option><option value="PUBLISHED">Published</option><option value="CANCELLED">Cancelled</option></select>{event.status === 'DRAFT' && <button className="danger-action" type="button" onClick={() => deleteMovie(event)}>Delete draft</button>}</div></div>) : <div className="empty-note">Your movies will appear here.</div>}</section>
  </main>;
}

const SYSTEM_SERVICES = [
  { id: 'identity', name: 'Identity service', prefix: '/api/auth/', db: 'identity_db', probe: '/api/auth/ready/', phase: 'LIVE', note: 'Registration, login, refresh, logout, profile and roles.' },
  { id: 'event', name: 'Event service', prefix: '/api/events/ · /api/venues/ · /api/movies/', db: 'event_db', probe: '/api/events/ready/', phase: 'LIVE', note: 'Screening and venue catalog, OMDb proxy, posters served at /media/.' },
  { id: 'inventory', name: 'Inventory service', prefix: '/api/inventory/', db: 'inventory_db', probe: '/api/inventory/ready/', phase: 'LIVE', note: 'Seat rows, unique seat numbers per section, layout generation.' },
  { id: 'booking', name: 'Booking service', prefix: '/api/bookings/', db: 'booking_db', probe: '/api/bookings/ready/', phase: 'SCAFFOLD', note: 'Reserved for the booking lifecycle and Saga. Endpoints return a Phase 0 scaffold.' },
  { id: 'payment', name: 'Payment service', prefix: '/api/payments/', db: 'payment_db', probe: '/api/payments/ready/', phase: 'SCAFFOLD', note: 'Reserved for payments and refunds. Nothing is charged; checkout is a browser demo.' },
  { id: 'ticket', name: 'Ticket service', prefix: '/api/tickets/', db: 'ticket_db', probe: '/api/tickets/ready/', phase: 'SCAFFOLD', note: 'Reserved for ticket issue and validation. Demo tickets live in localStorage.' },
];
const SYSTEM_PROBES = [{ id: 'gateway', probe: '/health/' }, ...SYSTEM_SERVICES.map(({ id, probe }) => ({ id, probe }))];

const SYSTEM_FLOWS = [
  {
    id: 'catalog',
    label: 'Browse the catalog',
    summary: 'The browser never talks to OMDb directly. The Event service owns the curated list, the OMDb key, and the cache.',
    failure: 'A gateway that is still booting returns 502 before the request reaches a service. A missing OMDb key returns 503 and an OMDb outage returns 502; both appear as the catalog error panel instead of a blank page.',
    steps: [
      { layer: 'client', actor: 'Browser', title: 'Home mounts and asks for the showcase', code: 'GET /api/movies/featured/', detail: 'The hero carousel and the /events demo list both need movie metadata. Featured movies and event screenings start together so one slow call cannot hold the layout.' },
      { layer: 'client', actor: 'Axios', title: 'The request is prepared once', detail: 'The request interceptor adds a Bearer access token when a session exists. In development the response interceptor logs method, URL, status, headers and body after redacting secrets.' },
      { layer: 'edge', actor: 'Nginx gateway', title: 'One public API, path preserved', code: '/api/movies/ → event-service:8000', detail: 'The gateway adds X-Request-ID, exposes it through CORS, answers preflight with 204, and applies the 20 requests/second per-IP limit before a service is touched.' },
      { layer: 'service', actor: 'Event service', title: 'Cache before network', code: 'omdb:featured:v1', detail: 'The six-hour cache is checked first. On a miss the process takes a lock and checks again, so duplicate mounts cannot start two OMDb batches.' },
      { layer: 'external', actor: 'OMDb', title: 'Five workers, twenty curated IDs', detail: 'Each title is fetched with a short plot and an 8 second timeout. A title that fails is skipped; if every title fails the API raises 502 omdb_upstream_error.' },
      { layer: 'data', actor: 'Cache', title: 'JSON is cached, not the catalog', detail: 'The normalized featured list is cached for six hours and per-title lookups for fifteen minutes. Poster URLs are OMDb URLs; posters uploaded by an admin live on the persistent media volume.' },
      { layer: 'client', actor: 'React', title: 'The response becomes the showcase', code: 'results[] · total_results', detail: 'results drives the poster carousel and demo screenings. The response request id can be matched with gateway and service logs if something looks wrong.' },
    ],
  },
  {
    id: 'seats',
    label: 'Open a seat map',
    summary: 'The seat map is a read from the Inventory database. Demo screenings add a browser-only overlay on top of it.',
    failure: 'A missing event_id returns 400 with a JSON field error. An unknown or removed event returns an empty list, which is a valid empty map, not an error. A network failure shows the page-level empty state and logs NO RESPONSE in development.',
    steps: [
      { layer: 'client', actor: 'Router', title: 'Open a screening', code: '/events/:eventId', detail: 'A demo screening carries OMDb metadata and an id beginning with demo-. A real screening uses the event UUID returned by /api/events/.' },
      { layer: 'client', actor: 'Axios', title: 'Two reads in parallel', code: 'GET /api/events/{id}/ · GET /api/inventory/seats/?event_id=…', detail: 'The event hero and the seat list resolve together so the page can render the movie and the room without a second round trip.' },
      { layer: 'edge', actor: 'Nginx gateway', title: 'Inventory owns its prefix', code: '/api/inventory/ → inventory-service:8000', detail: 'The gateway only routes the path and forwards headers. It does not read the payload or decide who may write.' },
      { layer: 'service', actor: 'Inventory service', title: 'Validate, then query owned rows', detail: 'event_id is required for a list request and returns 400 when absent. Seats are filtered from inventory_db; the service never calls the Event service or database.' },
      { layer: 'data', actor: 'PostgreSQL', title: 'Constraints protect the room', code: 'UNIQUE (event_id, section, seat_number)', detail: 'Two rows can never own the same seat number in a section. Admin layout generation bulk-creates ten seats per row and keeps existing seats intact.' },
      { layer: 'client', actor: 'Demo overlay', title: 'Local reservations stay local', code: 'demo_reserved_seats', detail: 'For demo screenings the browser marks locally reserved seats as taken. No hold and no reservation is posted anywhere.' },
      { layer: 'client', actor: 'React', title: 'An empty room is a valid answer', detail: 'A real event without seats returns [] and the page shows "Seat map coming soon" instead of inventing seats.' },
    ],
  },
  {
    id: 'checkout',
    label: 'Demo checkout',
    summary: 'Today checkout is a browser demo: no hold, no payment intent, no issued ticket. This is the biggest known gap before launch.',
    failure: 'The flow is labelled demo at every step. The real blocker is the scaffold backend: returning 200 for unimplemented booking, payment and ticket endpoints hides that the purchase flow does not exist yet.',
    steps: [
      { layer: 'client', actor: 'Seat picker', title: 'Selection is validated twice', detail: 'Continue stays disabled unless every chosen seat still reads AVAILABLE. A demo booking is capped at eight seats.' },
      { layer: 'client', actor: 'sessionStorage', title: 'The order never leaves the tab', code: 'pending_checkout', detail: 'The chosen movie and seats are stored in the tab, so refreshing /payment keeps the order without a server record.' },
      { layer: 'client', actor: 'Payment page', title: 'A demo card, no card form', detail: 'The page renders a non-interactive 4242 card preview and states that no card data is requested. The total is ticket price multiplied by seats in UZS.' },
      { layer: 'client', actor: 'localStorage', title: 'Confirm writes a demo ticket', code: 'demo_bookings · demo_reserved_seats', detail: 'Availability is checked again, then the booking is written locally and the success page shows a DEMO_PAID ticket with a generated CL- code.' },
      { layer: 'service', actor: 'Booking · Payment · Ticket', title: 'The services do nothing yet', code: 'GET /api/bookings/ → { "status": "scaffold" }', detail: 'All three still answer with HTTP 200 and a Phase 0 scaffold body. No seat is held, no money moves and no ticket row is created.' },
      { layer: 'client', actor: 'Account page', title: 'History is per browser', detail: '/account lists demo bookings from localStorage. Clearing site data or changing browser loses the ticket, and the same demo seat can be sold again.' },
    ],
  },
  {
    id: 'publish',
    label: 'Publish a movie',
    summary: 'An admin write travels through the same gateway, but authorization is enforced inside the Event service, not at the edge.',
    failure: 'DRF field errors arrive as a 400 object and the dashboard flattens them into one message. An expired access token triggers one refresh and one retry before the page asks for a new sign-in.',
    steps: [
      { layer: 'client', actor: 'Route guard', title: 'Only an admin reaches the control room', code: 'profile.role === "ADMIN"', detail: '/manage requires a signed-in profile whose JWT role is ADMIN. The role is added to the token by Identity at login, not by the browser.' },
      { layer: 'client', actor: 'Admin form', title: 'Multipart write', code: 'POST /api/events/', detail: 'Movie fields plus an optional poster are sent as multipart/form-data. The gateway rejects bodies larger than 6 MB.' },
      { layer: 'edge', actor: 'Nginx gateway', title: 'Bearer token forwarded untouched', detail: 'The gateway keeps the public path and forwards Authorization and X-Request-ID. It is routing infrastructure, not an authorization boundary.' },
      { layer: 'service', actor: 'Event service', title: 'Permission is enforced in code', code: 'IsServiceAdmin', detail: 'AdminWriteViewSet applies the admin permission to every non-GET method: 401 without a valid token, 403 when the role is not ADMIN.' },
      { layer: 'service', actor: 'DRF serializer', title: 'Validation and the 201', detail: 'Required fields, date/time and price are validated. The poster is written to the event_media volume and exposed as image_url through /media/.' },
      { layer: 'data', actor: 'PostgreSQL', title: 'Visibility and deletion rules', detail: 'Public reads only see PUBLISHED rows while admins see every status. Deleting an event that is not a DRAFT returns 409.' },
      { layer: 'client', actor: 'Dashboard', title: 'Reload the catalog, then build seats', detail: 'loadCatalog() reloads venues and events so the new movie appears immediately; the seat builder can then generate rows for it.' },
    ],
  },
  {
    id: 'session',
    label: 'Sign in & recover',
    summary: 'Short-lived access tokens are validated independently by each service. One refresh attempt keeps a session alive without a retry loop.',
    failure: 'Login, register, refresh and logout are excluded from the retry path to avoid loops. A blacklisted refresh token fails the replay and ends the session instead of spinning.',
    steps: [
      { layer: 'client', actor: 'Sign-in form', title: 'Credentials go to Identity', code: 'POST /api/auth/login/', detail: 'Registration uses the same service and requires a password of at least ten characters. No other service sees the password.' },
      { layer: 'service', actor: 'Identity service', title: 'Two signed tokens', code: 'access + refresh', detail: 'SimpleJWT signs both tokens with the shared JWT_SIGNING_KEY. The access token carries the user role as a claim so other services can validate it without calling Identity.' },
      { layer: 'client', actor: 'Axios', title: 'Attach the token to every call', detail: 'Tokens are kept in localStorage and the request interceptor adds the access token to each API call, including admin writes.' },
      { layer: 'service', actor: 'Protected view', title: 'Reject a stale token', code: '401 · WWW-Authenticate: Bearer', detail: 'A missing or expired token is rejected by the service that owns the resource. Permissions are checked again there, never at the gateway.' },
      { layer: 'client', actor: 'Axios interceptor', title: 'Refresh once, replay once', code: 'POST /api/auth/refresh/', detail: 'A single in-flight refresh is shared between waiting requests. Stored tokens are updated and each original request is retried exactly once.' },
      { layer: 'client', actor: 'App', title: 'When refresh cannot save the session', code: 'clearTokens() · auth:expired', detail: 'Stored tokens are cleared, the auth:expired event is dispatched, and profile-dependent routes fall back to the sign-in form.' },
    ],
  },
];

const ERROR_PATHS = [
  { status: '400', source: 'DRF serializer, missing seat event_id, invalid IMDb ID', ui: 'Admin forms flatten field errors into one line; movie detail shows the API message.', recovery: 'Correct the input and retry.' },
  { status: '401', source: 'Any protected view without a valid access token', ui: 'One silent refresh and retry; if that fails the session is cleared and sign-in appears.', recovery: 'Sign in again.' },
  { status: '403', source: 'IsServiceAdmin on a write from a non-admin account', ui: 'The dashboard reports an admin-access problem; no retry is attempted.', recovery: 'Grant ADMIN, then sign in again for a fresh role claim.' },
  { status: '404', source: 'Unknown route, or OMDb not-found on a valid IMDb ID', ui: 'A specific not-found panel or empty state.', recovery: 'Choose another movie or route.' },
  { status: '409', source: 'Deleting an event whose status is not DRAFT', ui: 'The dashboard shows the API detail message.', recovery: 'Move it to draft first.' },
  { status: '429', source: 'Nginx rate limit: 20 req/s per IP, burst 40', ui: 'Rejected before any service runs; the browser receives a plain 429 response.', recovery: 'Wait or reduce request bursts.' },
  { status: '502', source: 'OMDb failure, or the gateway reaching a service that is still starting', ui: 'Catalog error panel; the gateway records the failed request id.', recovery: 'Retry, then check OMDb status and service readiness.' },
  { status: '503', source: 'OMDb key missing, or a /ready/ probe that cannot reach its database', ui: 'A configuration message, or not-ready JSON in the probe.', recovery: 'Set OMDB_API_KEY; check PostgreSQL.' },
  { status: 'No response', source: 'Network drop, CORS block, timeout, aborted request', ui: 'Development console logs NO RESPONSE with the error code; the page shows a load failure.', recovery: 'Check VITE_API_BASE_URL and the gateway port.' },
  { status: '204', source: 'Gateway answering a CORS OPTIONS preflight', ui: 'Empty body with CORS headers; the real request follows.', recovery: 'None - this is success.' },
];

const SYSTEM_PHASES = [
  { tag: 'LIVE', title: 'Implemented end to end', items: ['Identity registration, login, refresh, logout, profile and roles', 'Event and venue catalog, poster uploads, OMDb proxy', 'Inventory seat reads, writes and layout generation'] },
  { tag: 'DEMO', title: 'Runs only in this browser', items: ['Seat selection with the eight-seat cap', 'Demo card checkout and DEMO_PAID tickets', 'Reserved demo seats in localStorage'] },
  { tag: 'SCAFFOLD', title: 'Endpoints answer, nothing happens', items: ['Booking service returns status: scaffold', 'Payment service takes no money', 'Ticket service issues no ticket'] },
  { tag: 'RESERVED', title: 'Provisioned but not wired', items: ['RabbitMQ events, consumers and DLQ', 'Redis cache and coordination', 'Seat holds, sagas, gateway retry and readiness gating'] },
];

function healthState(check) { return check?.state || 'idle'; }
function healthLabel(check) {
  if (!check || check.state === 'idle') return 'Not checked';
  if (check.state === 'checking') return 'Checking…';
  if (check.state === 'ok') return `${check.ms} ms`;
  return check.detail || 'Failed';
}

function AdminSystemMap() {
  const [activeFlow, setActiveFlow] = useState('catalog');
  const [checks, setChecks] = useState({});
  const [runToken, setRunToken] = useState(0);
  const [checkedAt, setCheckedAt] = useState('');
  const [requestId, setRequestId] = useState('');

  useEffect(() => {
    let active = true;
    const controllers = [];
    async function probe(target) {
      const controller = new AbortController();
      controllers.push(controller);
      const timer = window.setTimeout(() => controller.abort(), 6000);
      const started = performance.now();
      try {
        const response = await api.get(target.probe, { signal: controller.signal, timeout: 6000 });
        if (!active) return;
        const id = response.headers?.['x-request-id'];
        if (id) setRequestId(id);
        setChecks(current => ({ ...current, [target.id]: { state: 'ok', ms: Math.round(performance.now() - started), detail: response.data?.status === 'ready' ? 'DB ready' : 'Responding' } }));
      } catch (error) {
        if (!active) return;
        const status = error.response?.status;
        setChecks(current => ({ ...current, [target.id]: { state: 'error', ms: Math.round(performance.now() - started), detail: status ? `HTTP ${status}` : 'No response' } }));
      } finally {
        window.clearTimeout(timer);
      }
    }
    setChecks(Object.fromEntries(SYSTEM_PROBES.map(target => [target.id, { state: 'checking' }])));
    setCheckedAt('');
    setRequestId('');
    Promise.all(SYSTEM_PROBES.map(probe)).then(() => { if (active) setCheckedAt(new Date().toLocaleTimeString()); });
    return () => { active = false; controllers.forEach(controller => controller.abort()); };
  }, [runToken]);

  const flow = SYSTEM_FLOWS.find(item => item.id === activeFlow) || SYSTEM_FLOWS[0];
  const states = SYSTEM_PROBES.map(target => healthState(checks[target.id]));
  const okCount = states.filter(state => state === 'ok').length;
  const checking = states.includes('checking');
  const overall = !checkedAt ? 'checking' : okCount === SYSTEM_PROBES.length ? 'ok' : 'error';

  return <main className="content-page system-page">
    <Link className="back-link" to="/manage">&larr; Control room</Link>
    <p className="eyebrow">SYSTEM MAP</p>
    <h1 className="section-title">How CinemaLife <span>runs.</span></h1>
    <p className="intro">One React app, one gateway, six Django services and six databases. Follow a real request from a click to PostgreSQL, then see where each failure is caught.</p>

    <div className="system-toolbar" aria-live="polite">
      <span className={`health-dot is-${overall}`} aria-hidden="true" />
      <b>{checkedAt ? `${okCount} of ${SYSTEM_PROBES.length} ready` : 'Checking services'}</b>
      <span className="system-toolbar-note">{checkedAt ? `Last probe ${checkedAt} · read-only checks through the gateway` : 'Probing health and database readiness without changing data'}</span>
      {requestId && <span className="system-toolbar-id">X-Request-ID <code>{requestId.slice(0, 12)}</code></span>}
      <button className="button" type="button" onClick={() => setRunToken(token => token + 1)} disabled={checking}>{checking ? 'Checking…' : 'Run live checks'}</button>
    </div>

    <section className="system-arch" aria-label="Architecture diagram">
      <p className="arch-legend">LIVE = implemented · DEMO = browser-only · SCAFFOLD = placeholder endpoint · RESERVED = provisioned but not wired</p>

      <div className="arch-layer-label">01 / CLIENT</div>
      <div className="arch-node arch-node-client">
        <div>
          <b className="arch-node-title">React single-page app</b>
          <span className="arch-node-sub">React 18 · Vite · React Router 7 · Axios</span>
        </div>
        <div className="arch-chips"><span className="arch-chip">Route guards</span><span className="arch-chip">Auth interceptor</span><span className="arch-chip">401 &rarr; refresh &rarr; retry</span><span className="arch-chip">localStorage demo tickets</span></div>
      </div>

      <div className="arch-link"><span>HTTPS · JSON · Bearer access token</span></div>

      <div className="arch-layer-label">02 / EDGE</div>
      <div className={`arch-node arch-node-edge is-${healthState(checks.gateway)}`}>
        <div>
          <b className="arch-node-title"><span className={`health-dot is-${healthState(checks.gateway)}`} aria-hidden="true" /> Nginx API gateway</b>
          <span className="arch-node-sub">localhost:8000 · {healthLabel(checks.gateway)}</span>
        </div>
        <div className="arch-chips"><span className="arch-chip">Path routing</span><span className="arch-chip">CORS · OPTIONS 204</span><span className="arch-chip">20 req/s · burst 40</span><span className="arch-chip">X-Request-ID</span><span className="arch-chip">/media/ proxy</span><span className="arch-chip">6 MB body limit</span></div>
      </div>

      <div className="arch-link"><span>7 route prefixes · authorization happens inside each service</span></div>

      <div className="arch-layer-label">03 / SERVICES &amp; OWNED DATA</div>
      <div className="arch-services">
        {SYSTEM_SERVICES.map(service => {
          const check = checks[service.id];
          const state = healthState(check);
          return <article className={`arch-service is-${state}`} key={service.id}>
            <div className="arch-service-head"><span className={`health-dot is-${state}`} aria-hidden="true" /><b>{service.name}</b><span className={`arch-phase phase-${service.phase.toLowerCase()}`}>{service.phase}</span></div>
            <code className="arch-service-prefix">{service.prefix}</code>
            <p className="arch-service-own"><span className="arch-db">{service.db}</span><span>owned by this service</span></p>
            <p className="arch-service-meta">{service.note}</p>
            <div className="arch-service-health"><span>DB readiness</span><span>{healthLabel(check)}</span></div>
          </article>;
        })}
      </div>

      <div className="arch-layer-label arch-layer-label-spaced">04 / DATA, EXTERNAL &amp; ASYNC</div>
      <div className="arch-bus">
        <article className="arch-fact"><b>PostgreSQL</b><span>One server locally, six databases and six roles. A service reaches only its own database; cross-service foreign keys are forbidden, so IDs stay opaque UUIDs.</span><span className="arch-phase phase-data">DATA</span></article>
        <article className="arch-fact"><b>RabbitMQ</b><span>Planned event bus with a versioned, at-least-once envelope. No producer or consumer is wired yet, so nothing is published today.</span><span className="arch-phase phase-reserved">RESERVED</span></article>
        <article className="arch-fact"><b>Redis</b><span>Provisioned for cache and temporary coordination. Service code does not connect to it yet; OMDb caching uses Django's per-process cache.</span><span className="arch-phase phase-reserved">RESERVED</span></article>
        <article className="arch-fact"><b>OMDb</b><span>External HTTPS catalog reached only by the Event service. The API key never reaches the browser; timeout is 8 seconds.</span><span className="arch-phase phase-external">EXTERNAL</span></article>
      </div>
    </section>

    <section className="system-flow">
      <div className="section-heading">
        <div><p className="eyebrow">REQUEST WALKTHROUGHS</p><h2>Follow one <span>request.</span></h2></div>
        <span className="system-heading-note">Click a flow to change the path</span>
      </div>
      <div className="flow-tabs" role="tablist" aria-label="Request walkthroughs">
        {SYSTEM_FLOWS.map(item => <button key={item.id} type="button" role="tab" id={`flow-tab-${item.id}`} aria-selected={item.id === flow.id} aria-controls="flow-panel" className={item.id === flow.id ? 'is-active' : ''} onClick={() => setActiveFlow(item.id)}>{item.label}</button>)}
      </div>
      <div className="flow-panel" id="flow-panel" role="tabpanel" aria-labelledby={`flow-tab-${flow.id}`}>
        <p className="flow-summary">{flow.summary}</p>
        <ol className="flow-steps">
          {flow.steps.map((step, index) => <li className={`flow-step layer-${step.layer}`} key={`${flow.id}-${index}`}>
            <span className="flow-index">{String(index + 1).padStart(2, '0')}</span>
            <div className="flow-step-body">
              <div className="flow-step-head"><span className="flow-actor">{step.actor}</span>{step.code && <code>{step.code}</code>}</div>
              <b>{step.title}</b>
              <p>{step.detail}</p>
            </div>
          </li>)}
        </ol>
        <p className="flow-failure"><b>If something breaks:</b> {flow.failure}</p>
      </div>
    </section>

    <section className="system-errors">
      <p className="eyebrow">ERROR HANDLING</p>
      <h2>Failures are caught in <span>four places.</span></h2>
      <p className="intro system-lede">No layer trusts the one above it: the browser validates early, the gateway limits traffic, each service checks identity and permissions, and the database keeps the final constraint.</p>
      <div className="error-layers">
        <article className="error-layer"><span>01 / CLIENT</span><b>Prevent &amp; explain</b><p>Disable impossible actions, re-check seat availability before confirming, and turn every API failure into readable copy.</p></article>
        <article className="error-layer"><span>02 / EDGE</span><b>Absorb &amp; label</b><p>CORS preflight, six-megabyte body cap, per-IP rate limiting, request ids, and upstream failures. No business logic.</p></article>
        <article className="error-layer"><span>03 / SERVICE</span><b>Authorize &amp; validate</b><p>JWT verification, role permissions, serializer validation and explicit status codes. The gateway is not trusted for access control.</p></article>
        <article className="error-layer"><span>04 / DATA</span><b>Constrain &amp; timeout</b><p>UUID ownership, unique seats, database readiness probes, and external calls with a hard timeout. Constraints survive application bugs.</p></article>
      </div>
      <div className="system-table-wrap">
        <table className="system-table">
          <caption>HTTP status &rarr; who raises it &rarr; what the user sees</caption>
          <thead><tr><th scope="col">Status</th><th scope="col">Raised by</th><th scope="col">Browser / UI behaviour</th><th scope="col">Recovery</th></tr></thead>
          <tbody>{ERROR_PATHS.map(row => <tr key={row.status}><td><span className="status-code">{row.status}</span></td><td>{row.source}</td><td>{row.ui}</td><td>{row.recovery}</td></tr>)}</tbody>
        </table>
      </div>
      <div className="auth-recovery">
        <span className="code-pill is-error">401</span><i>&rarr;</i><span className="code-pill">refresh once</span><i>&rarr;</i><span className="code-pill">retry original</span><i>&rarr;</i><span className="code-pill is-error">refresh fails: clearTokens() + auth:expired</span>
        <p>Concurrent 401s share one refresh request. Login, register, refresh and logout are excluded from the retry path to prevent loops.</p>
      </div>
      <div className="trace-note">
        <b>One id follows the whole trip.</b>
        <p>The gateway stamps <code>X-Request-ID</code>, exposes it through CORS and writes it to the access log. Services log the same id for OMDb cache hits and misses. In development Axios prints status, headers and body; production never prints payloads.</p>
      </div>
    </section>

    <section className="system-phase-section">
      <p className="eyebrow">HONEST STATUS</p>
      <h2>What is real <span>today.</span></h2>
      <p className="intro system-lede">The map above is the design. This is the implemented truth behind it, so nobody mistakes a demo ticket for a reservation.</p>
      <div className="system-phases">
        {SYSTEM_PHASES.map(phase => <article className="system-phase-card" key={phase.tag}>
          <span className={`arch-phase phase-${phase.tag.toLowerCase()}`}>{phase.tag}</span>
          <h3>{phase.title}</h3>
          <ul>{phase.items.map(item => <li key={item}>{item}</li>)}</ul>
        </article>)}
      </div>
    </section>
  </main>;
}

function AuthPage({ register = false, onLogin }) {
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const requestedNext = new URLSearchParams(location.search).get('next');
  const nextPath = requestedNext && requestedNext.startsWith('/') && !requestedNext.startsWith('//') ? requestedNext : '/account';
  async function submit(event) {
    event.preventDefault(); setError(''); setBusy(true);
    const data = Object.fromEntries(new FormData(event.currentTarget).entries());
    try {
      if (register) await api.post('/api/auth/register/', data);
      const { data: tokens } = await api.post('/api/auth/login/', { username: data.username, password: data.password });
      saveTokens(tokens); onLogin(); navigate(nextPath);
    } catch (requestError) {
      const response = requestError.response?.data;
      setError(response?.detail || Object.values(response || {}).flat().join(' ') || (register ? 'Please check your details and try again.' : 'We could not sign you in with those details.'));
    } finally { setBusy(false); }
  }
  return <main className="auth-page"><div className="auth-side-note"><span className="brand-mark">C</span><p>Great nights don't<br />happen by accident.</p><span>LET'S MAKE ONE</span></div><div className="auth-panel"><Link className="back-link" to="/">&larr; Home</Link><p className="eyebrow">{register ? 'JOIN THE LIST' : 'GOOD TO SEE YOU AGAIN'}</p><h1 className="section-title">{register ? <>Your next night<br /><span>starts here.</span></> : <>Welcome<br /><span>back.</span></>}</h1><p className="auth-lede">{register ? 'Create an account before checkout to keep your bookings and tickets in one place.' : 'Sign in to view your profile and manage your tickets.'}</p><form className="auth-form" onSubmit={submit}>{register && <><label>First name<input name="first_name" autoComplete="given-name" required /></label><label>Last name<input name="last_name" autoComplete="family-name" required /></label><label>Email<input name="email" type="email" autoComplete="email" required /></label></>}<label>Username<input name="username" autoComplete="username" required /></label><label>Password<input name="password" type="password" minLength={register ? 10 : undefined} autoComplete={register ? 'new-password' : 'current-password'} required /></label>{error && <p className="form-error" role="alert">{error}</p>}<button className="button primary" type="submit" disabled={busy}>{busy ? 'One moment...' : register ? 'Create account' : 'Sign in'} <span>&#8599;</span></button></form><p className="auth-switch">{register ? 'Already have an account?' : 'New to CinemaLife?'} <Link to={`${register ? '/login' : '/register'}${location.search}`}>{register ? 'Sign in' : 'Create an account'}</Link></p></div></main>;
}

function PaymentPage({ profile }) {
  const navigate = useNavigate();
  const [checkout] = useState(() => {
    try { return JSON.parse(sessionStorage.getItem('pending_checkout') || 'null'); } catch { return null; }
  });
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const movie = checkout?.movie || null;
  const checkoutSeats = checkout?.seats || (movie ? demoSeatsFor(movie.id) : []);
  const selectedSeats = checkoutSeats.filter(seat => checkout?.seatIds?.includes(seat.id));
  const unavailable = !checkout?.seatIds?.length || selectedSeats.length !== checkout.seatIds.length || selectedSeats.some(seat => seat.status !== 'AVAILABLE' || isDemoSeatReserved(movie?.id, seat));
  function completeDemoPayment() {
    if (!movie || unavailable) return;
    setError(''); setBusy(true);
    const freshSeats = checkoutSeats.filter(seat => checkout.seatIds.includes(seat.id));
    if (freshSeats.length !== checkout.seatIds.length || freshSeats.some(seat => seat.status !== 'AVAILABLE' || isDemoSeatReserved(movie.id, seat))) {
      setError('One or more selected seats are no longer available. Please choose seats again.'); setBusy(false); return;
    }
    const booking = saveDemoBooking(movie, freshSeats, profile || { username: 'guest', email: 'Demo guest' });
    sessionStorage.removeItem('pending_checkout');
    navigate(`/payment/success/${booking.code}`);
  }
  if (!movie || unavailable) return <main className="content-page checkout-page"><p className="eyebrow">DEMO CHECKOUT</p><h1 className="section-title">No seats <span>to confirm.</span></h1><p className="intro">Choose a movie and available seats before starting a demo booking.</p><Link className="button primary" to="/events">Browse movies <span>&#8599;</span></Link></main>;
  const total = Number(movie.base_price) * selectedSeats.length;
  return <main className="content-page checkout-page"><Link className="back-link" to={`/events/${movie.id}`}>&larr; Back to seat selection</Link><div className="page-intro"><div><p className="eyebrow">DEMO CHECKOUT</p><h1 className="section-title">Review your <span>order.</span></h1><p className="intro">Check your screening and seats, then confirm your sample ticket.</p></div></div>
    {error && <p className="notice" role="alert">{error}</p>}
    <div className="checkout-layout"><section className="checkout-card checkout-action-card"><p className="eyebrow">DEMO PAYMENT</p><div className="demo-payment-banner"><span className="demo-payment-icon">âœ“</span><div><b>Demo card Â·Â·Â·Â· 4242</b><small>Simulated payment preview. No card data is requested or sent.</small></div><span className="payment-tag">NO CHARGE</span></div><div className="demo-card-preview"><span>CINEMALIFE DEMO</span><b>â€¢â€¢â€¢â€¢ &nbsp;â€¢â€¢â€¢â€¢ &nbsp;â€¢â€¢â€¢â€¢ &nbsp;4242</b><div><span>DEMO CARDHOLDER</span><span>12/30</span></div></div><div className="checkout-notice"><b>Demo payment only</b><p>Paying creates a sample ticket in this browser and marks its demo payment approved. It does not reserve a real cinema seat or charge a card.</p></div><button className="button primary checkout-submit" type="button" disabled={busy} onClick={completeDemoPayment}>{busy ? 'Processing demo paymentâ€¦' : `Pay ${total.toLocaleString()} UZS (Demo)`} <span>&#8599;</span></button><p className="checkout-reassurance">No payment is taken. You can complete this demo without signing in.</p></section>
      <aside className="checkout-card order-summary"><p className="eyebrow">YOUR ORDER</p><h2>{movie.title}</h2><p>{formatDate(movie.event_date, movie.start_time)}</p><p>{movie.venue_name}{movie.hall ? ` Â· ${movie.hall}` : ''}</p><div className="summary-line"><span>Seats ({selectedSeats.length})</span><b>{selectedSeats.map(seat => `${seat.section} Â· ${seat.row}${seat.seat_number}`).join(', ')}</b></div><div className="summary-line"><span>{selectedSeats.length} Ã— {Number(movie.base_price).toLocaleString()} UZS</span><b>{total.toLocaleString()} UZS</b></div><div className="summary-line"><span>Booking fee</span><b>0 UZS</b></div><div className="summary-total"><span>Demo total</span><b>{total.toLocaleString()} UZS</b></div>{profile?.email && <p className="checkout-contact">Booking for <b>{profile.email}</b></p>}</aside>
    </div>
  </main>;
}

function PaymentSuccessPage({ profile }) {
  const { bookingCode } = useParams();
  const booking = JSON.parse(localStorage.getItem('demo_bookings') || '[]').find(item => item.code === bookingCode && (profile ? item.username === profile.username : item.username === 'guest'));
  if (!booking) return <main className="content-page"><div className="empty-panel"><b>That booking could not be found in this browser.</b><Link className="text-link" to="/events">Browse movies &rarr;</Link></div></main>;
  return <main className="content-page payment-success"><div className="success-mark">&#10003;</div><p className="eyebrow">DEMO PAYMENT APPROVED</p><h1 className="section-title">You're going <span>to the movies.</span></h1><p className="intro">Your demo booking is saved in this browser. No payment was taken.</p><div className="ticket-card"><div className="ticket-card-copy"><p className="event-date">{formatDate(booking.event_date, booking.start_time)}</p><b>{booking.title}</b><span>{booking.venue_name}</span><span>Seats {booking.seats.join(', ')} Â· {Number(booking.total).toLocaleString()} UZS</span><small>BOOKING CODE Â· {booking.code}</small></div></div><div className="actions">{profile && <Link className="button primary" to="/account">View my tickets <span>&#8599;</span></Link>}<Link className="text-link" to="/events">Browse more movies</Link></div></main>;
}

function AccountPage({ profile, onLogout }) {
  const bookings = JSON.parse(localStorage.getItem('demo_bookings') || '[]').filter(ticket => ticket.username === profile?.username);
  if (!profile) return <main className="content-page"><div className="loading-grid" aria-label="Loading account"><i /></div></main>;
  return <main className="content-page account-page"><p className="eyebrow">YOUR CINEMALIFE</p><h1 className="section-title">Good to have<br /><span>you here.</span></h1><p className="demo-note">Demo tickets are saved only in this browser. Payments and real seat reservations are not connected.</p><div className="account-card"><div className="account-avatar">{(profile.first_name || profile.username).slice(0, 1).toUpperCase()}</div><div><b>{profile.first_name || profile.username} {profile.last_name}</b><span>{profile.email}</span><small>MEMBER SINCE {new Date(profile.date_joined).toLocaleDateString(undefined, { month: 'long', year: 'numeric' })}</small></div></div>
    <section className="ticket-history"><div className="section-heading"><div><p className="eyebrow">YOUR PLANS</p><h2>Movie <span>tickets.</span></h2></div><span>{bookings.length} saved</span></div>
      {bookings.length ? bookings.map(ticket => <article className="ticket-card" key={ticket.code}>{ticket.image_url && <img src={ticket.image_url} alt="" onError={e => { e.currentTarget.style.display = 'none'; }} />}<div className="ticket-card-copy"><p className="event-date">{formatDate(ticket.event_date, ticket.start_time)}</p><b>{ticket.title}</b><span>{ticket.venue_name}</span><span>Seats {ticket.seats.join(', ')} &middot; {Number(ticket.total).toLocaleString()} UZS</span><small>DEMO BOOKING &middot; {ticket.code}</small></div></article>) : <div className="history-card"><span className="history-icon">&#10035;</span><div><b>No tickets yet.</b><p>Pick a movie, choose your seats, and your bookings will show up here.</p></div><Link className="text-link" to="/events">Browse movies &rarr;</Link></div>}
    </section><button className="button" type="button" onClick={onLogout}>Sign out</button></main>;
}

export default function App() {
  const [authenticated, setAuthenticated] = useState(Boolean(tokenStore.access));
  const [profile, setProfile] = useState(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const [headerHidden, setHeaderHidden] = useState(false);
  const headerRef = useRef(null);
  const menuButtonRef = useRef(null);
  useEffect(() => {
    if (!authenticated) { setProfile(null); return; }
    api.get('/api/auth/profile/').then(({ data }) => setProfile(data)).catch(() => { clearTokens(); setAuthenticated(false); });
  }, [authenticated]);
  useEffect(() => {
    const expire = () => { setProfile(null); setAuthenticated(false); };
    window.addEventListener('auth:expired', expire);
    return () => window.removeEventListener('auth:expired', expire);
  }, []);
  useEffect(() => {
    let previousScrollY = window.scrollY;
    function updateHeaderVisibility() {
      const currentScrollY = window.scrollY;
      if (window.matchMedia('(max-width: 760px)').matches || currentScrollY < 70) {
        setHeaderHidden(false);
        previousScrollY = currentScrollY;
        return;
      }
      // Keep the reference point until the scroll passes a small threshold so
      // slow, continuous scrolling still hides/reveals the desktop header.
      const distance = currentScrollY - previousScrollY;
      if (Math.abs(distance) < 6) return;
      setHeaderHidden(distance > 0);
      previousScrollY = currentScrollY;
    }
    window.addEventListener('scroll', updateHeaderVisibility, { passive: true });
    return () => window.removeEventListener('scroll', updateHeaderVisibility);
  }, []);
  useEffect(() => {
    if (!menuOpen) return undefined;
    function closeOutside(event) {
      if (!headerRef.current?.contains(event.target)) setMenuOpen(false);
    }
    function closeOnEscape(event) {
      if (event.key === 'Escape') {
        setMenuOpen(false);
        menuButtonRef.current?.focus();
      }
    }
    function closeOnResize() {
      if (window.innerWidth > 760) setMenuOpen(false);
    }
    document.addEventListener('pointerdown', closeOutside);
    document.addEventListener('keydown', closeOnEscape);
    window.addEventListener('resize', closeOnResize);
    return () => {
      document.removeEventListener('pointerdown', closeOutside);
      document.removeEventListener('keydown', closeOnEscape);
      window.removeEventListener('resize', closeOnResize);
    };
  }, [menuOpen]);
  async function logout() {
    try { if (tokenStore.refresh) await api.post('/api/auth/logout/', { refresh: tokenStore.refresh }); } catch { /* Expired refresh tokens are cleared locally as well. */ }
    clearTokens(); setProfile(null); setAuthenticated(false);
  }

  return <div className="page"><header className={`site-header ${headerHidden ? 'is-hidden-on-scroll' : ''}`} ref={headerRef}>
    <Link className="brand" to="/" onClick={() => setMenuOpen(false)}><span className="brand-mark">C</span> CINEMALIFE</Link>
    <button className={`nav-burger ${menuOpen ? 'is-open' : ''}`} type="button" ref={menuButtonRef} aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'} aria-expanded={menuOpen} aria-controls="site-navigation" onClick={() => setMenuOpen(open => !open)}><span /><span /><span /></button>
    <nav id="site-navigation" className={`site-nav ${menuOpen ? 'is-open' : ''}`} aria-label="Primary navigation">
      <Link className="nav-mobile-home" to="/" onClick={() => setMenuOpen(false)}>Home</Link>
      <Link className="nav-events" to="/events" onClick={() => setMenuOpen(false)}>Events</Link>
      <Link className="nav-discover" to="/movies" onClick={() => setMenuOpen(false)}>Discover</Link>
      <Link className="nav-about" to="/about" onClick={() => setMenuOpen(false)}>About</Link>
      {authenticated ? <>{profile?.role === 'ADMIN' && <Link className="nav-manage" to="/manage" onClick={() => setMenuOpen(false)}>Manage</Link>}<Link className="nav-account nav-mobile-profile" to="/account" onClick={() => setMenuOpen(false)}>{profile?.first_name || 'Account'} <span>â†—</span></Link></> : <><Link className="nav-signin" to="/login" onClick={() => setMenuOpen(false)}>Sign in</Link><Link className="nav-mobile-profile" to="/login" onClick={() => setMenuOpen(false)}>Sign in</Link><Link className="nav-join" to="/register" onClick={() => setMenuOpen(false)}>Get tickets <span>â†—</span></Link></>}
    </nav>
  </header><Routes><Route path="/" element={<Home />} /><Route path="/events" element={<EventsPage />} /><Route path="/movies" element={<DiscoverMoviesPage />} /><Route path="/movies/:movieId" element={<DiscoverMovieDetailPage />} /><Route path="/events/:eventId" element={<EventDetail authenticated={authenticated} />} /><Route path="/about" element={<AboutPage />} /><Route path="/payment" element={<PaymentPage profile={profile} />} /><Route path="/payment/success/:bookingCode" element={<PaymentSuccessPage profile={profile} />} /><Route path="/login" element={<AuthPage onLogin={() => setAuthenticated(true)} />} /><Route path="/register" element={<AuthPage register onLogin={() => setAuthenticated(true)} />} /><Route path="/account" element={authenticated ? <AccountPage profile={profile} onLogout={logout} /> : <AuthPage onLogin={() => setAuthenticated(true)} />} /><Route path="/manage/system" element={!authenticated ? <AuthPage onLogin={() => setAuthenticated(true)} /> : profile?.role === 'ADMIN' ? <AdminSystemMap /> : <AccountPage profile={profile} onLogout={logout} />} /><Route path="/manage" element={!authenticated ? <AuthPage onLogin={() => setAuthenticated(true)} /> : profile?.role === 'ADMIN' ? <AdminDashboard /> : <AccountPage profile={profile} onLogout={logout} />} /><Route path="*" element={<Home />} /></Routes><footer className="site-footer"><span>Find your next unforgettable moment.</span><span>Â© 2026 CINEMALIFE</span></footer></div>;
}
