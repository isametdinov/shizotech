import re
from typing import Any

import requests
from django.conf import settings
from django.core.cache import cache
from rest_framework.exceptions import APIException


class OMDbUnavailable(APIException):
    status_code = 503
    default_detail = "OMDb is not configured. Set OMDB_API_KEY on the event service."
    default_code = "omdb_not_configured"


class OMDbUpstreamError(APIException):
    status_code = 502
    default_detail = "The movie catalog is temporarily unavailable. Please try again."
    default_code = "omdb_upstream_error"


def normalize_movie(item: dict[str, Any]) -> dict[str, Any]:
    year = item.get("Year")
    genre = item.get("Genre")
    runtime = item.get("Runtime")
    runtime_minutes = int(match.group(1)) if (match := re.search(r"(\d+)\s*min", runtime or "", re.I)) else None
    poster = item.get("Poster")
    ratings = item.get("Ratings") or []
    imdb_rating = item.get("imdbRating")
    rating_value = None
    try:
        rating_value = float(imdb_rating) if imdb_rating and imdb_rating != "N/A" else None
    except (TypeError, ValueError):
        pass
    return {
        "id": item.get("imdbID"),
        "imdb_id": item.get("imdbID"),
        "type": item.get("Type"),
        "rated": item.get("Rated") if item.get("Rated") != "N/A" else None,
        "title": item.get("Title") or "Untitled movie",
        "overview": item.get("Plot") if item.get("Plot") not in (None, "N/A") else "",
        "release_date": item.get("Released") if item.get("Released") not in (None, "N/A") else year,
        "release_year": year if year not in (None, "N/A") else None,
        "runtime": runtime_minutes,
        "vote_average": rating_value,
        "genres": [value.strip() for value in genre.split(",")] if genre and genre != "N/A" else [],
        "original_language": item.get("Language") if item.get("Language") not in (None, "N/A") else None,
        "country": item.get("Country") if item.get("Country") != "N/A" else None,
        "director": item.get("Director") if item.get("Director") != "N/A" else None,
        "writer": item.get("Writer") if item.get("Writer") != "N/A" else None,
        "actors": item.get("Actors") if item.get("Actors") != "N/A" else None,
        "awards": item.get("Awards") if item.get("Awards") != "N/A" else None,
        "metascore": item.get("Metascore") if item.get("Metascore") != "N/A" else None,
        "imdb_votes": item.get("imdbVotes") if item.get("imdbVotes") != "N/A" else None,
        "box_office": item.get("BoxOffice") if item.get("BoxOffice") != "N/A" else None,
        "poster_url": poster if poster and poster != "N/A" else None,
        "backdrop_url": None,
        "imdb_ratings": ratings,
    }


class OMDbClient:
    def __init__(self):
        self.api_key = settings.OMDB_API_KEY
        if not self.api_key:
            raise OMDbUnavailable()

    def get(self, params: dict[str, Any]) -> dict[str, Any]:
        request_params = {"apikey": self.api_key, "r": "json", **params}
        cache_key = "omdb:" + ":".join(f"{key}={value}" for key, value in sorted(params.items()))
        cached = cache.get(cache_key)
        if cached is not None:
            return cached
        try:
            response = requests.get(
                settings.OMDB_API_BASE_URL,
                params=request_params,
                headers={"Accept": "application/json"},
                timeout=settings.OMDB_API_TIMEOUT,
            )
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise OMDbUpstreamError() from exc
        if not isinstance(payload, dict):
            raise OMDbUpstreamError()
        if payload.get("Response") == "False":
            reason = payload.get("Error", "").casefold()
            if "not found" in reason or "incorrect imdb id" in reason:
                return payload
            raise OMDbUpstreamError()
        cache.set(cache_key, payload, timeout=900)
        return payload
