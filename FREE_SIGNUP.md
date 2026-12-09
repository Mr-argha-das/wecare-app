# Free Account Creation (payment gates band)

**Requirement:** nurse ya patient ko account banane ke liye pay na karna pade.

**Backend bilkul nahi chhua.** `/payments/*` endpoints waise ke waise live hain —
app bas onboarding par unhe call nahi karta.

---

## Ek hi switch

`lib/config/feature_flags.dart`

```dart
const bool kRequireOnboardingPayment = false;   // abhi: FREE
```

`true` karte hi purana paid behaviour **poora** wapas aa jata hai. Razorpay ka
koi code delete nahi kiya gaya.

Flag `const` hai, isliye release build me payment wali branches
**tree-shake** ho jati hain — APK me wo raasta rehta hi nahi.

---

## Kaun se 5 gates band hue

| # | File | Pehle | Ab |
|---|---|---|---|
| 1 | `features/duty/nurse_consent_page.dart` | "Submit & Pay" → confirmation dialog → Razorpay subscription fee | Signature submit → seedha **Login** |
| 2 | `features/duty/dashboard_page.dart` | `GET /payments/my-status`, `paid != true` → nurse ko payment screen par force | Check skip, nurse **seedha dashboard** |
| 3 | `features/pataint/patain.profile.dart` | Same check → patient profile block | Profile **turant load** |
| 4 | `features/duty/pataint_term.dart` | **"Pay ₹199 & Accept"** → `createOrder2()` | **"Accept & Continue"** → patient profile |
| 5 | `core/bootstrap/splash_page.dart` | Purana adhoora payment resume → har baar Razorpay screen | Pending entry **clear**, resume nahi |

`features/auth/joining_fee_screen.dart` pehle se poora commented-out tha — koi change nahi.

---

## Ab ka flow

**Nurse**
```
Login → "APPLY FOR JOB" → form + documents
  → POST /nurse/self-signup            (public endpoint, free)
  → Consent page: terms + signature
  → Submit                              ← koi payment nahi
  → Login → Dashboard                   ← koi payment check nahi
```

**Patient**
```
Login (OTP) → Profile                   ← koi payment check nahi
Terms page (agar khule) → "Accept & Continue"
```

---

## Dhyan dene wali baat

Nurse ka account ab bhi **admin approval** par depend karta hai
(`digital_signature_verify`). Wo payment se alag cheez hai aur chhui nahi gayi —
approval se pehle login par "Verification pending" message aata rahega.

Agar backend khud kahin `paid` check karta ho (jaise koi API 403 de), to wo
app se theek nahi hoga — uske liye backend change chahiye hoga. Abhi tak aisa
koi gate nahi mila.
