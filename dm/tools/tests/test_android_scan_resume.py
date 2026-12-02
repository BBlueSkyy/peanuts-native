"""PEANUTS: Execute Job's real scanner-version/reset methods without the Android framework."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
JOB = REPO / 'android/app/src/ondevice/java/dev/nxnative/android/Job.java'


def method(text, name):
    start = text.index(name); end = text.index('{', start); depth = 1; i = end + 1
    while depth:
        depth += (text[i] == '{') - (text[i] == '}'); i += 1
    return text[start:i]


@unittest.skipUnless(shutil.which('java'), 'Java is required')
class ScanResume(unittest.TestCase):
    def test_finished_tables_and_chain_only_update(self):
        text = JOB.read_text()
        methods = '\n'.join(method(text, name) for name in (
            'static JSONObject apk()', 'synchronized boolean apkChanged()',
            'synchronized boolean splitChanged()', 'synchronized void resetChainSteps()'))
        source = r'''
import java.io.File;
import java.util.HashMap;
class ResumePolicyCheck {
    static class JSONException extends RuntimeException {}
    static class JSONObject extends HashMap<String, Object> {
        JSONObject put(String k, String v) { super.put(k,v); return this; }
        JSONObject put(String k, int v) { super.put(k,v); return this; }
        JSONObject put(String k, JSONObject v) { super.put(k,v); return this; }
        String optString(String k) { return String.valueOf(getOrDefault(k,"")); }
        JSONObject optJSONObject(String k) { return (JSONObject)get(k); }
        JSONObject getJSONObject(String k) { return (JSONObject)get(k); }
    }
    static class BuildConfig {
        static String NX_PACK_ENGINE="native", NX_DMSH_CHAIN="chain", NX_DMSH_VK_CHAIN="vk", NX_XLATE_SOURCE="xlate", NX_SPLIT_SOURCE="scan-new";
        static int VERSION_CODE=1;
    }
    static class Outputs { static boolean complete(File f) { return true; } }
    static class Job {
        JSONObject o = new JSONObject();
        static final int FIRST_CHAIN_STEP = 3;
        static final String[] STEPS = {"identify","rewrite","split","shaders","pack"};
        File dir() { return new File("."); }
        String state() { return o.optString("state"); }
METHODS
    }
    static void check(String oldScan, boolean chainOnly, boolean expectScan) {
        Job j = new Job(); JSONObject apk = Job.apk();
        if (oldScan == null) apk.remove("split_source"); else apk.put("split_source",oldScan);
        if (chainOnly) apk.put("dmsh_vk_chain","old-vk");
        JSONObject steps = new JSONObject();
        for (String s : Job.STEPS) steps.put(s,new JSONObject().put("state","done"));
        j.o.put("apk",apk).put("steps",steps).put("state","done");
        if (!j.apkChanged()) throw new AssertionError("stale job accepted");
        j.resetChainSteps();
        if (!steps.getJSONObject("split").optString("state").equals(expectScan ? "pending" : "done")) throw new AssertionError("wrong split reset");
        if (!steps.getJSONObject("rewrite").optString("state").equals("done")) throw new AssertionError("rewrite lost");
        if (!steps.getJSONObject("shaders").optString("state").equals("pending")) throw new AssertionError("translation not reset");
        if (j.apkChanged()) throw new AssertionError("new stamp not accepted");
    }
    public static void main(String[] args) {
        check(null,false,true); check("scan-old",false,true); check("scan-new",true,false);
        System.out.println("scanner resume policies passed");
    }
}
'''.replace('METHODS', methods)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'ResumePolicyCheck.java'; path.write_text(source)
            r = subprocess.run(['java', str(path)], capture_output=True, text=True)
            if 'jdk.compiler' in r.stderr and 'not' in r.stderr: self.skipTest('Java compiler module missing')
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('scanner resume policies passed', r.stdout)


if __name__ == '__main__': unittest.main()
