"""Owner-required invariants for the selective 0.2.0 integration, without game data."""
import hashlib
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class Preservation(unittest.TestCase):
    def test_virtual_view_is_the_exact_main_implementation(self):
        data = (ROOT / 'android/app/src/main/java/dev/nxnative/android/TouchControls.java').read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         '78d061c6b3447a325ae75dc542290cf8ecfad36181d6efa2dcf23ee1057b5306')

    def test_native_virtual_input_is_the_exact_main_implementation(self):
        for name, marker, digest in (
            ('input_map.h', '// ---------- On-screen controls ----------',
             'bbfc65618cfde2870a4959deb21be86f7a3f1a131a0ca2980f514e3aa6742932'),
            ('input_map.c', 'static void add(nxin_touch',
             '29b359fedf16ea7e826bb36db7f5124a7a94267ccc35fb70a0bef3db460ad7cd'),
        ):
            with self.subTest(name=name):
                text = (ROOT / 'dm/host/android' / name).read_text()
                self.assertEqual(hashlib.sha256(text[text.index(marker):].encode()).hexdigest(), digest)

    def test_new_virtual_system_is_absent(self):
        java = ROOT / 'android/app/src/main/java'
        self.assertFalse((java / 'dev/peanuts/touch').exists())
        for name in ('TouchPage', 'TouchEditor', 'ControlsPainter', 'TouchColors', 'StickFloat'):
            self.assertFalse((java / 'dev/nxnative/android' / (name + '.java')).exists(), name)
        manifest = (ROOT / 'android/app/src/main/AndroidManifest.xml').read_text()
        for name in ('TouchPage', 'TouchEditor', 'TouchColors'):
            self.assertNotIn('android:name=".' + name + '"', manifest)
        for source in java.rglob('*.java'):
            self.assertNotIn('dev.peanuts.touch', source.read_text(), str(source.relative_to(ROOT)))

    def test_android12_identity_and_permanent_signing(self):
        workflow = (ROOT / '.github/workflows/android-apk.yml').read_text()
        for required in ('min_sdk=31', '-PnxMinSdk="$min_sdk"', 'app_id=peanutsapi31', '-PnxAppId="$app_id"',
                         'PEANUTS_KEYSTORE_B64', 'PEANUTS_KEYSTORE_PASSWORD',
                         '482ff0be91435830db6b1b2fc68f8836326ddb18c01d0da0f3486bb8e4fe1bfc'):
            self.assertIn(required, workflow)
        self.assertIn('-PnxVersion=0.2.2 ', workflow)
        self.assertNotIn('integration/upstream-0.2.0', workflow)

    def test_prepare_columns_follow_the_official_schema(self):
        gradle = (ROOT / 'android/app/build.gradle').read_text()
        profile = (ROOT / 'android/app/src/main/java/dev/nxnative/android/Profile.java').read_text()
        self.assertIn('opModeOf(g), codeOf(g), ueMallocOf(g)', gradle)
        self.assertIn('fpsLockOf(g), drsFloorOf(g), onlinePlayOf(g),', gradle)
        self.assertIn('p.shaderPartial = c.length > 57 && c[57].equals("partial")', profile)
        self.assertIn('p.fullScanConfig = c.length > 58 ? c[58] : ""', profile)


if __name__ == '__main__':
    unittest.main()
