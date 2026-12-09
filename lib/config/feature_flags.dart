/// =====================================================================
///  FEATURE FLAGS
/// =====================================================================

/// Kya account banate waqt / app use karne se pehle payment zaroori hai?
///
/// `false` (abhi): **Nurse aur Patient dono free me account bana sakte hain.**
/// Signup, login aur profile - kahin bhi Razorpay screen nahi aayegi.
///
/// `true`: purana behaviour wapas aa jayega -
///   * Nurse  -> consent page par "Submit & Pay" (subscription fee)
///   * Nurse  -> dashboard khulne se pehle `/payments/my-status` check
///   * Patient-> profile khulne se pehle `/payments/my-status` check
///   * Patient-> terms page par "Pay Rs.199 & Accept"
///   * Splash -> adhoora payment resume karna
///
/// ⚠️ Razorpay ka code **delete nahi kiya gaya** - sirf in gates ke peeche
/// kar diya gaya hai. Dubara chaalu karna ho to bas ye ek value `true`
/// kar dein, aur kuch badalne ki zaroorat nahi.
///
/// Backend par koi change nahi kiya gaya. `/payments/*` endpoints
/// waise ke waise live hain - app bas onboarding par unhe call nahi karta.
const bool kRequireOnboardingPayment = false;
