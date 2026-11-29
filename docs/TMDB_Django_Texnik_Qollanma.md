> Status: reference only. The website now uses OMDb for movie search and details; this TMDB guide is not part of the active integration.

# TMDB API v3 — Django/Python uchun texnik qo‘llanma

**Hujjat turi:** Backend integratsiya spetsifikatsiyasi  
**API:** The Movie Database (TMDB), REST API v3  
**API Base URL:** `https://api.themoviedb.org/3`  
**Transport:** HTTPS  
**Format:** JSON  
**Tavsiya etilgan auth:** Bearer Access Token  
**Backend:** Python + Django (Django REST Framework tavsiya etiladi)

---

## 1. Maqsad va qamrov

Ushbu qo‘llanma TMDB v3 API'ni Django backend loyihasiga ulash uchun mo‘ljallangan. Qo‘llanmada autentifikatsiya, umumiy HTTP headerlari, endpoint katalogi, asosiy request parametrlari, response sxemalari, status kodlari, rasm URL'larini yig‘ish, Python client arxitekturasi, Django endpointlari, xatolarni boshqarish va xavfsizlik talablari yoritilgan.

### Muhim manba izohi

**Eslatma:** ushbu hujjat TMDB v3 REST API uchun ma’lumotnoma; hozirgi CinemaLife movie search integratsiyasi OMDb bilan ishlaydi. Berilgan [Movie Database API Postman collection](https://documenter.getpostman.com/view/10974610/SzezbrGj#authentication) ham alohida custom API bo‘lib, active website integration emas. Amaldagi OMDb sozlamalari [PROJECT_START.md](./PROJECT_START.md) da berilgan.

Berilgan Postman Documenter sahifasi: <https://documenter.getpostman.com/view/10974610/SzezbrGj#authentication>. Sahifaning sarlavhasi `Movie Database API`, lekin ushbu muhitda uning ichki Postman requestlari matn ko‘rinishida ochilmadi. Shu sababli endpoint va schema ma’lumotlari TMDB'ning amaldagi rasmiy v3 OpenAPI spetsifikatsiyasi hamda rasmiy developer hujjatlari bilan solishtirildi. Quyidagi katalog TMDB v3 API yuzasini qamrab oladi; Postman collection'dagi xususiy environment variable nomlari yoki collection ichidagi alohida misollarni aynan ko‘chirilgan deb qabul qilmaslik kerak.

**Asosiy rasmiy spetsifikatsiya:** <https://developer.themoviedb.org/openapi/tmdb-api.json>

## 2. API asosiy sozlamalari

| Parametr | Qiymat |
|---|---|
| Base URL | `https://api.themoviedb.org/3` |
| Image CDN | `https://image.tmdb.org/t/p/` |
| API version | `3` |
| Default response | `application/json` |
| Default language | `en-US` |
| Default page | `1` |
| Auth header | `Authorization: Bearer <TMDB_ACCESS_TOKEN>` |

Barcha so‘rovlar HTTPS orqali yuborilishi kerak. `api_key` query parametridan foydalanish ham v3 da qo‘llab-quvvatlanadi, lekin server tomonda `Authorization: Bearer ...` usulidan foydalanish afzal. Token frontend JavaScript, mobil ilova bundle'i yoki ochiq Git repository ichiga joylanmasligi kerak.

## 3. Autentifikatsiya

### 3.1. Application-level Bearer Token

TMDB akkauntining API sozlamalaridan **API Read Access Token** olinadi. Bu token ilovaning o‘zini TMDB API'ga tanitadi va odatiy katalog o‘qish so‘rovlari uchun yetarli.

**Har bir request uchun tavsiya etilgan headerlar:**

```http
Authorization: Bearer <TMDB_ACCESS_TOKEN>
Accept: application/json
Content-Type: application/json
```

`Content-Type` JSON body yuboriladigan `POST`/`PUT` so‘rovlarda kerak. GET so‘rovda `Accept` va `Authorization` yetarli.

**cURL misol:**

```bash
curl --request GET \
  --url 'https://api.themoviedb.org/3/movie/550?language=en-US' \
  --header 'Authorization: Bearer YOUR_TMDB_ACCESS_TOKEN' \
  --header 'accept: application/json'
```

### 3.2. API key orqali autentifikatsiya

V3 API `api_key` query parametrini ham qabul qiladi:

```http
GET /3/movie/550?api_key=<TMDB_API_KEY>&language=en-US
```

Bu usulda key URL, server loglari yoki monitoring tizimlariga tushib qolishi mumkin. Django backend uchun Bearer token ishlatish tavsiya qilinadi.

### 3.3. Foydalanuvchi session autentifikatsiyasi

Ilova foydalanuvchisi TMDB hisobiga tegishli amallarni bajarishi kerak bo‘lsa, application tokenning o‘zi yetarli emas. Bunday holatda TMDB user authorization oqimi orqali `session_id` olinadi.

| Bosqich | Method | Endpoint | Vazifa |
|---|---|---|---|
| 1 | `GET` | `/authentication/token/new` | Vaqtinchalik request token olish |
| 2 | Browser redirect | `https://www.themoviedb.org/authenticate/{REQUEST_TOKEN}` | Foydalanuvchi TMDB'da ruxsat beradi |
| 3 | `POST` | `/authentication/session/new` | Tasdiqlangan request tokenni session ID'ga almashtirish |
| 4 | `DELETE` | `/authentication/session` | Session'ni bekor qilish |

**1-bosqich response namunasi:**

```json
{
  "success": true,
  "expires_at": "2026-11-28 14:30:00 UTC",
  "request_token": "<REQUEST_TOKEN>"
}
```

`expires_at` qiymati API javobidan olinadi; yuqoridagi vaqt faqat format namunasi.

**3-bosqich request body:**

```json
{
  "request_token": "<APPROVED_REQUEST_TOKEN>"
}
```

**3-bosqich response:**

```json
{
  "success": true,
  "session_id": "<SESSION_ID>"
}
```

`session_id` TMDB foydalanuvchisining sevimlilar, watchlist, reyting va shaxsiy ro‘yxatlariga ta’sir qiladi. Uni parol singari maxfiy saqlash, foydalanuvchiga bog‘lash va loglarga yozmaslik kerak. `session_id` odatda tegishli endpointga query parametr sifatida yuboriladi.

### 3.4. Guest session

Ro‘yxatdan o‘tmagan foydalanuvchi nomidan reyting yuborish uchun guest session ishlatilishi mumkin.

| Method | Endpoint | Vazifa |
|---|---|---|
| `GET` | `/authentication/guest_session/new` | Guest session yaratish |
| `GET` | `/guest_session/{guest_session_id}/rated/movies` | Guest session bergan movie reytinglari |
| `GET` | `/guest_session/{guest_session_id}/rated/tv` | Guest session bergan TV reytinglari |
| `GET` | `/guest_session/{guest_session_id}/rated/tv/episodes` | Guest session bergan episode reytinglari |

Guest session oddiy TMDB user session o‘rnini bosmaydi; u cheklangan imkoniyatlarga ega va asosan reyting berish uchun ishlatiladi.

### 3.5. Session bilan ishlaydigan yozish amallari

| Amal | Method | Endpoint | Query/body |
|---|---|---|---|
| Movie rating | `POST` | `/movie/{movie_id}/rating` | `session_id` yoki `guest_session_id`; body `{"value": 8.5}` |
| Movie ratingni o‘chirish | `DELETE` | `/movie/{movie_id}/rating` | `session_id` yoki `guest_session_id` |
| TV rating | `POST` | `/tv/{series_id}/rating` | `session_id` yoki `guest_session_id`; body `{"value": 8.5}` |
| TV ratingni o‘chirish | `DELETE` | `/tv/{series_id}/rating` | `session_id` yoki `guest_session_id` |
| Favorite | `POST` | `/account/{account_id}/favorite` | `session_id`; `media_type`, `media_id`, `favorite` |
| Watchlist | `POST` | `/account/{account_id}/watchlist` | `session_id`; `media_type`, `media_id`, `watchlist` |

Favorite body namunasi:

```json
{
  "media_type": "movie",
  "media_id": 550,
  "favorite": true
}
```

Watchlist body namunasi:

```json
{
  "media_type": "tv",
  "media_id": 1396,
  "watchlist": true
}
```

---

## 4. Umumiy request qoidalari

### 4.1. Umumiy query parametrlar

| Parametr | Tip | Odatiy qiymat | Izoh |
|---|---|---|---|
| `language` | string | `en-US` | Javobdagi lokalizatsiya |
| `page` | integer | `1` | Pagination sahifasi; rasmiy xato ro‘yxatida 1–500 oralig‘i ko‘rsatilgan |
| `region` | string | — | ISO 3166-1 alpha-2 hudud kodi |
| `include_adult` | boolean | `false` | Kattalar kontentini qamrab olish flagi; kerak bo‘lmasa `false` qoldiring |
| `sort_by` | string | endpointga bog‘liq | Saralash maydoni va yo‘nalishi |
| `session_id` | string | — | TMDB foydalanuvchi session'i |
| `guest_session_id` | string | — | Guest session identifikatori |
| `append_to_response` | string | — | Detail javobiga qo‘shimcha sub-resource qo‘shadi; vergul bilan ajratiladi |
| `include_image_language` | string | — | Rasm til filtrini va fallback til(lar)ni beradi |

Barcha parametrlar har bir endpointda qo‘llanmaydi. Faqat tegishli endpoint hujjatida ko‘rsatilgan parametrlarni yuborish kerak.

### 4.2. Pagination response

Ko‘p ro‘yxat endpointlari quyidagi envelope'ni qaytaradi:

```json
{
  "page": 1,
  "results": [],
  "total_pages": 12,
  "total_results": 231
}
```

`results` ichidagi obyekt turi endpointga qarab farq qiladi: movie, TV, person, review yoki provider ma’lumoti. `total_pages` va `total_results` qiymatlarini frontend pagination uchun ishlatish mumkin.

### 4.3. `append_to_response`

Movie, TV series, TV season, TV episode va person detail metodlari `append_to_response` parametrini qo‘llaydi. Bu bitta detail request ichiga qo‘shimcha sub-resource javoblarini qo‘shadi.

```http
GET /3/movie/550?language=en-US&append_to_response=credits,videos,images
```

Natijada oddiy movie detail maydonlari bilan birga `credits`, `videos`, `images` kabi qo‘shimcha obyektlar ham keladi. Qiymatlar vergul bilan ajratiladi. Rasmiy qo‘llanmada maksimal append call soni 20 deb qayd etilgan; keraksiz sub-resource'larni qo‘shmang.

---

## 5. Endpoint katalogi

Quyida TMDB v3 asosiy resurslari va ularning method/path ro‘yxati berilgan. `{...}` ko‘rinishidagi qismlar path variable hisoblanadi. Masalan, `{movie_id}` o‘rniga `550` yuboriladi. Query parametrlar path oxiriga `?` orqali qo‘shiladi.

### 5.1. Authentication

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/authentication` | API key/token validligini tekshirish |
| `GET` | `/authentication/guest_session/new` | Guest session yaratish |
| `GET` | `/authentication/token/new` | Request token yaratish |
| `POST` | `/authentication/session/new` | Request token'dan session yaratish |
| `POST` | `/authentication/session/convert/4` | V4 access tokenni v3 session'ga almashtirish |
| `POST` | `/authentication/token/validate_with_login` | Request tokenni username/password bilan tasdiqlash; faqat zarur bo‘lsa |
| `DELETE` | `/authentication/session` | Session'ni o‘chirish |

### 5.2. Account

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/account/{account_id}` | Akkauntning ochiq ma’lumotlari |
| `POST` | `/account/{account_id}/favorite` | Movie yoki TV'ni favorite qilish/bekor qilish |
| `POST` | `/account/{account_id}/watchlist` | Movie yoki TV'ni watchlist'ga qo‘shish/olib tashlash |
| `GET` | `/account/{account_id}/favorite/movies` | Favorite movie ro‘yxati |
| `GET` | `/account/{account_id}/favorite/tv` | Favorite TV ro‘yxati |
| `GET` | `/account/{account_id}/lists` | Foydalanuvchi custom list'lari |
| `GET` | `/account/{account_id}/rated/movies` | Rated movie ro‘yxati |
| `GET` | `/account/{account_id}/rated/tv` | Rated TV ro‘yxati |
| `GET` | `/account/{account_id}/rated/tv/episodes` | Rated episode ro‘yxati |
| `GET` | `/account/{account_id}/watchlist/movies` | Watchlist movie ro‘yxati |
| `GET` | `/account/{account_id}/watchlist/tv` | Watchlist TV ro‘yxati |

Account ro‘yxatlarining GET metodlarida odatda `language`, `page`, `session_id`, `sort_by` parametrlaridan foydalaniladi. `sort_by` ko‘pincha `created_at.asc` yoki `created_at.desc` qiymatlarini qabul qiladi.

### 5.3. Certifications

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/certification/movie/list` | Davlatlar bo‘yicha movie age certification ro‘yxati |
| `GET` | `/certification/tv/list` | Davlatlar bo‘yicha TV certification ro‘yxati |

### 5.4. Changes

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/movie/changes` | O‘zgargan movie ID'lari |
| `GET` | `/tv/changes` | O‘zgargan TV ID'lari |
| `GET` | `/person/changes` | O‘zgargan person ID'lari |

Changes endpointlarida `start_date`, `end_date`, `page` ishlatilishi mumkin. Sana formati `YYYY-MM-DD`; rasmiy xatolar hujjatida date range 14 kundan uzun bo‘lmasligi qayd etilgan.

### 5.5. Collections

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/collection/{collection_id}` | Collection detail |
| `GET` | `/collection/{collection_id}/images` | Collection poster/backdrop rasmlari |
| `GET` | `/collection/{collection_id}/translations` | Collection tarjimalari |

### 5.6. Companies

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/company/{company_id}` | Production company detail |
| `GET` | `/company/{company_id}/alternative_names` | Alternativ nomlari |
| `GET` | `/company/{company_id}/images` | Logo/rasmlar |

### 5.7. Configuration

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/configuration` | Image base URL va ruxsat etilgan image size'lar |
| `GET` | `/configuration/countries` | Davlatlar ro‘yxati |
| `GET` | `/configuration/jobs` | Crew job/department ro‘yxati |
| `GET` | `/configuration/languages` | Til kodlari ro‘yxati |
| `GET` | `/configuration/primary_translations` | Primary translation kodlari |
| `GET` | `/configuration/timezones` | Davlatlar va timezone'lar |

`/configuration` javobini cache qilish mumkin. Image URL yig‘ishda `images.base_url`, `images.secure_base_url`, `images.poster_sizes`, `images.backdrop_sizes`, `images.profile_sizes` kabi maydonlardan foydalaniladi.

### 5.8. Credits

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/credit/{credit_id}` | Credit yozuvi bo‘yicha detail |

### 5.9. Discover

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/discover/movie` | Filmlarni 30 dan ortiq filter va sort parametrlari bilan topish |
| `GET` | `/discover/tv` | Seriallarni filter va sort parametrlari bilan topish |

`discover/movie` uchun ko‘p ishlatiladigan parametrlar:

- `with_genres`, `without_genres`
- `primary_release_year`, `primary_release_date.gte`, `primary_release_date.lte`
- `release_date.gte`, `release_date.lte`, `region`
- `vote_average.gte`, `vote_average.lte`, `vote_count.gte`, `vote_count.lte`
- `with_cast`, `with_crew`, `with_people`, `with_companies`, `with_keywords`
- `with_runtime.gte`, `with_runtime.lte`
- `sort_by`, `language`, `page`, `include_adult`, `include_video`
- `with_watch_providers`, `with_watch_monetization_types`, `watch_region`

`discover/tv` uchun ko‘p ishlatiladigan parametrlar:

- `with_genres`, `without_genres`, `with_networks`, `with_companies`
- `first_air_date_year`, `first_air_date.gte`, `first_air_date.lte`
- `air_date.gte`, `air_date.lte`
- `vote_average.gte`, `vote_average.lte`, `vote_count.gte`, `vote_count.lte`
- `with_origin_country`, `with_original_language`, `with_status`, `with_type`
- `with_runtime.gte`, `with_runtime.lte`, `sort_by`, `page`, `language`

Ayrim multi-value filterlar vergul (AND) yoki pipe (OR) bilan ajratiladi. Masalan, `with_genres=28,12` — ikkala janr bilan, `with_genres=28|12` esa ulardan biriga mos keladigan natijalarni anglatishi mumkin. Har bir filter uchun rasmiy parametr izohiga amal qiling.

### 5.10. Find

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/find/{external_id}` | IMDb yoki boshqa tashqi ID orqali movie, TV yoki person topish |

Asosiy query parametri: `external_source` (masalan, `imdb_id`, `tvdb_id`, `freebase_id` va boshqa qo‘llab-quvvatlanadigan manbalar). `language` ham berilishi mumkin.

### 5.11. Genres

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/genre/movie/list` | Movie janrlari |
| `GET` | `/genre/tv/list` | TV janrlari |

Odatdagi javob: `{ "genres": [{"id": 28, "name": "Action"}] }`.

### 5.12. Guest Sessions

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/guest_session/{guest_session_id}/rated/movies` | Guest session movie ratings |
| `GET` | `/guest_session/{guest_session_id}/rated/tv` | Guest session TV ratings |
| `GET` | `/guest_session/{guest_session_id}/rated/tv/episodes` | Guest session episode ratings |

GET ro‘yxatlarda odatda `language`, `page`, `sort_by` ishlatiladi.

### 5.13. Keywords

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/keyword/{keyword_id}` | Keyword detail |
| `GET` | `/keyword/{keyword_id}/movies` | Shu keyword bilan bog‘langan filmlar |

### 5.14. Lists

| Method | Endpoint | Tavsif |
|---|---|---|
| `POST` | `/list` | Custom list yaratish |
| `GET` | `/list/{list_id}` | List detail va elementlar |
| `POST` | `/list/{list_id}/add_item` | List'ga media qo‘shish |
| `POST` | `/list/{list_id}/remove_item` | List'dan media olib tashlash |
| `POST` | `/list/{list_id}/clear` | List ichidagi barcha elementlarni tozalash (`confirm=true` talab qilinadi) |
| `GET` | `/list/{list_id}/item_status` | Media list ichida bor-yo‘qligini tekshirish |
| `DELETE` | `/list/{list_id}` | Custom list'ni o‘chirish |

`add_item` va `remove_item` body namunasi:

```json
{
  "media_id": 550
}
```

List yaratish body odatda `name`, `description`, `language` maydonlarini qabul qiladi. `add_item`, `remove_item`, `clear`, `delete` kabi write metodlarida tegishli `session_id` kerak bo‘ladi.

### 5.15. Movies

**Movie discovery/list endpointlari**

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/movie/latest` | Eng so‘nggi movie yozuvi |
| `GET` | `/movie/now_playing` | Kinoteatrlarda namoyishdagi filmlar |
| `GET` | `/movie/popular` | Mashhur filmlar |
| `GET` | `/movie/top_rated` | Yuqori reytingli filmlar |
| `GET` | `/movie/upcoming` | Kutilayotgan relizlar |

**Movie detail va sub-resource endpointlari**

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/movie/{movie_id}` | Movie detail |
| `GET` | `/movie/{movie_id}/account_states` | Joriy session uchun favorite/watchlist/rating holati |
| `GET` | `/movie/{movie_id}/alternative_titles` | Alternativ nomlar |
| `GET` | `/movie/{movie_id}/changes` | Movie o‘zgarishlar tarixi |
| `GET` | `/movie/{movie_id}/credits` | Cast va crew |
| `GET` | `/movie/{movie_id}/external_ids` | IMDb va boshqa tashqi ID'lar |
| `GET` | `/movie/{movie_id}/images` | Poster, backdrop va logo rasmlari |
| `GET` | `/movie/{movie_id}/keywords` | Movie keyword'lari |
| `GET` | `/movie/{movie_id}/lists` | Movie qo‘shilgan public list'lar |
| `GET` | `/movie/{movie_id}/recommendations` | Tavsiya qilingan filmlar |
| `GET` | `/movie/{movie_id}/release_dates` | Davlatlar bo‘yicha release date va certification |
| `GET` | `/movie/{movie_id}/reviews` | Review'lar |
| `GET` | `/movie/{movie_id}/similar` | O‘xshash filmlar |
| `GET` | `/movie/{movie_id}/translations` | Tarjimalar |
| `GET` | `/movie/{movie_id}/videos` | Trailer, teaser va boshqa video metadata |
| `GET` | `/movie/{movie_id}/watch/providers` | Streaming/rent/buy provider'lari |
| `POST` | `/movie/{movie_id}/rating` | Reyting yuborish |
| `DELETE` | `/movie/{movie_id}/rating` | Reytingni o‘chirish |

Movie list endpointlarida odatda `language`, `page`, ayrim hollarda `region` ishlatiladi. Detail endpoint `language` va `append_to_response` parametrlarini qabul qiladi.

### 5.16. Networks

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/network/{network_id}` | TV network detail |
| `GET` | `/network/{network_id}/alternative_names` | Alternativ nomlar |
| `GET` | `/network/{network_id}/images` | Network logolari |

### 5.17. People

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/person/latest` | Eng so‘nggi person yozuvi |
| `GET` | `/person/popular` | Mashhur aktyor/ijodkorlar |
| `GET` | `/person/{person_id}` | Person detail |
| `GET` | `/person/{person_id}/changes` | O‘zgarishlar |
| `GET` | `/person/{person_id}/combined_credits` | Movie + TV cast/crew ishlari |
| `GET` | `/person/{person_id}/external_ids` | Tashqi identifikatorlar |
| `GET` | `/person/{person_id}/images` | Profil rasmlari |
| `GET` | `/person/{person_id}/movie_credits` | Movie cast/crew ishlari |
| `GET` | `/person/{person_id}/tagged_images` | Person bilan belgilangan rasmlar |
| `GET` | `/person/{person_id}/translations` | Tarjimalar |
| `GET` | `/person/{person_id}/tv_credits` | TV cast/crew ishlari |

### 5.18. Reviews

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/review/{review_id}` | Review detail |

### 5.19. Search

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/search/collection` | Collection qidirish |
| `GET` | `/search/company` | Company qidirish |
| `GET` | `/search/keyword` | Keyword qidirish |
| `GET` | `/search/movie` | Movie qidirish |
| `GET` | `/search/multi` | Movie, TV va person bo‘yicha umumiy qidiruv |
| `GET` | `/search/person` | Person qidirish |
| `GET` | `/search/tv` | TV qidirish |

Search endpointlarida asosiy parametr `query` (majburiy). Ko‘p uchraydigan qo‘shimcha parametrlar: `language`, `page`, `include_adult`, `region`, `year`, `primary_release_year`, `first_air_date_year`. Parametrlar search turiga qarab farq qiladi.

### 5.20. Trending

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/trending/{media_type}/{time_window}` | Trending media ro‘yxati |

`media_type`: `all`, `movie`, `tv`, `person`.  
`time_window`: `day` yoki `week`.

### 5.21. TV Series

**TV discovery/list endpointlari**

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/tv/airing_today` | Bugun efirga chiqadigan seriallar |
| `GET` | `/tv/on_the_air` | Hozir efirda bo‘lgan seriallar |
| `GET` | `/tv/popular` | Mashhur seriallar |
| `GET` | `/tv/top_rated` | Yuqori reytingli seriallar |
| `GET` | `/tv/latest` | Eng so‘nggi TV yozuvi |

**TV detail va sub-resource endpointlari**

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/tv/{series_id}` | TV series detail |
| `GET` | `/tv/{series_id}/account_states` | Session favorite/watchlist/rating holati |
| `GET` | `/tv/{series_id}/aggregate_credits` | Mavsum/episode bo‘yicha birlashtirilgan cast/crew |
| `GET` | `/tv/{series_id}/alternative_titles` | Alternativ nomlar |
| `GET` | `/tv/{series_id}/changes` | O‘zgarishlar |
| `GET` | `/tv/{series_id}/content_ratings` | Davlatlar bo‘yicha content rating |
| `GET` | `/tv/{series_id}/credits` | Cast va crew |
| `GET` | `/tv/{series_id}/episode_groups` | Episode group ro‘yxati |
| `GET` | `/tv/{series_id}/external_ids` | Tashqi ID'lar |
| `GET` | `/tv/{series_id}/images` | Poster/backdrop/logo rasmlari |
| `GET` | `/tv/{series_id}/keywords` | Keyword'lar |
| `GET` | `/tv/{series_id}/recommendations` | Tavsiya qilingan seriallar |
| `GET` | `/tv/{series_id}/reviews` | Review'lar |
| `GET` | `/tv/{series_id}/screened_theatrically` | Kinoteatrlarda namoyish qilingan episode'lar |
| `GET` | `/tv/{series_id}/similar` | O‘xshash seriallar |
| `GET` | `/tv/{series_id}/translations` | Tarjimalar |
| `GET` | `/tv/{series_id}/videos` | Video metadata |
| `GET` | `/tv/{series_id}/watch/providers` | Streaming provider'lari |
| `POST` | `/tv/{series_id}/rating` | TV reyting yuborish |
| `DELETE` | `/tv/{series_id}/rating` | TV reytingni o‘chirish |

### 5.22. TV Seasons

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/tv/{series_id}/season/{season_number}` | Season detail |
| `GET` | `/tv/{series_id}/season/{season_number}/account_states` | Session holati |
| `GET` | `/tv/{series_id}/season/{season_number}/aggregate_credits` | Season aggregate credits |
| `GET` | `/tv/{series_id}/season/{season_number}/credits` | Season credits |
| `GET` | `/tv/{series_id}/season/{season_number}/external_ids` | External ID'lar |
| `GET` | `/tv/{series_id}/season/{season_number}/images` | Season rasmlari |
| `GET` | `/tv/{series_id}/season/{season_number}/translations` | Season tarjimalari |
| `GET` | `/tv/{series_id}/season/{season_number}/videos` | Season videolari |

### 5.23. TV Episodes

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/tv/{series_id}/season/{season_number}/episode/{episode_number}` | Episode detail |
| `GET` | `/tv/{series_id}/season/{season_number}/episode/{episode_number}/account_states` | Session holati |
| `GET` | `/tv/{series_id}/season/{season_number}/episode/{episode_number}/credits` | Episode cast/crew |
| `GET` | `/tv/{series_id}/season/{season_number}/episode/{episode_number}/external_ids` | External ID'lar |
| `GET` | `/tv/{series_id}/season/{season_number}/episode/{episode_number}/images` | Still images |
| `GET` | `/tv/{series_id}/season/{season_number}/episode/{episode_number}/translations` | Episode tarjimalari |
| `GET` | `/tv/{series_id}/season/{season_number}/episode/{episode_number}/videos` | Episode videolari |
| `POST` | `/tv/{series_id}/season/{season_number}/episode/{episode_number}/rating` | Episode reyting yuborish |
| `DELETE` | `/tv/{series_id}/season/{season_number}/episode/{episode_number}/rating` | Episode reytingni o‘chirish |

### 5.24. TV Episode Groups

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/tv/episode_group/{id}` | Episode group detail |

### 5.25. Watch Providers

| Method | Endpoint | Tavsif |
|---|---|---|
| `GET` | `/watch/providers/available_regions` | Provider ma’lumoti bor hududlar |
| `GET` | `/watch/providers/movie` | Movie provider ro‘yxati |
| `GET` | `/watch/providers/tv` | TV provider ro‘yxati |

Provider katalogini region bo‘yicha ishlatishda `watch_region` yoki tegishli `region` qiymatini yuboring. Provider natijasi barcha davlatlar uchun bir xil bo‘lmaydi.

---

## 6. Response formatlari

### 6.1. Movie list response

```json
{
  "page": 1,
  "results": [
    {
      "adult": false,
      "backdrop_path": "/example-backdrop.jpg",
      "genre_ids": [28, 12],
      "id": 550,
      "original_language": "en",
      "original_title": "Example Movie",
      "overview": "Movie overview text.",
      "popularity": 123.45,
      "poster_path": "/example-poster.jpg",
      "release_date": "2024-01-01",
      "title": "Example Movie",
      "video": false,
      "vote_average": 7.8,
      "vote_count": 1200
    }
  ],
  "total_pages": 1,
  "total_results": 1
}
```

Bu sxema `popular`, `top_rated`, `now_playing`, `upcoming`, `search/movie`, `discover/movie` kabi endpointlar uchun tipik. Maydonlar real natijada bo‘sh, `null` yoki qo‘shimcha bo‘lishi mumkin.

### 6.2. Movie detail response

```json
{
  "adult": false,
  "backdrop_path": "/example-backdrop.jpg",
  "belongs_to_collection": null,
  "budget": 50000000,
  "genres": [
    {"id": 28, "name": "Action"}
  ],
  "homepage": "https://example.com",
  "id": 550,
  "imdb_id": "tt0000000",
  "original_language": "en",
  "original_title": "Example Movie",
  "overview": "Movie overview text.",
  "popularity": 123.45,
  "poster_path": "/example-poster.jpg",
  "production_companies": [],
  "production_countries": [],
  "release_date": "2024-01-01",
  "revenue": 100000000,
  "runtime": 120,
  "spoken_languages": [],
  "status": "Released",
  "tagline": "Example tagline",
  "title": "Example Movie",
  "video": false,
  "vote_average": 7.8,
  "vote_count": 1200
}
```

Yuqoridagi qiymatlar schema namunasi. Haqiqiy `budget`, `revenue`, `runtime`, collection va ishlab chiqarish ma’lumotlari filmga bog‘liq.

### 6.3. TV list item

TV ro‘yxatlaridagi item odatda quyidagi maydonlarni o‘z ichiga oladi:

```json
{
  "backdrop_path": "/example-backdrop.jpg",
  "first_air_date": "2020-01-01",
  "genre_ids": [18, 80],
  "id": 1396,
  "name": "Example Series",
  "origin_country": ["US"],
  "original_language": "en",
  "original_name": "Example Series",
  "overview": "Series overview text.",
  "popularity": 100.0,
  "poster_path": "/example-poster.jpg",
  "vote_average": 8.1,
  "vote_count": 5000
}
```

TV detail maydonlari movie detail'dan farq qiladi: `name`, `original_name`, `first_air_date`, `last_air_date`, `number_of_seasons`, `number_of_episodes`, `episode_run_time`, `seasons`, `networks` va h.k.

### 6.4. Search multi response

`/search/multi` natijasidagi har bir item `media_type` maydoni orqali `movie`, `tv` yoki `person` ekanini bildiradi. Shu sababli frontend yoki serializer har bir natijada movie fieldlari bor deb taxmin qilmasligi kerak.

### 6.5. Credits response

Credits endpointlari odatda `id`, `cast`, `crew` qaytaradi. Cast elementlarida `id`, `name`, `character`, `order`, `profile_path`; crew elementlarida `id`, `name`, `department`, `job`, `profile_path` uchraydi.

### 6.6. Images response

Images endpointlari media turiga qarab `posters`, `backdrops`, `logos` yoki `profiles` massivlarini beradi. Rasm itemlarida odatda `file_path`, `width`, `height`, `aspect_ratio`, `iso_639_1`, `vote_average`, `vote_count` bo‘ladi.

### 6.7. Videos response

```json
{
  "id": 550,
  "results": [
    {
      "id": "<VIDEO_ID>",
      "iso_639_1": "en",
      "iso_3166_1": "US",
      "key": "<YOUTUBE_VIDEO_KEY>",
      "name": "Official Trailer",
      "site": "YouTube",
      "size": 1080,
      "type": "Trailer",
      "official": true,
      "published_at": "2024-01-01T10:00:00.000Z"
    }
  ]
}
```

Bu endpoint video faylini TMDB serveridan stream qilmaydi; u video platformasi metadata va video key'ni qaytaradi.

### 6.8. Action response

Yozish amallarining javobi ko‘pincha quyidagi shaklda bo‘ladi:

```json
{
  "success": true,
  "status_code": 1,
  "status_message": "Success."
}
```

Ayrim eski yoki boshqa action natijalarida `status_code` 12 (`updated`) yoki 13 (`deleted`) bo‘lishi mumkin. Asosiy HTTP status ham tekshirilishi shart.

### 6.9. Error response

```json
{
  "success": false,
  "status_code": 7,
  "status_message": "Invalid API key: You must be granted a valid key."
}
```

Error body'da `status_code` — TMDB ichki xato kodi; bu HTTP status bilan bir xil narsa emas. HTTP status `response.status_code` orqali olinadi.

---

## 7. HTTP status kodlari va TMDB ichki kodlari

### 7.1. Ko‘p uchraydigan HTTP statuslar

| HTTP status | Ma’nosi | Backend ishlovi |
|---|---|---|
| `200 OK` | So‘rov muvaffaqiyatli | JSON parse qilish |
| `201 Created` | Yozish amali yaratildi/yangilandi | Natijani saqlash yoki qaytarish |
| `400 Bad Request` | Parametr/body noto‘g‘ri | Client xatosi sifatida qaytarish |
| `401 Unauthorized` | Token/API key/session yaroqsiz yoki ruxsat yo‘q | Auth konfiguratsiyasini tekshirish |
| `403 Forbidden` | Ruxsat cheklangan yoki duplicate | Ruxsat/holatni tekshirish |
| `404 Not Found` | ID yoki resource topilmadi | 404 qaytarish |
| `405 Method Not Allowed` | Method endpointga mos emas | Integratsiya xatosi |
| `406 Not Acceptable` | Accept header noto‘g‘ri | `Accept: application/json` yuborish |
| `422 Unprocessable Entity` | Validatsiya/parametr xatosi | Parametrlarni tekshirish |
| `429 Too Many Requests` | Rate limit | `Retry-After` bo‘lsa kutish, backoff bilan qayta urinish |
| `500 Internal Server Error` | TMDB ichki xatosi | GET so‘rovni cheklangan retry bilan qayta urinish |
| `501 Not Implemented` | Noto‘g‘ri/qo‘llanmaydigan service | Endpoint path tekshiruvi |
| `502 Bad Gateway` | Backend serverga ulanish muammosi | Retry/backoff |
| `503 Service Unavailable` | Xizmat vaqtincha ishlamayapti | Retry/backoff |
| `504 Gateway Timeout` | Upstream timeout | Timeout/retry siyosatini tekshirish |

### 7.2. TMDB `status_code` ro‘yxati

Quyidagi kodlar TMDB rasmiy Errors sahifasidagi `status_code` → HTTP status mosligiga asoslangan. API versiyasi yoki endpoint bo‘yicha ayrim javob tafsilotlari o‘zgarishi mumkin.

| TMDB code | HTTP | Xabar/ma’no |
|---:|---:|---|
| 1 | 200 | Success |
| 2 | 501 | Invalid service |
| 3 | 401 | Authentication failed / permission yo‘q |
| 4 | 405 | Invalid format |
| 5 | 422 | Invalid parameters |
| 6 | 404 | Invalid ID |
| 7 | 401 | Invalid API key |
| 8 | 403 | Duplicate entry |
| 9 | 503 | Service offline |
| 10 | 401 | Suspended API key |
| 11 | 500 | Internal error |
| 12 | 201 | Item/record updated successfully |
| 13 | 200 | Item/record deleted successfully |
| 14 | 401 | Authentication failed |
| 15 | 500 | Failed |
| 16 | 401 | Device denied |
| 17 | 401 | Session denied |
| 18 | 400 | Validation failed |
| 19 | 406 | Invalid Accept header |
| 20 | 422 | Invalid date range (14 kundan uzun) |
| 21 | 200 | Entry not found (edit qilinayotgan item topilmadi) |
| 22 | 400 | Invalid page; sahifa 1–500 oralig‘ida bo‘lishi kerak |
| 23 | 400 | Invalid date; `YYYY-MM-DD` kerak |
| 24 | 504 | Backend request timeout |
| 25 | 429 | Request limit oshgan |
| 26 | 400 | Username va password talab qilinadi |
| 27 | 400 | `append_to_response` remote call limiti oshgan |
| 28 | 400 | Invalid timezone |
| 29 | 400 | `confirm=true` talab qilinadi |
| 30 | 401 | Username/password noto‘g‘ri |
| 31 | 401 | Account disabled |
| 32 | 401 | Email verified emas |
| 33 | 401 | Request token invalid yoki expired |
| 34 | 404 | Resource topilmadi |
| 35 | 401 | Invalid token |
| 36 | 401 | Token'ga user tomonidan write permission berilmagan |
| 37 | 404 | Session topilmadi |
| 38 | 401 | Resource'ni tahrirlashga ruxsat yo‘q |
| 39 | 401 | Resource private |
| 40 | 200 | Nothing to update |
| 41 | 422 | Request token user tomonidan tasdiqlanmagan |
| 42 | 405 | Request method qo‘llanmaydi |
| 43 | 502 | Backend serverga ulanish imkoni bo‘lmadi |
| 44 | 500 | ID invalid |
| 45 | 403 | User suspended |
| 46 | 503 | API maintenance holatida |
| 47 | 400 | Input invalid |

**Muhim:** `status_code=21` yoki `40` kabi holatlar HTTP `200` bilan kelishi mumkin. Faqat HTTP `200` ga qarab biznes amali bajarilgan deb xulosa qilmang; kerak bo‘lsa `success`, `status_code`, `status_message` maydonlarini ham tekshiring.

---

## 8. Image URL yig‘ish

Movie/TV/person response'lardagi `poster_path`, `backdrop_path`, `profile_path`, `logo_path` to‘liq URL emas. To‘liq URL yaratish uchun 3 qism kerak:

1. `/configuration` endpointidan `secure_base_url` yoki `base_url`.
2. Tegishli image size (`w185`, `w342`, `w500`, `original` va boshqalar); ruxsat etilgan o‘lchamlar ham `/configuration` dan olinadi.
3. Response'dagi file path (`poster_path` va h.k.).

**Misol:**

```text
https://image.tmdb.org/t/p/w500/1E5baAaEse26fej7uHcjOgEE2t2.jpg
```

Python helper:

```python
def build_tmdb_image_url(base_url: str, size: str, file_path: str | None) -> str | None:
    if not file_path:
        return None
    return f"{base_url.rstrip('/')}/{size}/{file_path.lstrip('/')}"
```

`/images` so‘rovlarida `language` rasm natijalarini filtrlashi mumkin. Bir nechta til va til belgilanmagan rasmlarni olish uchun `include_image_language=en,null` kabi qiymat ishlatiladi. `poster_path`, `backdrop_path` va `still_path` uchun fallback xatti-harakati bir xil emas; tasvir turi va tiliga qarab natija farq qiladi.

---

## 9. Django loyihasiga integratsiya

### 9.1. Tavsiya etilgan arxitektura

```text
project/
├── config/
│   ├── settings.py
│   └── urls.py
├── integrations/
│   └── tmdb/
│       ├── __init__.py
│       ├── client.py        # HTTP client, auth, timeout, retry
│       ├── exceptions.py    # TMDB xatolari
│       └── services.py      # Endpointlar uchun service metodlari
└── movies/
    ├── __init__.py
    ├── views.py             # DRF views
    ├── serializers.py       # Query parametr validatsiyasi
    └── urls.py
```

HTTP chaqiruvlar `client.py` ichida, TMDB biznes metodlari `services.py` ichida, Django/DRF transport qatlami esa `views.py` ichida qolishi kerak. View ichida to‘g‘ridan-to‘g‘ri `requests.get()` chaqirish tavsiya qilinmaydi.

### 9.2. O‘rnatish

```bash
pip install Django djangorestframework requests python-dotenv
```

### 9.3. Environment sozlamalari

`.env`:

```env
TMDB_BASE_URL=https://api.themoviedb.org/3
TMDB_ACCESS_TOKEN=YOUR_TMDB_API_READ_ACCESS_TOKEN
TMDB_TIMEOUT=15
TMDB_DEFAULT_LANGUAGE=en-US
```

`settings.py`:

```python
import os
from dotenv import load_dotenv

load_dotenv()

TMDB_BASE_URL = os.getenv("TMDB_BASE_URL", "https://api.themoviedb.org/3")
TMDB_ACCESS_TOKEN = os.getenv("TMDB_ACCESS_TOKEN", "")
TMDB_TIMEOUT = float(os.getenv("TMDB_TIMEOUT", "15"))
TMDB_DEFAULT_LANGUAGE = os.getenv("TMDB_DEFAULT_LANGUAGE", "en-US")

if not TMDB_ACCESS_TOKEN:
    # Production'da deployment validation orqali majburiy qiling.
    pass
```

`.env` faylini `.gitignore` ichiga qo‘shing. Production'da secret manager yoki hosting platformasining environment variables tizimidan foydalaning.

### 9.4. Exception class

`integrations/tmdb/exceptions.py`:

```python
class TMDBAPIError(Exception):
    def __init__(self, http_status: int, payload: dict | list | str | None = None):
        self.http_status = http_status
        self.payload = payload

        if isinstance(payload, dict):
            message = payload.get("status_message") or payload.get("message") or "TMDB API request failed"
            tmdb_code = payload.get("status_code")
        else:
            message = str(payload or "TMDB API request failed")
            tmdb_code = None

        self.tmdb_code = tmdb_code
        super().__init__(f"TMDB HTTP {http_status}: {message}")
```

### 9.5. Umumiy TMDB HTTP client

`integrations/tmdb/client.py`:

```python
from __future__ import annotations

from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from django.conf import settings

from .exceptions import TMDBAPIError


class TMDBClient:
    """TMDB v3 uchun server-side HTTP client."""

    def __init__(self) -> None:
        token = getattr(settings, "TMDB_ACCESS_TOKEN", "")
        if not token:
            raise RuntimeError("TMDB_ACCESS_TOKEN is not configured")

        self.base_url = getattr(
            settings,
            "TMDB_BASE_URL",
            "https://api.themoviedb.org/3",
        ).rstrip("/")
        self.timeout = getattr(settings, "TMDB_TIMEOUT", 15)

        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        })

        # Faqat GET xavfsiz qayta urinishlar uchun ruxsat etiladi.
        retry = Retry(
            total=3,
            connect=3,
            read=2,
            status=3,
            backoff_factor=0.5,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=frozenset({"GET"}),
            respect_retry_after_header=True,
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry)
        self.session.mount("https://", adapter)

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any] | list[Any]:
        url = f"{self.base_url}/{path.lstrip('/')}"
        headers = {}
        if json_body is not None:
            headers["Content-Type"] = "application/json"

        try:
            response = self.session.request(
                method=method.upper(),
                url=url,
                params=params,
                json=json_body,
                headers=headers,
                timeout=self.timeout,
            )
        except requests.Timeout as exc:
            raise TMDBAPIError(504, {"status_message": "TMDB request timed out"}) from exc
        except requests.RequestException as exc:
            raise TMDBAPIError(502, {"status_message": "Could not connect to TMDB"}) from exc

        try:
            payload = response.json() if response.content else {}
        except ValueError:
            payload = {"status_message": response.text[:500]}

        if not response.ok:
            raise TMDBAPIError(response.status_code, payload)

        return payload

    def get(self, path: str, params: dict[str, Any] | None = None):
        return self.request("GET", path, params=params)

    def post(self, path: str, params: dict[str, Any] | None = None, body: dict | None = None):
        return self.request("POST", path, params=params, json_body=body)

    def delete(self, path: str, params: dict[str, Any] | None = None, body: dict | None = None):
        return self.request("DELETE", path, params=params, json_body=body)
```

**Retry izohi:** GET requestlar odatda idempotent bo‘lgani uchun 429/5xx holatlarida retry qilish mumkin. `POST`/`DELETE` action'larni avtomatik qayta yubormang: birinchi so‘rov serverda bajarilgan, lekin javob yo‘lda yo‘qolgan bo‘lishi mumkin. Bunday retry duplicate yoki kutilmagan holatga olib kelishi mumkin.

### 9.6. Service layer

`integrations/tmdb/services.py`:

```python
from django.conf import settings
from .client import TMDBClient


class TMDBService:
    def __init__(self):
        self.client = TMDBClient()

    def popular_movies(self, page: int = 1, language: str | None = None):
        return self.client.get("movie/popular", {
            "page": page,
            "language": language or settings.TMDB_DEFAULT_LANGUAGE,
        })

    def search_movies(self, query: str, page: int = 1, language: str | None = None):
        return self.client.get("search/movie", {
            "query": query,
            "page": page,
            "language": language or settings.TMDB_DEFAULT_LANGUAGE,
            "include_adult": False,
        })

    def movie_details(self, movie_id: int, language: str | None = None):
        return self.client.get(f"movie/{movie_id}", {
            "language": language or settings.TMDB_DEFAULT_LANGUAGE,
            "append_to_response": "credits,videos,images",
        })

    def trending(self, media_type: str = "all", time_window: str = "week", page: int = 1):
        allowed_types = {"all", "movie", "tv", "person"}
        allowed_windows = {"day", "week"}
        if media_type not in allowed_types:
            raise ValueError("Invalid media_type")
        if time_window not in allowed_windows:
            raise ValueError("Invalid time_window")
        return self.client.get(f"trending/{media_type}/{time_window}", {"page": page})
```

### 9.7. DRF serializer — query validatsiyasi

`movies/serializers.py`:

```python
from rest_framework import serializers


class MovieListQuerySerializer(serializers.Serializer):
    page = serializers.IntegerField(min_value=1, max_value=500, required=False, default=1)
    language = serializers.CharField(max_length=10, required=False, default="en-US")


class MovieSearchQuerySerializer(MovieListQuerySerializer):
    query = serializers.CharField(required=True, allow_blank=False, max_length=200)
```

### 9.8. DRF views

`movies/views.py`:

```python
from django.core.cache import cache
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from integrations.tmdb.services import TMDBService
from integrations.tmdb.exceptions import TMDBAPIError
from .serializers import MovieListQuerySerializer, MovieSearchQuerySerializer


@api_view(["GET"])
def popular_movies(request):
    query = MovieListQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    params = query.validated_data

    cache_key = f"tmdb:popular:{params['language']}:{params['page']}"
    cached = cache.get(cache_key)
    if cached is not None:
        return Response(cached, status=status.HTTP_200_OK)

    try:
        data = TMDBService().popular_movies(**params)
    except TMDBAPIError as exc:
        return Response(
            {
                "error": "tmdb_upstream_error",
                "upstream_status": exc.http_status,
                "tmdb_code": exc.tmdb_code,
                "message": str(exc),
            },
            status=status.HTTP_502_BAD_GATEWAY,
        )

    cache.set(cache_key, data, timeout=300)
    return Response(data, status=status.HTTP_200_OK)


@api_view(["GET"])
def search_movies(request):
    query = MovieSearchQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    params = query.validated_data

    try:
        data = TMDBService().search_movies(**params)
    except TMDBAPIError as exc:
        return Response(
            {
                "error": "tmdb_upstream_error",
                "upstream_status": exc.http_status,
                "tmdb_code": exc.tmdb_code,
                "message": str(exc),
            },
            status=status.HTTP_502_BAD_GATEWAY,
        )

    return Response(data, status=status.HTTP_200_OK)
```

Yuqoridagi misolda tashqi TMDB xatosi ilovaning ichki `502` javobiga o‘girilgan. Production'da `401` yoki `429` kabi upstream holatlarni alohida ichki statusga map qilish, userga token yoki upstream raw error'larini oshkor qilmaslik mumkin. Bu mapping loyiha API contract'iga qarab belgilanadi.

### 9.9. URL routing

`movies/urls.py`:

```python
from django.urls import path
from . import views

urlpatterns = [
    path("movies/popular/", views.popular_movies, name="popular-movies"),
    path("movies/search/", views.search_movies, name="search-movies"),
]
```

`config/urls.py`:

```python
from django.urls import include, path

urlpatterns = [
    path("api/", include("movies.urls")),
]
```

Ichki backend API misollari:

```http
GET /api/movies/popular/?page=1&language=uz-UZ
GET /api/movies/search/?query=Interstellar&page=1&language=en-US
```

### 9.10. Django API response contract

Django API'da TMDB javobini o‘zgarishsiz uzatish yoki ilovaning yagona response envelope'iga o‘rash mumkin. Birinchi MVP uchun upstream JSON'ni uzatish sodda; production API'da esa ichki contract barqaror bo‘lishi uchun serializer orqali kerakli fieldlarni normalizatsiya qilish tavsiya etiladi.

Agar xatolarni `502` ga map qilsangiz, loglarda original `upstream_status` va `tmdb_code` saqlansin. Foydalanuvchiga token, header yoki maxfiy query parametrlar qaytarilmasin.

---

## 10. Tavsiya etilgan cache strategiyasi

| Ma’lumot | Boshlang‘ich TTL tavsiyasi | Sabab |
|---|---:|---|
| `/configuration` | 24 soat | Nisbatan statik konfiguratsiya |
| Genres | 12–24 soat | Kam o‘zgaradi |
| Languages/countries/timezones | 24 soat | Lookup ma’lumotlari |
| Movie/TV detail | 15–60 daqiqa | Detail va metadata yangilanishi mumkin |
| Popular/top rated/trending | 5–15 daqiqa | Reyting/trend yangilanib turadi |
| Search | 1–5 daqiqa | Bir xil query takrorlanishini kamaytiradi |
| Images/providers | 30–60 daqiqa | Provider va media asset metadatasi o‘zgarishi mumkin |
| Account/favorite/watchlist | Cache qilmaslik yoki juda qisqa | Userga tegishli holat tez o‘zgaradi |

TTL qiymatlari TMDB tomonidan belgilangan SLA emas; ular loyihaga mos boshlang‘ich tavsiyalar. User-specific javoblar cache key ichida user/session scope bilan ajratilishi shart.

## 11. Rate limiting va retry siyosati

TMDB rasmiy rate limit hujjatida legacy `40 requests / 10 seconds` limiti 2019-yil 16-dekabrda o‘chirilgani, ammo yuqori yuklamani oldini olish uchun taxminan `40 requests/second` atrofida dinamik yuqori chegara borligi aytiladi. Bu qat’iy SLA yoki doimiy kafolat emas; `429 Too Many Requests` javobiga tayyor bo‘ling.

Tavsiyalar:

- GET so‘rovlarda `429`, `500`, `502`, `503`, `504` uchun cheklangan exponential backoff ishlating.
- `Retry-After` header mavjud bo‘lsa, unga rioya qiling.
- `POST`/`DELETE` amallarini idempotency kafolatisiz avtomatik takrorlamang.
- Bir xil katalog ma’lumotlarini cache qiling.
- Pagination yoki batch importda parallel request sonini cheklang.
- `429` paytida retry storm yaratmaslik uchun jitter qo‘shing.

---

## 12. Xavfsizlik va production checklist

- [ ] `TMDB_ACCESS_TOKEN` `.env`/secret manager'da; Git'ga commit qilinmagan.
- [ ] Token hech qachon frontendga yuborilmaydi.
- [ ] HTTPS ishlatiladi.
- [ ] HTTP timeout sozlangan.
- [ ] GET va write methodlar uchun retry siyosati alohida.
- [ ] `session_id` va `guest_session_id` maxfiy ma’lumot sifatida saqlanadi.
- [ ] Request/response loglarida token va session ID maskalanadi.
- [ ] Query va path parametrlar serializer orqali validatsiya qilinadi.
- [ ] `page` qiymati 1–500 diapazonida cheklanadi.
- [ ] Sana parametrlari `YYYY-MM-DD` formatida tekshiriladi.
- [ ] `append_to_response` faqat kerakli sub-resource'lar bilan cheklanadi.
- [ ] User-specific cache key'lar bir-biridan ajratiladi.
- [ ] TMDB xizmatiga oid attribution talablariga rioya qilinadi.
- [ ] TMDB API shartlari va commercial usage talablari mahsulot ishga tushirilishidan oldin tekshiriladi.

## 13. Attribution va foydalanish talablari

TMDB FAQ sahifasiga ko‘ra, developer API'dan foydalanishda TMDB manbasi ko‘rsatilishi va TMDB logo/attribution talablariga rioya qilinishi kerak. Rasmiy ko‘rsatmada ilovaning About/Credits bo‘limida quyidagi notice'ni joylashtirish aytiladi:

> This product uses the TMDB API but is not endorsed or certified by TMDB.

TMDB API yoki metadata'dan daromad olish maqsadidagi tijorat mahsulotida foydalanishdan oldin tegishli commercial licensing talablarini TMDB bilan tekshirish kerak. Ushbu qo‘llanma yuridik maslahat emas.

## 14. Integratsiyani test qilish tartibi

1. TMDB API Read Access Token'ni backend environment'ga kiriting.
2. `GET /authentication` orqali credential validligini tekshiring.
3. `GET /movie/popular?page=1&language=en-US` bilan birinchi katalog so‘rovini bajaring.
4. `GET /search/movie?query=...` orqali qidiruvni tekshiring.
5. Qidiruv natijasidagi `id` bilan `GET /movie/{movie_id}` ni chaqiring.
6. `append_to_response=credits,videos,images` bilan birlashtirilgan detail'ni tekshiring.
7. `/configuration` dan image base URL va size'larni olib, `poster_path` ni to‘liq URL'ga yig‘ing.
8. Noto‘g‘ri token, invalid ID va noto‘g‘ri page bilan error handling'ni tekshiring.
9. Faqat user-account funksiyasi kerak bo‘lsa, request token → TMDB approval → session ID oqimini ishga tushiring.
10. Production oldidan rate limit, cache, attribution va token secret saqlashni tekshiring.

### Asosiy smoke-test cURL so‘rovlari

**API key tekshirish:**

```bash
curl --request GET \
  --url 'https://api.themoviedb.org/3/authentication' \
  --header 'Authorization: Bearer YOUR_TMDB_ACCESS_TOKEN' \
  --header 'accept: application/json'
```

**Popular movies:**

```bash
curl --request GET \
  --url 'https://api.themoviedb.org/3/movie/popular?language=en-US&page=1' \
  --header 'Authorization: Bearer YOUR_TMDB_ACCESS_TOKEN' \
  --header 'accept: application/json'
```

**Movie detail + append:**

```bash
curl --request GET \
  --url 'https://api.themoviedb.org/3/movie/550?language=en-US&append_to_response=credits,videos,images' \
  --header 'Authorization: Bearer YOUR_TMDB_ACCESS_TOKEN' \
  --header 'accept: application/json'
```

**Search:**

```bash
curl --request GET \
  --url 'https://api.themoviedb.org/3/search/movie?query=Inception&include_adult=false&language=en-US&page=1' \
  --header 'Authorization: Bearer YOUR_TMDB_ACCESS_TOKEN' \
  --header 'accept: application/json'
```

---

## 15. Rasmiy manbalar

1. Berilgan Postman hujjati: <https://documenter.getpostman.com/view/10974610/SzezbrGj#authentication>
2. TMDB v3 OpenAPI JSON (to‘liq machine-readable endpoint/schema manbasi): <https://developer.themoviedb.org/openapi/tmdb-api.json>
3. TMDB Getting Started: <https://developer.themoviedb.org/docs/getting-started>
4. Application authentication: <https://developer.themoviedb.org/docs/authentication-application>
5. User session ID workflow: <https://developer.themoviedb.org/reference/authentication-how-do-i-generate-a-session-id>
6. Errors and status codes: <https://developer.themoviedb.org/docs/errors>
7. Rate limiting: <https://developer.themoviedb.org/docs/rate-limiting>
8. Finding Data: <https://developer.themoviedb.org/docs/finding-data>
9. Append To Response: <https://developer.themoviedb.org/docs/append-to-response>
10. Image URL basics: <https://developer.themoviedb.org/docs/image-basics>
11. Image languages: <https://developer.themoviedb.org/docs/image-languages>
12. TMDB FAQ / attribution: <https://developer.themoviedb.org/docs/faq>

---

**Hujjat holati:** TMDB v3 integratsiya qo‘llanmasi. Rasmiy OpenAPI spetsifikatsiyasi yangilanishi bilan endpoint parametrlari va response schema'lari o‘zgarishi mumkin; development va release oldidan yuqoridagi OpenAPI manbasi bilan qayta solishtiring.
