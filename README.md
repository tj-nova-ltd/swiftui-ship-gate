<p align="center"><img src="./assets/banner.png" alt="swiftui-ship-gate banner" width="100%" /></p>

# swiftui-ship-gate

> **Catch App Store rejections in 2 seconds before `xcodebuild archive`.**  
> Zero-dependency Python CLI, GitHub Action, SARIF Code Scanning reporter, and Agent Skill for native SwiftUI iOS apps.

[![CI](https://github.com/tj-nova-ltd/swiftui-ship-gate/actions/workflows/ci.yml/badge.svg)](https://github.com/tj-nova-ltd/swiftui-ship-gate/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/swiftui-ship-gate.svg)](https://pypi.org/project/swiftui-ship-gate/)
[![License: MIT](https://img.shields.io/badge/License-MIT-0f766e.svg)](./LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-2563eb.svg)](https://www.python.org/)

---

## Why Use `swiftui-ship-gate`?

Waiting 30 minutes for an Xcode Archive + App Store Connect upload only to get bounced by `ITMS-90717` (alpha channel in AppIcon) or rejected 48 hours later for missing **Delete Account (5.1.1(v))** or **Restore Purchases (3.1.1)** wastes days.

`swiftui-ship-gate` statically audits your SwiftUI source tree and asset catalog in ~2 seconds with **zero external dependencies** (even parses PNG `IHDR` & `tRNS` chunks in pure Python!).

---

## Rules Mapped to Apple App Review Guidelines

| Rule ID | Severity | Apple Reference | What It Catches |
|---|---|---|---|
| `IOS-ICON-ALPHA` | `error` | **ITMS-90717** | AppIcon PNG is not `1024×1024` or contains an alpha/transparency channel |
| `IOS-STOREKIT-UPDATES` | `error` | **StoreKit 2** | Imports `StoreKit` without a `Transaction.updates` launch listener |
| `IOS-STOREKIT-RESTORE` | `error` | **Guideline 3.1.1** | Uses StoreKit without a visible Restore Purchases / `AppStore.sync()` flow |
| `IOS-STOREKIT-LEGAL` | `error` | **Guideline 3.1.2** | Paywall missing Privacy Policy and Terms of Use / EULA links |
| `IOS-EXT-PAYMENT` | `error` | **Guideline 3.1.1** | Third-party Stripe/PayPal SDK embedded in an iOS digital-goods target |
| `IOS-AUTH-DELETE` | `error` | **Guideline 5.1.1(v)** | Sign in with Apple / Auth implemented without an in-app Delete Account action |
| `IOS-ISLAND-CLIP` | `error` | **HIG Dynamic Island** | Interactive non-background views calling `.ignoresSafeArea(.top)` |
| `IOS-PLACEHOLDER-SLOP` | `error` / `warn` | **Guideline 2.1** | `Lorem ipsum`, `Coming Soon`, `example.com`, generic purple-blue AI gradients, `TODO`/`FIXME` |
| `IOS-WEBVIEW-WRAPPER` | `warn` | **Guideline 4.2** | `WKWebView` / Capacitor / Cordova wrapper risk |
| `IOS-SECURITY-HYGIENE` | `error` / `warn` | **ITMS-91053 / ATS** | Hardcoded API keys, cleartext `http://` endpoints, missing `PrivacyInfo.xcprivacy` |

---

## Quick Start

```bash
pip install swiftui-ship-gate

# Run against your iOS project root
swiftui-ship-gate ./MySwiftUIApp

# Output JSON or GitHub Code Scanning SARIF 2.1.0
swiftui-ship-gate ./MySwiftUIApp --format sarif > ship-gate.sarif

# Suppress intentional rules (or add {"ignore": ["IOS-WEBVIEW-WRAPPER"]} in .shipgate.json)
swiftui-ship-gate ./MySwiftUIApp --ignore IOS-WEBVIEW-WRAPPER --strict
```

### Example Output

```text
swiftui-ship-gate v0.1.0 — MySwiftUIApp (14 Swift files scanned)
====================================================================
  [PASS]  StoreKit 2 compliance (Transaction.updates + Restore Purchases + Legal links)
  [PASS]  Guideline 5.1.1(v) Delete Account flow detected
  [ERROR] IOS-ICON-ALPHA [ITMS-90717] (Assets.xcassets/AppIcon.appiconset/AppIcon.png:1): AppIcon contains an alpha/transparency channel (color_type=6, tRNS=False); triggers ITMS-90717 rejection
          Fix: Flatten the 1024x1024 AppIcon PNG to opaque 8-bit RGB (remove alpha channel).
--------------------------------------------------------------------
Result: FAIL (1 error(s), 0 warning(s))
```

---

## GitHub Action (with Code Scanning SARIF)

```yaml
- name: Run SwiftUI Ship Gate
  uses: tj-nova-ltd/swiftui-ship-gate@main
  with:
    path: ./ios
    sarif-file: ship-gate.sarif
```

## Agent Skill (Claude Code / Cursor / Codex)

Drop [`skills/swiftui-ship-gate/SKILL.md`](./skills/swiftui-ship-gate/SKILL.md) into your `.claude/skills/` or `.agents/skills/` folder so your coding agent runs pre-submission checks automatically.

---

## License

MIT License — Copyright (c) 2026 TJ NOVA LTD. See [`LICENSE`](./LICENSE).
