"""Resume a shared job in another APK without discarding its completed shader library."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/ondevice/java/dev/nxnative/android'


def method(text, signature):
    start = text.rfind('\n', 0, text.index(signature)) + 1
    brace = text.index('{', text.index(signature))
    depth = 1
    for end in range(brace + 1, len(text)):
        depth += (text[end] == '{') - (text[end] == '}')
        if not depth: return text[start:end + 1]
    raise AssertionError(signature)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class ForeignPackResume(unittest.TestCase):
    def test_real_job_retarget_and_missing_output_checks(self):
        source = (SRC / 'Job.java').read_text()
        methods = '\n'.join(method(source, s) for s in (
            'synchronized boolean rehomePack(', 'synchronized File pack()', 'synchronized File shaderCache()',
            'static boolean isNew(', 'synchronized boolean ownsPack()', 'synchronized void pack(File',
            'synchronized String adopted()', 'synchronized java.util.List<String> dropMissing()'))
        java = '''package dev.nxnative.android;
import java.io.*;
import java.nio.file.*;
import java.util.*;

final class JSONException extends Exception { private static final long serialVersionUID = 1L; }
final class JSONObject {
 final Map<String,Object> values = new HashMap<>();
 JSONObject put(String k,Object v) throws JSONException { values.put(k,v); return this; }
 Object remove(String k) { return values.remove(k); }
 JSONObject getJSONObject(String k) throws JSONException { return (JSONObject)values.get(k); }
 String optString(String k) { return optString(k, ""); }
 String optString(String k,String fallback) { return values.containsKey(k) ? (String)values.get(k) : fallback; }
 boolean optBoolean(String k,boolean fallback) { return values.containsKey(k) ? (Boolean)values.get(k) : fallback; }
}
final class BuildConfig { static final String NX_DMSH_VK_CHAIN = "same-chain"; }
final class Pack { static boolean guestVulkan(String title) { return false; } }
final class Job {
 final JSONObject o = new JSONObject(); final File work;
 static final String TITLE = "0100F00DF00D0000";
 static final String[] STEPS = {"identify","rewrite","split","shaders","pack"};
 static final int REWRITE = 1, SHADERS = 3, PACK = 4;
 static final int[][] USES = {null,{PACK},null,{PACK},null};
 Job(File work,File old) throws Exception {
  this.work=work; o.put("pack",old.getPath()).put("own_pack",true).put("apk",new JSONObject().put("split_source","same-source"));
  JSONObject steps=new JSONObject();o.put("steps",steps);
  for(String s:STEPS)steps.put(s,new JSONObject().put("state","done").put("done",50618).put("total",50618));
 }
 File dir() { return work; }
 String titleId() { return TITLE; }
 String stepState(String step) { try { return o.getJSONObject("steps").getJSONObject(step).optString("state"); } catch(JSONException e) { throw new IllegalStateException(e); } }
 java.util.List<String> codeModules() { return Arrays.asList("main","sdk"); }
 METHODS
}
public final class ResumeCheck {
 static final String CURRENT = "test.experimental", PREVIOUS = "test.consolidated";
 static void require(boolean ok,String label) { if(!ok)throw new AssertionError(label); }
 static File pack(File root,String owner) { return new File(root,"Android/data/"+owner+"/files/packs/"+Job.TITLE); }
 static void write(File file,String content) throws IOException { file.getParentFile().mkdirs();Files.write(file.toPath(),content.getBytes(java.nio.charset.StandardCharsets.UTF_8)); }
 static void pathCases(File root) {
  File old=pack(root,PREVIOUS), current=pack(root,CURRENT);
  require(JobPackPaths.foreignAppPack(old,CURRENT,Job.TITLE),"foreign private pack detected");
  for(File file:Arrays.asList(current,new File(root,"shared/packs/"+Job.TITLE),new File(old,"nested"),
      new File(root,"Android/media/"+PREVIOUS+"/files/packs/"+Job.TITLE),
      new File(root,"Android/data/"+PREVIOUS+"/files/custom/"+Job.TITLE),
      new File(root,"Android/data/"+PREVIOUS+"/files/packs/OTHER")))
   require(!JobPackPaths.foreignAppPack(file,CURRENT,Job.TITLE),"custom/current/unrelated path preserved: "+file);
 }
 static void resume(File root) throws Exception {
  File old=pack(root,PREVIOUS), target=pack(root,CURRENT), work=new File(root,"work/ondevice");
  File oldKey=new File(old,"main.android.key");write(oldKey,"old-app-owned");
  File library=new File(work,"lib/v-same-chain/dmsh_vk.lib");write(library,"completed-library");
  Job j=new Job(work,old);Object stamp=j.o.values.get("apk"), shaderStep=j.o.getJSONObject("steps").getJSONObject("shaders");
  require(j.rehomePack(CURRENT,()->target),"stale job retargeted");
  require(j.pack().equals(target),"pack uses current destination");
  require(j.stepState("rewrite").equals("pending") && j.stepState("pack").equals("pending"),"only destination outputs redone");
  require(j.stepState("identify").equals("done") && j.stepState("split").equals("done") && j.stepState("shaders").equals("done"),"completed independent work retained");
  require(j.o.values.get("apk")==stamp && j.o.getJSONObject("steps").getJSONObject("shaders")==shaderStep,"stamps and shader progress untouched");
  require(j.dropMissing().isEmpty(),"no shader redo after retargeting");
  require(Outputs.libraryComplete(j.shaderCache(),"same-chain"),"existing library still selected");
  require(Files.readString(library.toPath()).equals("completed-library") && Files.readString(oldKey.toPath()).equals("old-app-owned"),"no library or old app data modified");
  require(!j.rehomePack(CURRENT,()->{throw new AssertionError("second resume changed destination");}),"idempotent");
  Job incomplete=new Job(new File(root,"incomplete/ondevice"),old);
  incomplete.rehomePack(CURRENT,()->target);
  require(incomplete.dropMissing().equals(Collections.singletonList("shaders")),"missing library still rebuilt");
  Job inherited=new Job(work,old);inherited.o.put("shader_cache",new File(old,"shaders").getPath());
  inherited.rehomePack(CURRENT,()->target);
  require(inherited.shaderCache().equals(new File(work,"lib")) && inherited.dropMissing().isEmpty(),"foreign cache falls back to completed local library");
  for(String type:Arrays.asList("shared","current","not-owned","adopted")) {
   File original=type.equals("shared") ? new File(root,"manual/pack") : type.equals("current") ? target : old;
   Job unchanged=new Job(work,original);
   if(type.equals("not-owned"))unchanged.o.put("own_pack",false);
   if(type.equals("adopted"))unchanged.o.put("adopted",old.getPath());
   require(!unchanged.rehomePack(CURRENT,()->{throw new AssertionError("unrelated job queried destination: "+type);}),"unrelated job unchanged");
   require(unchanged.pack().equals(original) && unchanged.stepState("rewrite").equals("done"),"unrelated job states retained");
  }
  Job invalid=new Job(work,old);
  try { invalid.rehomePack(CURRENT,()->old);throw new AssertionError("foreign target accepted"); }
  catch(IllegalArgumentException expected) { require(invalid.pack().equals(old) && invalid.stepState("rewrite").equals("done"),"invalid destination makes no mutation"); }
 }
 public static void main(String[] args) throws Exception { File root=new File(args[0]);pathCases(root);resume(root);System.out.println("resume cases passed"); }
}
'''.replace('METHODS', methods)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            file = root / 'ResumeCheck.java'; file.write_text(java)
            result = subprocess.run(['javac', '-d', str(root), str(file), str(SRC / 'JobPackPaths.java'), str(SRC / 'Outputs.java')], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run(['java', '-cp', str(root), 'dev.nxnative.android.ResumeCheck', str(root / 'run')], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('resume cases passed', result.stdout)

    def test_migration_precedes_recovery_and_output_checks(self):
        source = (SRC / 'PackService.java').read_text()
        work = source[source.index('private void work()'):source.index('private void finished(')]
        migration = work.index('j.rehomePack(')
        self.assertLess(migration, work.index('recoverFullScan(j)'))
        self.assertLess(migration, work.index('j.apkChanged()'))
        self.assertLess(migration, work.index('dropMissing(j, "before it goes on")'))
        self.assertIn('save(j, true)', work[migration:work.index('dropOtherSplitScans(j)')])


if __name__ == '__main__': unittest.main()
