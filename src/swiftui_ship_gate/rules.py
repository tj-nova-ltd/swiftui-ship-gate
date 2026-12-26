"""Static pre-submission rules mapped to Apple App Review Guidelines & Xcode checks."""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .png_check import inspect_app_icon_png

SKIP_PARTS = {"DerivedData", ".build", ".git", "Pods", "Carthage", "node_modules", ".swiftpm"}

WEBVIEW_RE = re.compile(r"\b(WKWebView|UIWebView|Capacitor|Cordova|CAPBridgeViewController)\b")
EXT_PAY_RE = re.compile(r"\b(StripeSDK|StripePaymentSheet|STPPayment|PayPalCheckout|BraintreeCore)\b")
SLOP_GRAD_RE = re.compile(r"LinearGradient\([^)]*(\.purple\s*,\s*\.blue|\.blue\s*,\s*\.purple)", re.S)
PLACEHOLDER_RE = re.compile(r"\b(Lorem\s+ipsum|Coming\s+Soon|example\.com)\b", re.I)
TODO_RE = re.compile(r"//\s*(TODO|FIXME|HACK)\b")
TOP_IGNORE_RE = re.compile(r"\.(?:ignoresSafeArea\([^)]*\.top|edgesIgnoringSafeArea\(\s*\.(?:top|all))")
BG_SAFE_PREFIX_RE = re.compile(
    r"(?:\bColor\b|\bLinearGradient\b|\bRadialGradient\b|\bAngularGradient\b|\bImage\b|\bRectangle\b|\bMaterial\b|background|Canvas|Map)",
    re.I,
)
SECRET_RE = re.compile(r"\b(sk-[A-Za-z0-9_\-]{20,}|AIza[0-9A-Za-z_\-]{30,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b")
INSECURE_HTTP_RE = re.compile(r'http://(?!localhost\b|127\.0\.0\.1\b|0\.0\.0\.0\b|schemas\.|www\.w3\.org|apple\.com/DTDs)[a-zA-Z0-9.-]+')


@dataclass
class Finding:
    rule_id: str
    severity: str  # "error" | "warn"
    guideline: str
    message: str
    remediation: str
    file: str = ""
    line: int = 1

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_config_ignores(proj_dir: Path) -> set[str]:
    cfg = proj_dir / ".shipgate.json"
    if not cfg.is_file():
        return set()
    try:
        data = json.loads(cfg.read_text(encoding="utf-8"))
        return {str(x).upper() for x in data.get("ignore", [])}
    except Exception:
        return set()


def _is_skipped(path: Path) -> bool:
    return any(part in SKIP_PARTS for part in path.parts)


def scan_project(proj_dir: Path, ignored_rules: set[str] | None = None) -> dict[str, Any]:
    root = proj_dir.resolve()
    ignores = {r.upper() for r in (ignored_rules or set())} | load_config_ignores(root)

    swift_files = sorted(p for p in root.rglob("*.swift") if not _is_skipped(p))
    findings: list[Finding] = []
    passed: list[str] = []

    def emit(f: Finding) -> None:
        if f.rule_id.upper() not in ignores:
            findings.append(f)

    uses_storekit = False
    has_tx_updates = False
    has_restore = False
    has_legal_links = False
    uses_auth = False
    has_delete_account = False

    for sf in swift_files:
        txt = sf.read_text(encoding="utf-8", errors="replace")
        rel = str(sf.relative_to(root)).replace("\\", "/")
        lines = txt.splitlines()

        if "import StoreKit" in txt:
            uses_storekit = True
        if "Transaction.updates" in txt:
            has_tx_updates = True
        if any(tok in txt for tok in ("AppStore.sync", "Restore Purchases", "restorePurchases")):
            has_restore = True
        if "privacy" in txt.lower() and ("terms" in txt.lower() or "eula" in txt.lower()):
            has_legal_links = True
        if any(tok in txt for tok in ("import AuthenticationServices", "ASAuthorizationAppleIDButton", "SignInWithAppleButton")):
            uses_auth = True
        if re.search(r"Delete\s+Account|deleteAccount|revokeToken", txt, re.I):
            has_delete_account = True

        # Per-file checks
        for lineno, line in enumerate(lines, start=1):
            stripped = line.strip()
            if stripped.startswith("//"):
                if TODO_RE.search(stripped):
                    emit(Finding(
                        "IOS-PLACEHOLDER-SLOP", "warn", "Guideline 2.1",
                        f"Unresolved developer comment ({stripped[:60]})",
                        "Resolve or remove TODO/FIXME/HACK comments before submission.",
                        rel, lineno,
                    ))
                continue

            if WEBVIEW_RE.search(line):
                emit(Finding(
                    "IOS-WEBVIEW-WRAPPER", "warn", "Guideline 4.2",
                    "WebView/hybrid wrapper symbol detected in SwiftUI target",
                    "Ensure the app delivers native iOS functionality beyond repackaging a web site.",
                    rel, lineno,
                ))
            if EXT_PAY_RE.search(line):
                emit(Finding(
                    "IOS-EXT-PAYMENT", "error", "Guideline 3.1.1",
                    "Third-party payment SDK reference found in iOS target",
                    "Use Apple StoreKit 2 In-App Purchase for digital goods and subscriptions on iOS.",
                    rel, lineno,
                ))
            if PLACEHOLDER_RE.search(line):
                emit(Finding(
                    "IOS-PLACEHOLDER-SLOP", "error", "Guideline 2.1",
                    f"Placeholder text detected: {PLACEHOLDER_RE.search(line).group(0)}",
                    "Replace placeholder strings with production copy before App Review.",
                    rel, lineno,
                ))
            if SECRET_RE.search(line):
                emit(Finding(
                    "IOS-SECURITY-HYGIENE", "error", "Security / OWASP M1",
                    "Possible hardcoded API key or token detected in Swift source",
                    "Move secrets to a server proxy or secure runtime configuration.",
                    rel, lineno,
                ))
            if INSECURE_HTTP_RE.search(line):
                emit(Finding(
                    "IOS-SECURITY-HYGIENE", "warn", "App Transport Security",
                    "Cleartext non-localhost http:// URL found in Swift source",
                    "Upgrade endpoint to https:// to satisfy App Transport Security (ATS).",
                    rel, lineno,
                ))
            if TOP_IGNORE_RE.search(line):
                ctx = " ".join(lines[max(0, lineno - 3) : lineno])
                if not BG_SAFE_PREFIX_RE.search(ctx):
                    emit(Finding(
                        "IOS-ISLAND-CLIP", "error", "HIG Dynamic Island",
                        "Non-background view ignores top safe area; risks clipping under the 59pt Dynamic Island",
                        "Restrict .ignoresSafeArea(.top) strictly to background layers and keep interactive headers inside safe area.",
                        rel, lineno,
                    ))

        if SLOP_GRAD_RE.search(txt):
            emit(Finding(
                "IOS-PLACEHOLDER-SLOP", "warn", "HIG Visual Craft",
                "Generic purple-to-blue LinearGradient detected",
                "Use a deliberate, brand-grounded palette with verified contrast instead of default purple-blue gradients.",
                rel, 1,
            ))

    # Cross-file StoreKit 2 checks
    if uses_storekit:
        if not has_tx_updates:
            emit(Finding(
                "IOS-STOREKIT-UPDATES", "error", "StoreKit 2 Best Practice",
                "StoreKit imported without a Transaction.updates listener",
                "Attach a detached Task listening to Transaction.updates at app launch so renewals and Ask-to-Buy complete reliably.",
            ))
        if not has_restore:
            emit(Finding(
                "IOS-STOREKIT-RESTORE", "error", "Guideline 3.1.1",
                "StoreKit imported without a visible Restore Purchases / AppStore.sync() flow",
                "Provide a Restore Purchases button invoking AppStore.sync().",
            ))
        if not has_legal_links:
            emit(Finding(
                "IOS-STOREKIT-LEGAL", "error", "Guideline 3.1.2",
                "StoreKit paywall detected without Privacy Policy and Terms/EULA links",
                "Include functional links to both Privacy Policy and Terms of Use (EULA) near purchase buttons.",
            ))
        if has_tx_updates and has_restore and has_legal_links:
            passed.append("StoreKit 2 compliance (Transaction.updates + Restore Purchases + Legal links)")

    # Guideline 5.1.1(v) Delete Account check
    if uses_auth:
        if not has_delete_account:
            emit(Finding(
                "IOS-AUTH-DELETE", "error", "Guideline 5.1.1(v)",
                "Authentication / Sign in with Apple found without an in-app Delete Account flow",
                "Apps supporting account creation MUST allow users to initiate permanent account deletion inside the app.",
            ))
        else:
            passed.append("Guideline 5.1.1(v) Delete Account flow detected")

    # AppIcon ITMS-90717 check
    icons = [p for p in root.rglob("*.png") if "appiconset" in str(p).lower() and not _is_skipped(p)]
    if icons:
        all_icons_ok = True
        for icon in icons:
            res = inspect_app_icon_png(icon)
            rel_ic = str(icon.relative_to(root)).replace("\\", "/")
            if not res.ok:
                all_icons_ok = False
                emit(Finding(
                    "IOS-ICON-ALPHA", "error", "ITMS-90717",
                    f"{rel_ic}: {res.reason}",
                    "Flatten the 1024x1024 AppIcon PNG to opaque 8-bit RGB (remove alpha channel).",
                    rel_ic, 1,
                ))
        if all_icons_ok:
            passed.append(f"AppIcon ITMS-90717 check ({len(icons)} opaque 1024x1024 RGB icon(s))")
    else:
        emit(Finding(
            "IOS-ICON-ALPHA", "warn", "ITMS-90717",
            "No Assets.xcassets/AppIcon.appiconset/*.png file found",
            "Add a 1024x1024 opaque RGB AppIcon PNG inside AppIcon.appiconset.",
        ))

    # Privacy manifest check
    manifests = [p for p in root.rglob("PrivacyInfo.xcprivacy") if not _is_skipped(p)]
    if manifests:
        passed.append(f"Privacy Manifest present ({manifests[0].name})")
    else:
        emit(Finding(
            "IOS-SECURITY-HYGIENE", "warn", "ITMS-91053",
            "No PrivacyInfo.xcprivacy file found in repository",
            "Add a PrivacyInfo.xcprivacy manifest declaring Required Reason APIs used by your app.",
        ))

    errors = [f for f in findings if f.severity == "error"]
    warns = [f for f in findings if f.severity == "warn"]
    return {
        "project": root.name,
        "swiftFilesScanned": len(swift_files),
        "errorCount": len(errors),
        "warnCount": len(warns),
        "passed": passed,
        "findings": [f.to_dict() for f in findings],
        "status": "PASS" if len(errors) == 0 else "FAIL",
    }
