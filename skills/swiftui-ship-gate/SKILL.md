---
name: swiftui-ship-gate
description: Run pre-submission App Store compliance and SwiftUI static hygiene checks before running xcodebuild archive or submitting to App Store Connect.
---

# SwiftUI Ship Gate Skill

Use this skill whenever preparing an iOS SwiftUI application for TestFlight or App Store submission.

## Quick Execution
Run the zero-dependency gate against the iOS project root:
```bash
swiftui-ship-gate ./path/to/ios-project
```
For CI or structured parsing:
```bash
swiftui-ship-gate ./path/to/ios-project --format json
```

## What It Catches Before Submission
1. **ITMS-90717 AppIcon rejection**: verifies `AppIcon.appiconset/*.png` is 1024x1024 opaque 8-bit RGB with zero alpha channel.
2. **StoreKit 2 compliance (3.1.1 / 3.1.2)**: checks for `Transaction.updates`, `Restore Purchases` / `AppStore.sync()`, and Privacy/Terms links.
3. **Guideline 5.1.1(v)**: verifies apps with Sign in with Apple / Authentication also ship an in-app Delete Account flow.
4. **Dynamic Island clipping**: flags `.ignoresSafeArea(.top)` on non-background views.
5. **Security & hygiene**: flags embedded Stripe/PayPal SDKs in digital goods targets, placeholder copy (`Lorem ipsum`, `Coming Soon`), hardcoded secrets, cleartext `http://` URLs, and missing `PrivacyInfo.xcprivacy`.
