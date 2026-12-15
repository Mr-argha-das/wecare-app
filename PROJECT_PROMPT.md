# WeCare HMS — Master Context Prompt

> **Ye file kya hai?**
> Ye ek *copy-paste prompt* hai. Kisi bhi AI (ChatGPT / Claude / Cursor / Copilot) ko
> poora project samjhana ho — "app kya hai, backend kya hai, kis cheez par bana hai,
> kaise kaam karta hai, kahan kya rakha hai" — to **poori file uthakar paste kar dijiye**,
> aur neeche apna asli sawaal likh dijiye.
>
> AI ko phir project ka A-to-Z pata hoga aur wo andaaza lagana band kar dega.
>
> **Last verified:** 5 October 2026 · app `v1.3.1+15` (build-16) · backend live on `wecarehhcs.in`
> **Rule:** jab bhi version, endpoint ya flow badle — is file ko bhi update karein.

---

## 0. INSTRUCTION TO THE AI READING THIS

You are an engineer joining the **WeCare HMS** project. Everything below is verified
ground truth, read directly from the two source repositories and the live OpenAPI
schema. Use it as your single source of context.

Hard rules for you:

1. **Do not invent endpoints, field names, package names, or file paths.** If something
   is not in this document, say "not documented here" and ask, or read the actual file.
2. Section 12 lists landmines that have already cost this project real build failures.
   Read it before proposing changes.
3. The Flutter app ships to real nurses on real Android phones. Prefer small, flag-gated,
   reversible changes over refactors.
4. The backend is **live in production with real patient data**. Never propose a
   destructive migration without a backup step first.
5. Answer in the language the user writes in (they usually write Hinglish).

---

## 1. WHAT THE PRODUCT IS

**WeCare HHCS** (Home Health Care Services) is a **hospital / home-nursing management
system** for an Indian healthcare operator.

The business: patients (usually elderly or bed-ridden, at home) are assigned nurses and
caretakers. Nurses visit or stay on duty, record vitals and daily notes, mark attendance
with face recognition + GPS, and get paid monthly. Doctors review patients and prescribe.
Admins run everything from a web panel. Relatives get read-only visibility.

It is **two products sharing one backend**:

| Surface | Who uses it | Tech |
|---|---|---|
| **Mobile app** (Android) | Nurse, Patient, Doctor, Staff, Relative | Flutter |
| **Admin web panel** | Office / operations team | Server-rendered Jinja pages inside the same FastAPI app |

---

## 2. SYSTEM MAP

```
┌────────────────────────┐        ┌──────────────────────────────────────┐
│  Flutter Android app   │        │  Browser (admin team)                │
│  com.wecare.newapp     │        │  /admin/* Jinja pages, cookie auth   │
└───────────┬────────────┘        └──────────────────┬───────────────────┘
            │ HTTPS + Bearer JWT                     │ HTTPS + access_token cookie
            └──────────────────┬─────────────────────┘
                               ▼
                  ┌──────────────────────────────┐
                  │  FastAPI  https://wecarehhcs.in │
                  │  271 routes · MongoEngine ODM   │
                  └───────────────┬──────────────┘
                                  │
          ┌────────────┬──────────┴──────────┬───────────────┬─────────────┐
          ▼            ▼                     ▼               ▼             ▼
   MongoDB Atlas   Razorpay            Firebase (FCM)    DigiKey /      SMS OTP
   db: hms_db10    payments            push notifs       Aadhaar KYC    provider
```

---

## 3. REPOSITORIES, ENVIRONMENTS, URLS

| Thing | Value |
|---|---|
| App repo | `github.com/Mr-argha-das/wecare-app` — **PUBLIC**, default branch `main` |
| Flutter package name | `healthcare` (pubspec `name:`) |
| Android applicationId | `com.wecare.newapp` |
| Backend repo | `github.com/Mr-argha-das/fcm_hms` — **PUBLIC**, branch `main` |
| Backend live URL | `https://wecarehhcs.in` |
| OpenAPI schema | `https://wecarehhcs.in/openapi.json` (Swagger UI is **disabled**: `docs_url=None`) |
| Admin panel | `https://wecarehhcs.in/admin/login` |
| Database | MongoDB Atlas, database **`hms_db10`** |
| Current release | build-16 · `v1.3.1` · versionCode `15` |

> ⚠️ **The published backend source is behind production.** `fcm_hms` is a 2026-09-24
> snapshot. The live server has a **face-attendance module (`/nurse/face/*`) that exists
> in no branch of the repo**. Those four endpoints are verified only from the live
> OpenAPI schema. Treat `fcm_hms` as "mostly accurate, but not complete".

---

## 4. TECH STACK (exact versions)

### Mobile — Flutter

* Dart SDK constraint `^3.8.1`; **CI builds with Flutter `3.47.9` (pinned, see §12)**
* State management: **Riverpod** (`flutter_riverpod ^3.2.0`), `ProviderScope` at root
* HTTP: plain `http ^1.6.0` — **no Dio, no Retrofit, no codegen**
* 87 Dart files, ~18,600 lines

| Package | Version | Used for |
|---|---|---|
| `flutter_riverpod` | ^3.2.0 | state |
| `http` | ^1.6.0 | all API calls |
| `shared_preferences` | ^2.5.4 | token, role, user id, pending payment |
| `firebase_core` / `firebase_messaging` | ^4.4.0 / ^16.1.1 | push |
| `flutter_local_notifications` | ^20.0.0 | foreground notification display |
| `geolocator` | ^14.0.2 | GPS for attendance punch |
| `permission_handler` | ^12.0.1 | runtime permissions |
| `image_picker` | ^1.2.1 | camera — **face capture uses this, not the `camera` plugin** |
| `local_auth` | ^3.0.0 | biometric app lock |
| `razorpay_flutter` | ^1.4.0 | payments |
| `file_picker` | ^8.0.0 | document upload |
| `flutter_html` | ^3.0.0 | rendering About-Us / T&C HTML from the API |
| `fl_chart` | ^1.1.1 | weekly work graph |
| `flutter_background_service` | ^5.0.1 | background location ping |
| `url_launcher`, `intl`, `cupertino_icons`, `flutter_localizations` | — | misc |

Assets: `assets/media/` only. Dev deps: `flutter_lints ^6.0.0`.

### Backend — Python / FastAPI

* **FastAPI 0.128.0**, Uvicorn, Jinja2 templates for the admin panel
* ODM: **MongoEngine** (`Document` classes) — *not* Motor, *not* Beanie, so **all DB calls are synchronous**
* Auth: `python-jose` JWT (HS256) + `passlib` `pbkdf2_sha256`
* `firebase_admin 7.1.0` (FCM), `razorpay`, `cloudinary`, `boto3`, `geopy`
* `opencv-python 4.13.0.92` is in `requirements.txt` — the face module's footprint
* Also present: `openpyxl` (Excel export), `reportlab`/PDF for payslips & consent PDFs

---

## 5. THE FLUTTER APP

### 5.1 Folder map (`lib/`)

```
lib/
├─ main.dart                     app bootstrap: Firebase, FCM, local notifs, MaterialApp
├─ firebase_options.dart         generated FlutterFire config
├─ routes/app_routes.dart        9 named routes
├─ config/
│   ├─ api.dart                  baseUrl + Razorpay order endpoints
│   └─ feature_flags.dart        kRequireOnboardingPayment  ← the free-signup switch
├─ core/
│   ├─ app_build_info.dart       kAppVersion / kAppBuildNumber / kAppBuildLabel
│   ├─ bootstrap/splash_page.dart  decides the first screen from saved role
│   ├─ network/
│   │   ├─ base.dart             const baseUrlApi
│   │   └─ api_client.dart       static get/post/put/delete/uploadFile + error mapping
│   ├─ storage/
│   │   ├─ token_storage.dart    access_token / user_role / user_id
│   │   └─ payment_storage.dart  resumable half-finished payment
│   ├─ theme/
│   │   ├─ app_theme.dart        AppTheme — colours + full ThemeData
│   │   └─ responsive_app_frame.dart  wraps every screen, caps width on tablets
│   ├─ lang/                     app_strings.dart + language_provider.dart (built, NOT wired up)
│   └─ utils/                    app_access, app_message, date_utils, regis.dart (dead)
├─ features/
│   ├─ attendance/   8 files  — face enroll, punch, history, cards  (v1.2.x–1.3.x work)
│   ├─ auth/         9 files  — login, OTP, password update, T&C, privacy, about
│   ├─ duty/        21 files  — nurse dashboard + profile + consent + visits + signup
│   ├─ patient/      7 files  — patient-side dashboard, vitals, notes
│   ├─ pataint/      4 files  — (sic, misspelled folder) patient profile, equipment, complaints
│   ├─ doctor/       5 files  — doctor home, patient list, prescribe
│   ├─ staff/        4 files  — staff apply + profile
│   ├─ sos/          4 files  — SOS trigger + search
│   └─ payment/      1 file   — Razorpay verification screen
├─ services/razorpay_service.dart
└─ shared/           models/staff_model.dart, widgets/app_button.dart
```

> Two folders mean "patient": **`features/patient/`** and **`features/pataint/`** (typo,
> both alive). Don't "fix" the name casually — imports all over the app point at it.

### 5.2 Bootstrap & routing

`main()` → `WidgetsFlutterBinding.ensureInitialized()` → `Firebase.initializeApp()` →
register background FCM handler → `runApp(ProviderScope(child: HospitalApp()))`.

`HospitalApp` is a `StatefulWidget` that in `initState` requests notification permission,
logs the FCM token, listens to `onMessage` and shows a local notification on channel
`high_importance_channel`.

`MaterialApp`: `theme: AppTheme.lightTheme`, `themeMode: ThemeMode.light` (dark mode is
declared but forced off), `builder: ResponsiveAppFrame`, `navigatorKey: appNavigatorKey`
(global, so services can navigate without context).

Named routes (`AppRoutes`):

| Constant | Path | Screen |
|---|---|---|
| `root` | `/` | `SplashPage` |
| `login` | `/login` | `LoginPage` |
| `otp` | `/otp` | `OtpPage` |
| `dashboard` | `/dashboard` | `DashboardPage` (nurse) |
| `patientsList` | `/patients-list` | `PatientsPage` |
| `apply` | `/apply` | `StaffApplyPage` |
| `profile` | `/profile` | `StaffProfilePage` |
| `visits` | `/visits` | `VisitPage` |
| `sos` | `/sos` | `SOSPage` |
| `nurseSignup` | `/nurse-self-signup` | `NurseSelfSignupPage` |

Everything else is pushed with `MaterialPageRoute` directly — the named-route table is
only a partial map of the app.

**Splash decides the entry screen** from `TokenStorage.getRole()`:
`DOCTOR → DoctorHome`, `NURSE → /dashboard`, `PATIENT → patient profile`,
else → a generic home; no token → `/login`. It also resumes an interrupted payment
(only when `kRequireOnboardingPayment == true`).

### 5.3 Networking

`ApiClient` (`lib/core/network/api_client.dart`) — all-static, no instances:

```dart
ApiClient.get(path)                // adds "Authorization: Bearer <token>"
ApiClient.getWithoutTokern(path)   // (sic) public GET
ApiClient.post(path, body)         // JSON
ApiClient.postNoLog(path, body)    // same, but doesn't log the body (used for base64 images)
ApiClient.put(path, body)
ApiClient.delete(path, body)
ApiClient.uploadFile(path, File, folder: "documents")   // multipart → /upload/file
```

* Base URL comes from `lib/core/network/base.dart` → `const String baseUrlApi = "https://wecarehhcs.in"`.
* **The base URL is duplicated** in `lib/config/api.dart` (`const String baseUrl`). Both
  are `const`, so **you cannot switch environments at runtime** — change the constant and
  rebuild, or point DNS somewhere else.
* `_handleError(res)` maps status codes to user-readable messages and surfaces them
  through `apiErrorText`; 401 clears the token and bounces to login.

### 5.4 Local storage (`SharedPreferences`)

| Key | Written by | Meaning |
|---|---|---|
| `access_token` | login / OTP verify | JWT, sent as Bearer on every call |
| `user_role` | login | `ADMIN` / `NURSE` / `DOCTOR` / `PATIENT` / `RELATIVE` / `STAFF` |
| `user_id` | login | Mongo id of the `User` |
| (payment keys) | `PaymentStorage` | half-finished Razorpay order, for resume |

There is **no refresh-token flow**. The JWT lives 24 h; after that the user logs in again.

### 5.5 Theme & UI conventions

`AppTheme` (**not** `AppColors` — common mistake) exposes:

```dart
primary      0xFF176B5B   // deep teal, the brand colour
primarylight 0xFFEAF6F2   // note the lowercase "l"
primarySoft  0xFFF0F8F6
secondary    0xFF153B5B
accent       0xFFF2A65A
bg           0xFFF5F8F7
surface      Colors.white
danger       0xFFD64545
success      0xFF23815B
textPrimary  0xFF15241F
textSecondary 0xFF63716C
```

House style: cards radius **22** with border `0xFFE5ECE9`; buttons radius **16**,
min height **54**; inputs border `0xFFDCE6E2`. Use `Color.withOpacity(...)`
(the codebase predates `withValues`).

`ResponsiveAppFrame` wraps every route so the UI stays phone-width on tablets.

### 5.6 Build identity & feature flags

`lib/core/app_build_info.dart` holds `kAppVersion = '1.3.1'` and `kAppBuildNumber = 15`,
rendered as a small badge in the dashboard corner (`v1.3.1 (15)`).

> **These must equal `pubspec.yaml`'s `version: 1.3.1+15`.** CI has a "Verify build
> identity" step that fails the build on mismatch. The badge exists so that
> "I installed the new APK but see the old app" can be settled in one glance.

`lib/config/feature_flags.dart`:

```dart
const bool kRequireOnboardingPayment = false;   // false = nurse & patient sign up FREE
```

Flip to `true` to restore the paid onboarding flow. See §8.

### 5.7 Android configuration

* `applicationId = "com.wecare.newapp"`; compile/min/target SDK come from the Flutter plugin
* Manifest permissions: `INTERNET`, `ACCESS_FINE_LOCATION`, **`ACCESS_COARSE_LOCATION`**,
  `CAMERA`, `USE_BIOMETRIC`, `USE_FINGERPRINT`, `POST_NOTIFICATIONS`
* `android/app/build.gradle.kts` pins `force("com.razorpay:checkout:1.6.41")` and disables
  dynamic-version caching — **do not remove, see §12**
* Signing: PKCS12 keystore (file named `.jks`), alias `upload`, RSA 2048, valid to 2053

---

## 6. APP FEATURES, A → Z, BY ROLE

### 6.1 Everyone — authentication

Two ways in:

1. **Phone + OTP** — `POST /auth/send-otp` → `POST /auth/verify-otp`.
   Real OTPs go through an external SMS provider; `core/test_accounts.py` defines test
   phone numbers that accept a fixed `TEST_OTP` (handy for store review / QA).
2. **Phone + password** — `POST /auth/login-password` (admins, doctors, and nurses who
   set a password).

Both return a JWT; app stores token + role + id and routes by role.
Other auth endpoints: `GET /auth/me`, `POST /auth/update-password`, `POST /auth/logout`,
`DELETE /auth/delete-account` (Play Store requirement), admin block/unblock.

Static content screens, all HTML fetched from the API and rendered with `flutter_html`:
About Us, Terms & Conditions, Privacy Policy.

### 6.2 Nurse (the biggest surface — `features/duty/` + `features/attendance/`)

* **Self signup** — `NurseSelfSignupPage` (`lib/features/duty/register.dart`,
  route `/nurse-self-signup`) → `POST /nurse/self-signup`. No auth needed.
  Multi-step: personal details, documents, Aadhaar, bank details, photo.
  Afterwards `GET/PUT /nurse/self-signup/me|update`.
  ⚠️ `lib/core/utils/regis.dart` is a **dead duplicate** of this page — ignore it.
* **Consent** — `nurse_consent_page.dart` → `GET /nurse/consent/status`,
  `POST /nurse/consent/sign`. Captures shift type, duty hours, salary, payment mode,
  salary date, three acceptance checkboxes and a **drawn signature image**; the backend
  renders a consent PDF.
  An admin must still verify (`digital_signature_verify`) before the nurse is fully active.
* **Dashboard** (`dashboard_page.dart` + `dashboard_model/_service.dart`) — profile
  header, attendance card, action cards, active visits, weekly work graph (`fl_chart`).
* **Duty & visits** — `GET /nurse/duty/current|status`, `POST /nurse/duty/check-in|check-out`,
  `/nurse/visit`, `/nurse/visits/{id}/complete`, `GET /nurse/nurse/visits`.
* **Live location** — `POST /nurse/location/update`, pushed periodically
  (`flutter_background_service`); admin watches `/admin/duty/live`.
* **Patients under care** — `GET /nurse/patients`, `/nurse/patients/{id}`,
  notes (`/notes`), vitals (`/vitals`, `/vital-details`), medications (`/medications`).
* **Face attendance** — see §7.
* **Salary** — `GET /nurse/salary/my`, `POST /nurse/salary/advance-request`;
  payslip PDFs from `/api/nurse/salary/*`.
* **App lock** — `auth_lock_service.dart` + `biometric_auth.dart` (`local_auth`).
* **Language switcher** — `lang/mainLangChang.dart` exists; the localization delegates in
  `main.dart` are **commented out**, so the app is effectively English-only today.

### 6.3 Patient (`features/patient/` and `features/pataint/`)

* Profile — `GET /patient/profile/view`, `PUT /patient/profile/update`
* Terms acceptance (`pataint_term.dart`) — historically the ₹199 gate, now flag-gated
* Vitals history — `GET /patient/vitals/history`; entry screen for nurses
* Daily notes — `GET /patient/note/list`
* Medications — `GET /patient/medication/list`
* Documents — add / update / delete on `/patient/me/*-document`
* Equipment — browse `GET /equipment/equipment-getall`, request `POST /equipment/request-equipment`
* Complaints — `POST /admin/complaint/create`, `GET /admin/complaint/my-complaints`
* Nurse list — `GET /patient/nurses/list`

### 6.4 Doctor (`features/doctor/`)

Home, patient list (`GET /doctor/my-patients`, `/doctor/patients`), patient details,
profile edit (`GET /doctor/profile/me`, `PUT /doctor/profile/update`), and prescribing
(`POST /patient/doctor/prescribe-from-master`, `/doctor/doctor/prescribe-medicine`).
Visits: `/doctor/visit/start|complete|history/{patient_id}`.

### 6.5 Staff (`features/staff/`)

Apply (`/staff/apply`), profile (`GET|PUT /staff/profile`), complaints view.
Backend also has staff attendance & salary (`/admin/staff/{user_id}/attendance-salary`).

### 6.6 Relative

Backend-only for now: `POST /relative/request-access`, `GET /relative/patient-data`,
`POST /relative/upgrade-paid`. Access is scoped by `RelativeAccess.permissions`.

### 6.7 Cross-cutting

* **SOS** (`features/sos/`) — `POST /sos/trigger`; admin/doctor resolve via `/sos/admin/*`
* **Push notifications** — FCM token registered at launch; admin broadcasts via
  `/admin/send-notification` and `/notification/admin/broadcast`; in-app list `GET /notification/my`
* **Aadhaar KYC** — `/adhar/extract-aadhaar`, `/adhar/generate-otp`, `/adhar/verify-otp`
* **File upload** — everything funnels through `POST /upload/file?folder=...`,
  served back from `/uploads/...`

---

## 7. FACE ATTENDANCE — DEEP DIVE

The most recently built module (v1.2.x → v1.3.1). Files: `lib/features/attendance/`.

### Endpoints (verified from the live OpenAPI, **absent from the published backend source**)

| Method | Path | Body / query |
|---|---|---|
| GET | `/nurse/face/status` | — → `{ enrolled, ... }` |
| POST | `/nurse/face/enroll` | `EnrollRequest { images: string[] }` |
| DELETE | `/nurse/face/enroll` | — |
| POST | `/nurse/face/punch` | `PunchRequest { action*, image*, latitude?, longitude?, accuracy?, address? }` |
| GET | `/nurse/face/history?month=YYYY-MM` | — |

All require `Authorization: Bearer <jwt>`. `*` = required; a 422 returns `HTTPValidationError`.

### Enrollment UX

Dashboard → Attendance card → orange **"Face enroll karein"** banner (shown only while
`enrolled == false`; punching is disabled until enrollment is done). Or:
Quick Actions → Attendance → "Face Attendance" tab.

`face_enroll_page.dart`: **6 poses**, front camera via `image_picker` (quality 80,
maxWidth 720), oval guide overlay, an `n / 6` counter, then Submit sends all six as
`data:image/jpeg;base64,...` strings. On success the banner is replaced by a small
"Face" button.

### Punch flow — `punch_service.dart`

`runPunchFlow()` (line ~43):

1. **Capture face** (front camera, same settings as enrollment)
2. **Confirmation dialog**
3. **Resolve GPS** — `resolveCurrentPosition()` with a guard:
   `_kMaxAcceptableAccuracyMeters = 1000`. Worse than that and the user is told
   *"Precise location on karein"* instead of silently punching from 3 km away.
4. **`FaceAttendanceApi.punch(...)`**

### The `action` compatibility shim

The exact string the server expects for `action` was never confirmed, so the client
hedges. The body is sent with redundant keys:

```dart
{ 'action': <variant>, 'image': <dataUri>,
  'latitude': .., 'longitude': .., 'accuracy': ..,
  'type': <variant>, 'punch_type': <variant> }
```

with

```dart
static const _actionVariants = {
  'in':  ['in',  'punch_in',  'IN',  'PUNCH_IN',  'checkin'],
  'out': ['out', 'punch_out', 'OUT', 'PUNCH_OUT', 'checkout'],
};
static int _actionIndex = 0;   // caches the winning variant for the session
```

On failure it retries the next variant **only** when `_looksLikeActionError(e)` is true,
so unrelated errors aren't retried. **If you ever learn the real value, hard-code it and
delete the shim.**

### Android 12+ location fix (shipped in build-16)

The manifest originally declared only `ACCESS_FINE_LOCATION`. Per Android docs: *"If you
try to request only `ACCESS_FINE_LOCATION`, the system ignores the request and doesn't
grant your app either permission."* Result: **every punch died at the GPS step** on
Android 12+. Fix = declare and request **both** FINE and COARSE, plus the accuracy guard
above. Do not remove either permission.

### Related backend model

`NurseAttendance { nurse, date, check_in, check_out, method ∈ [FACE, MANUAL, BIOMETRIC] }`
— note it has **`method`, not `action`**, in the published source.

**Status:** compile ✅, signing ✅, request body matches OpenAPI ✅, error handling ✅,
Android 12+ permissions ✅ — **a real-device punch against production has never been verified.**

---

## 8. PAYMENTS & THE FREE-ONBOARDING FLAG

Razorpay is integrated both ways: `razorpay_flutter` in the app, `routes/payment.py` on
the server (`/payments/create-order`, `/create-order-pataint`, `/verify-signature`,
`/status/{order_id}`, `/my-status`, `/webhook`, `/price-joinig-add`, `/get-pataint-trnx`).
`/payments/*` is in `PUBLIC_PREFIXES`, i.e. it bypasses the admin auth middleware.

Since **build-15** the onboarding fee is **off** behind one flag. With
`kRequireOnboardingPayment = false`, these five gates are skipped:

| # | File | ~line | Gate that is skipped |
|---|---|---|---|
| 1 | `features/duty/nurse_consent_page.dart` | — | "Submit & Pay" subscription fee |
| 2 | `features/duty/dashboard_page.dart` | 58 | `/payments/my-status` check before the dashboard |
| 3 | `features/pataint/patain.profile.dart` | 113 | `/payments/my-status` check before the profile |
| 4 | `features/duty/pataint_term.dart` | 385 | "Pay ₹199 & Accept" |
| 5 | `core/bootstrap/splash_page.dart` | 33–46 | resume an interrupted payment |

No Razorpay code was deleted and **no backend change was made** — the endpoints are still
live, the app simply stops calling them during onboarding. Setting the flag to `true`
restores the old behaviour completely.

⚠️ Free signup ≠ instant access: a nurse still needs **admin approval**
(`digital_signature_verify` / `verification_status`) before being usable.

---

## 9. THE BACKEND

### 9.1 Bootstrap (`main.py`)

```python
app = FastAPI(title="Hospital Management System", docs_url=None, redoc_url=None)
init_db()                      # MongoEngine connect
app.add_middleware(CORSMiddleware, allow_origins=[...wecarehhcs.in, localhost:8000...])
```

* `PUBLIC_PREFIXES = ("/payments", "/docs", "/openapi.json")` — skipped by the auth guard
* `@app.middleware("http") admin_auth_guard` — for `/admin/*` (except `/admin/login`) it
  reads the **`access_token` cookie**, loads the user, and redirects if the user lacks the
  module permission. For non-admin paths that map to a module it also checks a Bearer
  token and returns **403** `{"detail": "You do not have permission for this module"}`.
* Static mounts: `/uploads`, `/static`, `/media`
* `create_default_admin()` from `startup.py` runs at boot
* 26 routers are included

### 9.2 Router map — 271 endpoints in the published source

| Prefix | Count | What lives there |
|---|---:|---|
| `/admin` | 95 | the server-rendered admin panel + admin-only JSON actions |
| `/nurse` | 41 | nurse profile, duty, visits, patients, consent, salary, self-signup |
| `/patient` | 33 | patient profile, notes, vitals, medications, documents, equipment |
| `/billing` | 13 | bill generate / mark-paid / download PDF |
| `/auth` | 12 | OTP, password login, me, logout, delete-account, block/unblock |
| `/doctor` | 12 | doctor profile, patients, visits, prescriptions |
| `/equipment` | 10 | equipment catalogue + requests |
| `/payments` | 8 | Razorpay |
| `/notification` | 8 | in-app + broadcast |
| `/api` | 7 | nurse salary PDFs |
| `/hospital` | 5 | hospital/branch CRUD |
| `/sos` | 5 | trigger + resolve |
| `/md` | 4 | medicine master |
| `/staff` | 4 | staff create / list / profile |
| `/adhar` | 3 | Aadhaar OCR + OTP KYC |
| `/digikey` | 3 | DigiKey token / search / details |
| `/relative` | 3 | relative access |
| `/complaint` | 2 | create / my |
| `/upload` | 1 | multipart upload |
| **plus** | 5 | `/nurse/face/*` — live only, not in the repo |

### 9.3 Auth & authorization

* `core/security.py` — `ALGORITHM = "HS256"`, `ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24`
  (24 h), `create_access_token(data, token_version)`, `pbkdf2_sha256` CryptContext.
  **`SECRET_KEY` is hard-coded in the file.**
* `core/dependencies.py` — `get_current_user` (Bearer), `get_current_user_from_cookie`
  (admin panel), `admin_required`, `role_required([...])`
* **`token_version`** on `User` is a kill-switch: bump it and every existing JWT for that
  user becomes invalid (that's how block / logout-everywhere works)
* `normalize_phone(phone)` = `phone.strip().replace("+91","").replace(" ","").replace("-","")`
  — **every phone lookup goes through this**, so store numbers in that normalized form

> 🔴 **Password hashing is currently commented out.** `routes/auth/auth.py:240` does
> `if data.password != user.password_hash:` — a plain string compare. Any user you create
> programmatically must have a **plain-text** password or login will fail. Same in
> `startup.py`. This is tech debt, not a design choice — see §12.

### 9.4 Admin panel & permission model

`core/permissions.py` defines **26 `AdminModule`s** (dashboard, users, billing, settings,
hospital, about, nurses, caretacker, self_registered, blocked_nurses, payments, equipment,
doctors, patients, visits, attendance, salary, consent, relatives, staff, leads, medicine,
sos, complaints, notifications, exports). Each has a key, label, path, icon and URL
prefixes, and a `show_in_menu` flag.

```python
def is_super_admin(user):
    return user.role == "ADMIN" and not user.admin_permissions
```

> 🪤 **Empty `admin_permissions` means FULL access.** Filling the list creates a
> *restricted* admin. Getting this backwards is the classic mistake when seeding an admin.

`module_for_path()` maps any URL to its module; `first_allowed_admin_path()` picks where to
redirect a limited admin.

### 9.5 Data model — 35 MongoEngine documents (`models.py`)

| Group | Documents |
|---|---|
| Core | `User`, `HospitalModel`, `SiteSettings`, `AboutUs`, `Lead` |
| Nurse | `NurseProfile`, `NurseLiveLocation`, `NurseDuty`, `NurseAttendance`, `NurseSalary`, `NurseConsent`, `NurseVisit` |
| Doctor | `DoctorProfile`, `DoctorVisit`, `DoctorAttendance`, `DoctorSalary` |
| Patient | `PatientProfile`, `PatientDailyNote`, `PatientVitals`, `PatientMedication`, `RelativeAccess` |
| Staff | `StaffProfile`, `StaffAttendance`, `StaffSalary` |
| Money | `PatientInvoice`, `PatientBill` + `BillItem` (embedded), `UserJoiningFees`, `AllPaymentsHistory` |
| Ops | `Complaint`, `SOSAlert`, `Notification`, `Medicine`, `EquipmentTable`, `UserEquipmentRequest` |

Key shapes:

```python
class User(Document):
    role            # ADMIN | NURSE | DOCTOR | PATIENT | RELATIVE | STAFF   (required)
    phone           # required, UNIQUE, normalized
    token           # required, default "No_token"
    password_hash   # see the plain-text warning above
    token_version   # int, default 0 — JWT kill-switch
    otp_verified, otp_session, is_active, last_login, created_at
    name, father_name, other_number, email, hospital (ref)
    admin_role_name, admin_permissions = ListField(StringField())

class NurseProfile(Document):
    user (ref)                       nurse_type
    aadhaar_front/back/number/verified
    qualification_docs[] experience_docs[] medical_docs[] police[]
    profile_photo  digital_signature  digital_signature_verify
    verification_status  police_verification_status
    bank: account_holder_name, bank_name, branch_name, account_number, ifsc_code, upi_id
    payslips[]  created_by (default "ADMIN")  created_at

class NurseDuty(Document):
    nurse (ref)  patient (ref)
    duty_type ∈ 10HR|12HR|24HR|FLEX     shift ∈ DAY|NIGHT|24_HOURS
    care_role ∈ NURSING|CARETAKER|BABY_CARETAKER
    ward room_no address  duty_start duty_end  check_in check_out
    duration_days  price_perday  is_active

class NurseAttendance(Document):
    nurse (ref)  date  check_in  check_out  method ∈ FACE|MANUAL|BIOMETRIC

class PatientVitals(Document):
    bp pulse temperature spo2 rbs
    bipap_ventilator iv_fluids suction feeding_tube
    vomit_aspirate urine stool other  recorded_at
```

### 9.6 Third-party integrations

Razorpay · Firebase Admin (FCM) · MongoDB Atlas · an SMS OTP provider ·
DigiKey API · an Aadhaar OCR/eKYC vendor · Cloudinary + boto3 (S3) available ·
geopy for distance maths · openpyxl for `/admin/export/excel`.

---

## 10. DATABASE & OPERATIONS

**MongoDB Atlas**, database **`hms_db10`**. The URI lives in `fcm_hms/core/database.py`.

This repo ships a complete ops toolkit in **`db-backup/`** (Hinglish README):

| File | Purpose |
|---|---|
| `mongo_uri.py` | resolves the URI: `MONGO_URI` env → `db-backup/mongo.env` → scrapes `core/database.py`. Masks the password in all output |
| `server_backup.py` | zero-config backup on the server → `dumps/<db>-<stamp>.json.gz`, `chmod 600`, re-reads the file to verify. `USE_MONGODUMP=yes` switches to a native archive |
| `backup.sh` / `restore.sh` | `mongodump`/`mongorestore` with `--archive --gzip`; restore merges by default, `DROP=yes` makes you type `DELETE` |
| `backup_json.py` / `restore_json.py` | pure-pymongo fallback using Extended JSON (`bson.json_util`) |
| `reset_and_create_admin.py` | **destructive.** 1) forced backup — aborts without deleting if it fails, 2) prints counts and makes you type the DB name, 3) drops every collection and inserts one super admin |
| `download_backup.py` | gets the dump onto your laptop: prints the exact `scp`/`rsync` command + sha256, `--list`, `--serve` (one-shot token link), `--tunnel` (SSH port-forward), `--diag` (why the link won't open) |

`.gitignore` excludes `db-backup/dumps/`, `*.archive.gz`, `*.json.gz`, `db-backup/mongo.env`.

### 🚨 Security debt — unresolved, treat as urgent

Both repositories are **public**, and both leak secrets:

* `fcm_hms/core/database.py` — Atlas connection string **with username and password in plain text**
* `fcm_hms/.env` — email credentials, DigiKey client id/secret, Aadhaar API keys
  (`.gitignore` has `env/` and `venv/` but **not `.env`**)
* `fcm_hms/core/config.py` — default admin phone / email / password
* `fcm_hms/core/security.py` — hard-coded JWT `SECRET_KEY`
* `wecare-app` — **`android/key.properties` and `upload-keystore.jks` are committed**.
  The upload signing key and its password are public, so anyone can sign an APK that
  Android treats as an update to this app.
* `wecare-app/android/app/google-services.json` is committed (lower risk, but noted)

Remediation order: back up the DB → rotate the Atlas password → remove `0.0.0.0/0` from
Atlas Network Access → move the URI to an env var → `git rm --cached .env` → rotate every
API key → generate a **new upload keystore** and ask Google Play for a key reset → make
the repos private. Git history keeps the old values forever, so **rotation is mandatory**;
deleting the files is not enough.

---

## 11. CI/CD & RELEASE

`.github/workflows/release.yml` on the app repo:

1. Checkout → set up Java + **Flutter pinned to `3.47.9`**
2. `flutter analyze` → `analyze-report.txt` (committed back to the branch)
3. **Verify build identity** — `app_build_info.dart` vs `pubspec.yaml`, fails on mismatch
4. Build **AAB** and **APK**, each wrapped in a 3-attempt retry loop (flaky Maven)
5. Verify the signature → `signing-report.txt`; APK facts → `apk-proof.txt`
6. Publish a GitHub Release tagged `build-<run#>` with both artifacts

Conventions:

* GitHub Actions' default shell is `bash -e {0}` — use `set +e` / `${PIPESTATUS[0]}`
  when you need a command to be allowed to fail
* `[skip ci]` in the commit message **does** suppress the branch `push:` trigger — use it
  for docs/tooling commits
* `concurrency.cancel-in-progress: true` kills in-flight runs
* A full run takes **6–9 minutes**

Release ledger: **build-16** `v1.3.1+15` (GPS fix) · build-15 `v1.3.0+14` (free onboarding)
· build-12 `v1.2.2+13` · build-10 `v1.2.1+12`.

Install troubleshooting: same `applicationId` + a different signature ⇒ Android says
**"App not installed"**. Uninstall the old build first. Then confirm the dashboard badge
reads `v1.3.1 (15)`.

---

## 12. KNOWN ISSUES, TRAPS, TECH DEBT

Read this before changing anything.

**Backend**

1. 🔴 **Password hashing is commented out** — plain-string compare in `login-password`.
   Fix properly (hash + migrate existing rows), don't half-fix.
2. 🔴 Hard-coded `SECRET_KEY`, leaked DB URI, leaked `.env` — see §10.
3. 🟡 The deployed server is **ahead of the published source** (face module). Don't
   `git pull` on the server before backing up and committing the server-only code.
4. 🟡 MongoEngine is synchronous inside async FastAPI handlers — every DB call blocks the
   event loop. Fine at current scale; it will not scale.
5. 🟡 Several endpoints are declared twice (duplicate `@router.post("/send-otp")` etc.) —
   FastAPI keeps the first; the dead ones are confusing.
6. 🟡 Typos baked into URLs: `/nurse/rzp_live_...`, `/md/admin/medicine`,
   `/patient/{isd}/view`. Renaming them breaks the shipped app.

**App**

7. 🔴 **CI Flutter must stay pinned at `3.47.9`.** Floating `stable` moves to 3.50.x which
   wants Gradle 9.3.1 — incompatible with AGP 8.11.1. Builds fail instantly.
8. 🔴 **Keep `force("com.razorpay:checkout:1.6.41")`.** Without the pin Gradle re-reads
   Maven metadata every build and the repo starts returning **HTTP 429**; two releases
   failed this way.
9. 🟡 `baseUrl` is a compile-time `const` in **two** files — no runtime env switching.
10. 🟡 `lib/core/utils/regis.dart` is a dead duplicate of the nurse signup page;
    `lib/features/auth/joining_fee_screen.dart` is **100 % commented out**.
11. 🟡 Localization is built but **not wired up** (delegates commented out in `main.dart`).
12. 🟡 The `action` value for the punch endpoint is still unverified (§7).
13. 🟡 Theme class is **`AppTheme`**, not `AppColors`; `primarylight` has a lowercase "l".
14. ⚠️ CI step ordering: the "Verify signature" step rewrites `signing-report.txt`, so any
    extra proof must be written to `apk-proof.txt` instead.

**Process**

15. `gh pr edit <n> --body ...` fails on this repo (Projects-classic GraphQL deprecation).
    Use `gh api -X PATCH repos/<owner>/<repo>/pulls/<n> -F body=@file`.
16. `gh release view --json` has no `isLatest`; promote with
    `gh release edit <tag> --prerelease=false --latest`.
17. Pushes get rejected `non-fast-forward` after a CI run commits report files back.
    Prefer `git fetch && git reset --hard origin/<branch>` over `git pull --rebase`.
    Never hand-merge `analyze-report.txt` / `signing-report.txt` — take origin's copy.

---

## 13. WORKING AGREEMENTS

* **Zero new dependencies** unless there is no alternative — the whole face-attendance
  feature was built without adding a single package.
* Risky product changes go behind a **const feature flag** (see `feature_flags.dart`),
  never behind a code deletion.
* Bump `pubspec.yaml` **and** `app_build_info.dart` together, or CI fails.
* Comments and user-facing strings in this codebase are often **Hinglish** — match the
  surrounding style rather than rewriting it.
* Any destructive DB operation must take a verified backup first and refuse to proceed if
  the backup fails (that is exactly how `reset_and_create_admin.py` behaves — copy it).
* The app has no automated tests. Verification = `flutter analyze` in CI + manual device
  checks. Be conservative.

---

## 14. QUICK REFERENCE

```
App repo        github.com/Mr-argha-das/wecare-app      (public, main)
Backend repo    github.com/Mr-argha-das/fcm_hms         (public, main)
API base        https://wecarehhcs.in
Schema          https://wecarehhcs.in/openapi.json      (Swagger UI disabled)
Admin panel     https://wecarehhcs.in/admin/login
Database        MongoDB Atlas · hms_db10
Package         healthcare   ·   applicationId com.wecare.newapp
Version         1.3.1+15  (build-16)
Roles           ADMIN · NURSE · DOCTOR · PATIENT · RELATIVE · STAFF
Auth            JWT HS256, 24 h, Bearer header (app) / access_token cookie (admin)
Super admin     role == ADMIN  AND  admin_permissions == []
Free signup     lib/config/feature_flags.dart → kRequireOnboardingPayment = false
Face endpoints  /nurse/face/{status,enroll,punch,history}
Backups         db-backup/  →  server_backup.py · download_backup.py · restore.sh
```

---

## 15. HOW TO USE THIS PROMPT

Paste everything above, then add your actual question. For example:

> *…paste this whole file…*
>
> **Task:** Nurse dashboard par ek "Aaj ki attendance" card add karna hai jo
> `/nurse/face/history?month=` se current month nikaal kar aaj ka status dikhaye.
> Riverpod use karna, koi nayi dependency nahi, aur `AppTheme` tokens hi use karna.
> Pehle plan batao, phir code.

Good tasks to give an AI with this context: adding a screen, wiring a new endpoint,
debugging a 4xx/5xx, writing a migration, reviewing a diff, or explaining an existing flow.

Tell it explicitly when something is **not** in this document — the right answer then is
"let me read the file", not a guess.

---

*Maintained in `PROJECT_PROMPT.md`. Agar app ya backend me kuch bada badle — naya endpoint,
nayi screen, version bump, flag flip — to is file me bhi wahi line update kar dijiye,
warna agli baar AI purani baat maan kar galat code likhega.*
