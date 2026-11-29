# API va business-flow auditi

**Tekshiruv sanasi:** 2026-11-28  
**Qamrov:** CinemaLife frontend, Nginx gateway, Event service, OMDb featured/search/detail oqimlari. Tekshiruvlar read-only HTTP so‘rovlar, Django/Nginx loglari va brauzer konsoli orqali bajarildi. POST/PATCH/DELETE bilan ma’lumot o‘zgartirilmadi.

## Bajarilgan ishlar

- Frontend API so‘rovlari markaziy Axios instance orqali yuboriladi. Development rejimida har javob uchun method/URL/status, response header’lari va body log qilinadi; xatoda HTTP response bo‘lmasa network/timeout holati ham ko‘rsatiladi. Logdan token, parol va shaxsiy ma’lumotlarga o‘xshash qiymatlar redakt qilinadi. `X-Request-ID` gateway loglari bilan moslashtirishga yordam beradi.
- Film showcase uchun 20 ta film OMDb’dan olinadi. Saytga film nomi yoki posterini qo‘lda kiritish talab qilinmaydi. Natijalar olti soat cache qilinadi; parallel cold fetch bir process ichida lock bilan bitta batchga tushiriladi.
- Home sahifada featured film va screening so‘rovlarida loading/error holatlari ko‘rsatiladi. Search sahifasi dastlab featured filmlarni ko‘rsatadi; foydalanuvchi qidirishga majbur emas. Invalid IMDb ID xatosi UI’da API qaytargan maydon xabari bilan ko‘rsatiladi.
- Draft o‘chirilgandan keyin katalogni qayta yuklashda yuz beradigan xato ham ushlanadigan qilindi.

## Tirik gateway javoblari

Barqaror holatda `http://localhost:8000` orqali qayta so‘raldi. JSON endpoint’lar `Content-Type: application/json` va `X-Request-ID` qaytardi.

| Endpoint | HTTP | Body kuzatuvi | Xulosa |
|---|---:|---|---|
| `GET /api/movies/featured/` | 200 | `results` ichida 20 film; JSON, poster URL’lar mavjud | Showcase ishlayapti |
| `GET /api/movies/search/?query=interstellar` | 200 | 10 natija, `page=1` | Qidiruv endpoint ishlayapti |
| `GET /api/events/` | 200 | 6 ta PUBLISHED screening | Ishlayapti, lekin bittasi muddati o‘tgan (quyida) |
| `GET /api/venues/` | 200 | 2 venue | Ishlayapti |
| `GET /api/bookings/` | 200 | `status: scaffold`, “Business API is not implemented in Phase 0.” | HTTP 200 chalg‘itadi; booking flow ishlamaydi |
| `GET /api/payments/` | 200 | `status: scaffold`, Phase 0 xabari | To‘lov flow ishlamaydi |
| `GET /api/tickets/` | 200 | `status: scaffold`, Phase 0 xabari | Ticket flow ishlamaydi |
| `GET /api/movies/search/` (query yo‘q) | 400 | `{"query":"Enter a movie title to search OMDb."}` | Kutilgan validatsiya xatosi |
| `GET /api/movies/invalid/` | 400 | `movie_id` maydoni IMDb ID formatini tushuntiradi | Kutilgan validatsiya xatosi; UI xabarni ko‘rsatadi |
| `GET /api/movies/tt9999999/` | 502 | OMDb `Response=False`, `Error="Error getting data."`; backend vaqtinchalik katalog xatosi JSON’ini beradi | Provider noaniq xato qaytargani uchun 502; haqiqiy provider outage’dan ajratib bo‘lmaydi |
| `GET /api/auth/profile/` (token yo‘q) | 401 | Authentication credentials talab qilinadi; `WWW-Authenticate: Bearer` | Himoyalangan endpoint uchun kutilgan javob |
| `GET /api/inventory/seats/?event_id=<mavjud event>` | 200 | 60 ta seat, holatlari JSON’da | Mavjud event uchun ishlaydi |
| `GET /api/inventory/seats/?event_id=<mavjud bo‘lmagan event>` | 200 | `[]` | Bo‘sh seat xaritasi; UI bo‘sh holatni ko‘rsatishi lozim |
| `OPTIONS /api/movies/featured/` | 204 | Bo‘sh body; CORS ruxsat header’lari, `X-Request-ID` expose qilingan | Brauzer preflight’i o‘tdi |

## Gateway va log tahlili

Dastlabki tekshiruvda movie endpoint’lari 404 va `text/html` qaytargan. Nginx logi so‘rovni upstream’ga uzatmay, `/etc/nginx/html/api/movies/.../index.html` qidirganini ko‘rsatdi. Gateway container’dagi konfiguratsiya eskirgan edi. Gateway’ni va bog‘liq frontend/event-service’ni rebuild/recreate qilgandan so‘ng featured/search/detail so‘rovlari 200 JSON qaytardi.

So‘nggi qayta yaratish vaqtida gateway logida upstream `Connection refused` bilan qisqa 502’lar bor; ayni paytda event-service hali ishga tushish/migratsiya jarayonida bo‘lgan. Gateway logida bir request `499` (mijoz so‘rovni bekor qilgan) ham bor. Xuddi shu oxirgi loglarda service ishga tushgach `/api/movies/featured/` va `/api/events/` 200 bo‘lgan. Yakuniy alohida live probe ham featured 20 film, search, events, venues 200 ekanini tasdiqladi. Shu sababli bu 502’lar restart oynasiga tegishli, lekin deploy/restart paytida frontend retry yoki gateway readiness nazorati yo‘qligi sabab foydalanuvchi xato ko‘rishi mumkin.

Frontend brauzer logida 200 javoblar uchun status/header/body, invalid ID uchun 400 header/body qayd etildi. React development `StrictMode` birinchi effect’larni ikki marta ishga tushiradi: development logida `/api/events/` va featured so‘rovlarining juft yozuvlari kuzatildi. Bu dev rejimiga xos; backend cache-miss lock’i takroriy cold OMDb batchini cheklaydi. Brauzer sahifasi so‘rov tugashidan oldin o‘zgartirilganda 499 bo‘lishi mumkin.

## Business-flow muammolari

1. **Checkout to‘liq ishlamaydi.** Booking, payment, ticket endpoint’lari “scaffold” body bilan 200 beradi; haqiqiy reservation/payment/ticket biznes mantiqi implementatsiya qilinmagan. UI’dagi checkout hozir demo/local oqim. Bu release blocker: foydalanuvchi haqiqiy chipta sotib ololmaydi. Scaffold endpoint’lar kelajakda `501 Not Implemented` yoki aniq capability javobi qaytarishi kerak.
2. **Muddati o‘tgan screening ko‘rinmoqda.** `GET /api/events/` ichida `Taxi Driver`, `event_date=2026-11-11`, `status=PUBLISHED` qaytdi, audit sanasi 2026-11-28. Public listing’dan o‘tgan screening’ni chiqarib tashlash yoki statusini yakunlangan deb belgilash kerak.
3. **OMDb valid ID, ammo mavjud bo‘lmagan film xatosi noaniq.** `tt9999999` uchun provider “Error getting data.” qaytardi; hozir bu 502. OMDb xatosi aniq not-found deb ajrata olmaguncha 404 deb ko‘rsatish xavfli.
4. **Restart paytida gateway upstream’ga ulanishi tayyor bo‘lmasligi mumkin.** So‘rovlar restart oynasida 502/499 ko‘rgan. Readiness asosidagi startup tartibi va kerak bo‘lsa qisqa retry ko‘rib chiqilsin.

## Response format va kuzatuv

- JSON API javoblarida `Content-Type: application/json`, gateway `X-Request-ID` beradi; CORS bu header’ni browser JS’ga ochadi.
- Validatsiya 400 va auth 401 JSON body bilan keladi. OMDb/gateway xatolari frontend’da Axios `error.response.status`, response headers va body orqali ko‘rinadi. Network uzilishi holatida HTTP response bo‘lmasligi ham logger’da alohida yoziladi.
- Axios interceptor/logging `import.meta.env.DEV` bilan cheklangan; production browser console’ga har bir API body yozilmaydi.

## Yakun

OMDb’dan 20 filmli showcase, film qidiruv/detail, event/venue/seat read oqimlari va gateway routing yakuniy tekshiruvda javob berdi. Response diagnostikasi Axios’da markazlashtirildi. CinemaLife’ning haqiqiy booking → payment → ticket oqimi esa backend scaffold holatida; bu API auditida aniqlangan eng katta funksional uzilish.

## 2026-11-28: OMDb demo xarid oqimi

Keyingi o‘zgarishda eski lokal kino fixture’lari frontend’dan olib tashlandi va DB’dagi 6 ta lokal seans hamda inventory DB’dagi 300 seat yozuvi o‘chirildi. 2 ta venue qoldi. Qayta tekshiruv: `GET /api/events/` → 200 JSON `[]`, Event DB → 0 event, Inventory DB → 0 seat. Bu ma’lumotlar saytning mijozlar ko‘radigan demo seanslari sifatida ishlatilmaydi.

`/events` endi OMDb featured ro‘yxatidagi 20 filmni demo screening sifatida chiqaradi. Har birida namuna sana, venue/hall, UZS narx va 8×10 seat xaritasi mavjud; seat tanlash, checkout va booking faqat brauzer localStorage/sessionStorage’da demo sifatida saqlanadi. Haqiqiy backend reservation/payments yaratilmaydi. Checkout guest rejimida ham ishlaydi. Demo payment ko‘rinishida `···· 4242` karta preview bor, karta ma’lumoti so‘ralmaydi; demo tasdiqlangach local ticket `DEMO_PAID` deb belgilanadi va “payment approved” sahifasi ochiladi.

`/about` sahifasida OMDb posterlari bilan YouTube embed orqali to‘rtta treyler bor: The Shawshank Redemption, The Dark Knight, Inception va Pulp Fiction. Har treyler yonida mos OMDb filmiga demo seat tanlash havolasi mavjud.

Browser tekshiruvi: 20 ta OMDb screening ko‘rindi; birinchi film uchun 74 ta available seat, demo checkout’da narx va demo card ko‘rindi; to‘lovni bosganda `DEMO PAYMENT APPROVED` ticket ochildi. About sahifasida 4 video frame, 4 film nomi/posteri va 4 demo-booking havolasi chiqdi. Vite build muvaffaqiyatli. YouTube embed’lar player ichida tashqi kontent; ijro qurilma/browser va YouTube mavjudligiga bog‘liq.

## 2026-11-28: EventDetail runtime tuzatishi

`EventDetail` komponentidan `authenticated` prop olib tashlangach, seat-map izohidagi eski ternary shart qolib ketgan edi. Shu sabab `/events/demo-...` sahifasi render vaqtida `ReferenceError: authenticated is not defined` bilan yiqilgan. Izoh demo oqimiga mos, login talab qilmaydigan matnga almashtirildi. Qayta build green; fresh browser load’da 80 seat, 74 available seat, seat select → `/payment` va demo payment summary render bo‘ldi. `onUpdate-profile` callback source’da izlanib topilmadi; u eski bundle/HMR holati bo‘lishi mumkin. Frontend image qayta build/recreate qilindi.
