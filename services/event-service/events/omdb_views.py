import re
import logging
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

from django.core.cache import cache
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .omdb import OMDbClient, OMDbUpstreamError, normalize_movie

logger = logging.getLogger(__name__)

# Curated IMDb identifiers choose the showcase; every title, poster and detail
# displayed to visitors is fetched from OMDb rather than stored in the website.
FEATURED_IMDB_IDS = (
    "tt0111161", "tt0068646", "tt0468569", "tt0108052", "tt0167260",
    "tt0110912", "tt0137523", "tt0120737", "tt0109830", "tt0133093",
    "tt0080684", "tt0099685", "tt0114369", "tt0120815", "tt0816692",
    "tt1375666", "tt4154796", "tt0102926", "tt0114814", "tt2488496",
)
_featured_fetch_lock = Lock()


def get_featured_movies(request_id=None):
    cache_key = "omdb:featured:v1"
    cached = cache.get(cache_key)
    if cached is not None:
        logger.info("featured movies cache hit request_id=%s count=%s", request_id, len(cached))
        return cached

    # React StrictMode can issue duplicate initial GETs in development. Serialize
    # cache misses and check again after acquiring the lock to avoid duplicate
    # batches of 20 OMDb requests in the same Event-service process.
    with _featured_fetch_lock:
        cached = cache.get(cache_key)
        if cached is not None:
            logger.info("featured movies cache hit after lock request_id=%s count=%s", request_id, len(cached))
            return cached

        logger.info("featured movies cache miss request_id=%s imdb_id_count=%s", request_id, len(FEATURED_IMDB_IDS))
        client = OMDbClient()
        with ThreadPoolExecutor(max_workers=5) as pool:
            requests_by_id = {
                movie_id: pool.submit(client.get, {"i": movie_id, "plot": "short"})
                for movie_id in FEATURED_IMDB_IDS
            }
            movies = []
            for movie_id in FEATURED_IMDB_IDS:
                try:
                    payload = requests_by_id[movie_id].result()
                except OMDbUpstreamError:
                    continue
                if payload.get("Response") != "False":
                    movies.append(normalize_movie(payload))

        if not movies:
            logger.warning("featured movies upstream returned no usable results request_id=%s", request_id)
            raise OMDbUpstreamError()
        cache.set(cache_key, movies, timeout=21600)
        logger.info("featured movies loaded request_id=%s result_count=%s poster_count=%s", request_id, len(movies), sum(bool(movie["poster_url"]) for movie in movies))
        return movies


class FeaturedMoviesView(APIView):
    def get(self, request):
        movies = get_featured_movies(request.headers.get("X-Request-ID"))
        return Response({"results": movies, "total_results": len(movies)})


class MovieSearchView(APIView):
    def get(self, request):
        query = (request.query_params.get("query") or request.query_params.get("s") or "").strip()
        if not query:
            raise ValidationError({"query": "Enter a movie title to search OMDb."})
        if len(query) > 100:
            raise ValidationError({"query": "Use at most 100 characters."})
        try:
            page = int(request.query_params.get("page", "1"))
        except ValueError as exc:
            raise ValidationError({"page": "Page must be an integer from 1 to 100."}) from exc
        if not 1 <= page <= 100:
            raise ValidationError({"page": "Page must be between 1 and 100."})
        payload = OMDbClient().get({"s": query, "type": "movie", "page": page})
        results = [normalize_movie(movie) for movie in payload.get("Search", [])]
        try:
            total = int(payload.get("totalResults", 0))
        except (TypeError, ValueError):
            total = len(results)
        return Response({"page": page, "results": results, "total_results": total, "total_pages": (total + 9) // 10})


class MovieDetailView(APIView):
    def get(self, request, movie_id):
        if not re.fullmatch(r"tt\d{7,8}", movie_id):
            raise ValidationError({"movie_id": "Use a valid IMDb ID, for example tt3896198."})
        payload = OMDbClient().get({"i": movie_id, "plot": "full"})
        if payload.get("Response") == "False":
            raise NotFound("Movie not found in OMDb.")
        return Response(normalize_movie(payload))
