from django.urls import path
from rest_framework.routers import DefaultRouter

from .omdb_views import FeaturedMoviesView, MovieDetailView, MovieSearchView
from .screenings import MovieScreeningsView
from .views import EventViewSet, VenueViewSet

router = DefaultRouter()
router.register("events", EventViewSet, basename="event")
router.register("venues", VenueViewSet, basename="venue")
urlpatterns = router.urls
urlpatterns += [
    path("movies/featured/", FeaturedMoviesView.as_view(), name="omdb-featured-movies"),
    path("movies/", MovieSearchView.as_view(), name="omdb-movie-search"),
    path("movies/search/", MovieSearchView.as_view(), name="omdb-movie-search-alias"),
    path("movies/<str:movie_id>/screenings/", MovieScreeningsView.as_view(), name="movie-screenings"),
    path("movies/<str:movie_id>/", MovieDetailView.as_view(), name="omdb-movie-detail"),
]
