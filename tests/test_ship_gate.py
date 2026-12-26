import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from swiftui_ship_gate.cli import main, to_sarif  # noqa: E402
from swiftui_ship_gate.png_check import inspect_app_icon_png  # noqa: E402
from swiftui_ship_gate.rules import scan_project  # noqa: E402


def make_minimal_png(width: int, height: int, color_type: int) -> bytes:
    """Create a valid PNG with IHDR + empty IDAT + IEND (no Pillow required)."""
    sig = b"\x89PNG\r\n\x1a\n"

    def chunk(ctype: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    idat = zlib.compress(b"\x00\x00\x00\x00")
    return sig + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


class TestSwiftUIShipGate(unittest.TestCase):
    def test_png_icon_opaque_vs_alpha(self):
        with tempfile.TemporaryDirectory() as tmp:
            ok_icon = Path(tmp) / "ok.png"
            ok_icon.write_bytes(make_minimal_png(1024, 1024, 2))  # RGB opaque
            res_ok = inspect_app_icon_png(ok_icon)
            self.assertTrue(res_ok.ok)

            alpha_icon = Path(tmp) / "alpha.png"
            alpha_icon.write_bytes(make_minimal_png(1024, 1024, 6))  # RGBA
            res_alpha = inspect_app_icon_png(alpha_icon)
            self.assertFalse(res_alpha.ok)
            self.assertTrue(res_alpha.has_alpha)

            small_icon = Path(tmp) / "small.png"
            small_icon.write_bytes(make_minimal_png(512, 512, 2))
            self.assertFalse(inspect_app_icon_png(small_icon).ok)

    def test_clean_swiftui_project_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "PrivacyInfo.xcprivacy").write_text("<plist></plist>", encoding="utf-8")
            icon_dir = root / "Assets.xcassets" / "AppIcon.appiconset"
            icon_dir.mkdir(parents=True)
            (icon_dir / "AppIcon.png").write_bytes(make_minimal_png(1024, 1024, 2))

            (root / "App.swift").write_text(
                """
                import SwiftUI
                import StoreKit
                import AuthenticationServices

                struct PaywallView: View {
                    var body: some View {
                        VStack {
                            Color.black.ignoresSafeArea(.top)
                            Button("Restore Purchases") { Task { try? await AppStore.sync() } }
                            Link("Privacy Policy", destination: URL(string: "https://acme.example/privacy")!)
                            Link("Terms of Use", destination: URL(string: "https://acme.example/terms")!)
                            Button("Delete Account") { deleteAccount() }
                        }
                        .task { for await _ in Transaction.updates {} }
                    }
                    func deleteAccount() {}
                }
                """,
                encoding="utf-8",
            )

            rep = scan_project(root)
            self.assertEqual(rep["status"], "PASS", rep)
            self.assertEqual(rep["errorCount"], 0)
            self.assertEqual(main([str(root), "--format", "json"]), 0)

    def test_buggy_project_triggers_rules_and_sarif(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            icon_dir = root / "Assets.xcassets" / "AppIcon.appiconset"
            icon_dir.mkdir(parents=True)
            (icon_dir / "AppIcon.png").write_bytes(make_minimal_png(1024, 1024, 6))  # RGBA

            fake_token = "sk-" + "test" + "0123456789abcdefghij"
            (root / "BadView.swift").write_text(
                f"""
                import SwiftUI
                import StoreKit
                import AuthenticationServices
                import StripeSDK

                struct BadView: View {{
                    let key = "{fake_token}"
                    var body: some View {{
                        VStack {{
                            Text("Lorem ipsum")
                        }}.ignoresSafeArea(.top)
                        .background(LinearGradient(colors: [.purple, .blue], startPoint: .top, endPoint: .bottom))
                    }}
                }}
                """,
                encoding="utf-8",
            )

            rep = scan_project(root)
            self.assertEqual(rep["status"], "FAIL")
            rule_ids = {f["rule_id"] for f in rep["findings"]}
            for expected in (
                "IOS-ICON-ALPHA",
                "IOS-STOREKIT-UPDATES",
                "IOS-STOREKIT-RESTORE",
                "IOS-STOREKIT-LEGAL",
                "IOS-EXT-PAYMENT",
                "IOS-AUTH-DELETE",
                "IOS-ISLAND-CLIP",
                "IOS-PLACEHOLDER-SLOP",
                "IOS-SECURITY-HYGIENE",
            ):
                self.assertIn(expected, rule_ids, f"Missing expected rule {expected}")

            sarif = to_sarif(rep)
            self.assertEqual(sarif["version"], "2.1.0")
            self.assertGreaterEqual(len(sarif["runs"][0]["results"]), 9)
            self.assertEqual(main([str(root)]), 1)

            # Verify --ignore works
            rep_ignored = scan_project(root, ignored_rules={"IOS-ICON-ALPHA", "IOS-EXT-PAYMENT"})
            ignored_ids = {f["rule_id"] for f in rep_ignored["findings"]}
            self.assertNotIn("IOS-ICON-ALPHA", ignored_ids)
            self.assertNotIn("IOS-EXT-PAYMENT", ignored_ids)


if __name__ == "__main__":
    unittest.main()
