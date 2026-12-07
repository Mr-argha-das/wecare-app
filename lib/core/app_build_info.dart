/// =====================================================================
///  BUILD IDENTITY
///
///  Ye values app ke andar dikhti hain (dashboard ke neeche-daayein corner
///  me chhota badge), taaki turant pata chale ki phone par kaun sa build
///  chal raha hai. "Naya APK install kiya par purana app khul raha hai"
///  wali confusion isi se khatam hoti hai.
///
///  ⚠️ Ye pubspec.yaml ke `version:` ke saath match hone chahiye.
///     CI ("Verify build identity" step) ise automatically check karta hai
///     aur mismatch par build FAIL kar deta hai - isliye haath se badalna
///     bhoolne par bhi galat number ship nahi hoga.
/// =====================================================================
library;

/// pubspec.yaml ke `version:` ka pehla hissa (versionName).
const String kAppVersion = '1.2.2';

/// pubspec.yaml ke `version:` ka `+` ke baad wala hissa (versionCode).
const int kAppBuildNumber = 13;

/// UI me dikhane ke liye short label, jaise `v1.2.2 (13)`.
const String kAppBuildLabel = 'v$kAppVersion ($kAppBuildNumber)';
