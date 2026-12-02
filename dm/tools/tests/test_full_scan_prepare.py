"""PEANUTS: execute the service's real recovery policy with a controlled pack engine."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
SERVICE = REPO / 'android/app/src/ondevice/java/dev/nxnative/android/PackService.java'


def method(text, signature):
    start = text.index(signature); pos = text.index('{', start) + 1; depth = 1
    while depth:
        depth += (text[pos] == '{') - (text[pos] == '}'); pos += 1
    return text[start:pos]


@unittest.skipUnless(shutil.which('java') and shutil.which('javac'), 'JDK required')
class PrepareRecovery(unittest.TestCase):
    def test_completed_shaders_survive_success_failure_and_interruption(self):
        text = SERVICE.read_text()
        functions = '\n'.join(method(text, signature) for signature in (
            'private static boolean fullScanRepairCandidate', 'private void recoverFullScan', 'private int validateFullScan'))
        job_text = (REPO / 'android/app/src/ondevice/java/dev/nxnative/android/Job.java').read_text()
        job_functions = '\n'.join(method(job_text, signature) for signature in (
            'synchronized boolean recoverableFullScan()', 'synchronized boolean fullScanSourceUnchanged()', 'private static boolean sourceUnchanged('))
        java = r'''
import java.io.*;
import java.nio.file.*;
class PrepareRecoveryCheck {
 static class Profile { static Profile of(String id) { return new Profile(); } boolean fullScan() { return true; } }
 static class Job {
  File root; boolean changed=false, reused=false, restarted=false, completed=true; long made=Long.MAX_VALUE;
  Job(File root) { this.root=root; }
  String titleId() { return "010044700DEB0000"; }
  String modArgs() { return ""; } boolean splitChanged() { return changed; }
  String stepState(String s) { return completed?"done":"pending"; } long created() { return made; }
  File dump() { return new File(root,"game.nup"); } File work() { return new File(root,"work"); }
JOB_METHODS
  File dir() { return root; } File pack() { return new File(root,"pack"); } long version() { return 0; }
  void reuseShaders(File f) { reused=true; }
  void resetChainSteps() { restarted=true; }
  void stepState(String s,String state) { if(s.equals("split") && state.equals("pending")) completed=false; }
  void stepProgress(String s,long d,long t,String stage) { if(d!=33147 || t!=d) throw new AssertionError("wrong preserved count"); }
 }
 static class Pack {
  static boolean problem=true; String titleId="010044700DEB0000", version="0";
  static Pack read(File f) throws IOException { return new Pack(); }
  String unfinishedModule() { return null; }
  static File libraryOf(File f) { File l=new File(f,"dmsh_vk.lib"); return l.isFile()?l:null; }
  static String libraryProblem(File f,String id) { return problem?"validation required":null; }
 }
 static class Nup { static boolean picked(File f) { return false; } }
 static class PackNative { static File repo() { return new File("."); } }
 static class BuildConfig { static String NX_DMSH_VK_CHAIN="version", NX_DMSH_VK_ABI="abi"; }
 static class PackEngine {
  static final int INTERRUPTED=130; int result=0,calls=0;
  boolean simulated() { return false; } static void setenv(String k,String v) {}
  int run(String tool,String[] argv,String log) {
   if (!tool.equals("dm/peanuts/reuse/full_scan.py") || !argv[0].equals("--recover")) throw new AssertionError("translation was requested");
   calls++; if(result==0) Pack.problem=false; return result;
  }
 }
 PackEngine engine=new PackEngine(); String stopReason=null,autoReason=null; boolean inTool;
 File getCacheDir(){return new File(".");} void stepLog(Job j,String text){} void save(Job j,boolean v){}
METHODS
 public static void main(String[] argv) throws Exception {
  File root=new File(argv[0]); new File(root,"scan-profile/010044700DEB0000").mkdirs(); Files.write(new File(root,"scan-profile/010044700DEB0000/game.tsv").toPath(),new byte[]{1});
  File packDir=new File(root,"pack"); packDir.mkdirs(); Files.write(new File(root,"game.nup").toPath(),new byte[]{1});
  File lib=new File(packDir,"dmsh_vk.lib"); byte[] original=new byte[128]; java.nio.ByteBuffer.wrap(original).order(java.nio.ByteOrder.LITTLE_ENDIAN).putInt(72,33147); Files.write(lib.toPath(),original);
  for(int mode=0;mode<8;mode++) {
   PrepareRecoveryCheck service=new PrepareRecoveryCheck(); Job job=new Job(root); Pack.problem=mode!=4;
   if(mode==5) job.made=1;
   if(mode==6) job.completed=false;
   if(mode==7) new File(root,"scan-profile/010044700DEB0000/game.tsv").delete();
   if(mode==1) job.changed=true; if(mode==2) service.engine.result=1; if(mode==3) service.engine.result=130;
   boolean interrupted=false; try { service.recoverFullScan(job); } catch(IOException e) { interrupted=true; }
   if(job.restarted!=(mode==2 || mode==5)) throw new AssertionError("wrong invalid-library retry policy");
   if(interrupted!=(mode==3)) throw new AssertionError("interruption policy");
   if(job.reused!=(mode==0 || mode==4)) throw new AssertionError("invalid shader adoption: "+mode);
   if(service.engine.calls!=(mode==1 || mode==4 || mode>=5?0:1)) throw new AssertionError("wrong validation count");
   if(!java.util.Arrays.equals(Files.readAllBytes(lib.toPath()),original)) throw new AssertionError("compiled shaders changed");
  }
  System.out.println("recovery cases passed");
 }
}'''.replace('JOB_METHODS', job_functions).replace('METHODS', functions)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stub = root / 'org/json/JSONException.java'; stub.parent.mkdir(parents=True)
            stub.write_text('package org.json; public class JSONException extends Exception {}')
            source = root / 'PrepareRecoveryCheck.java'; source.write_text(java)
            compiled = subprocess.run(['javac','-d',str(root),str(source),str(stub)],capture_output=True,text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            r = subprocess.run(['java','-cp',str(root),'PrepareRecoveryCheck',str(root/'work')],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        self.assertLess(text.index('recoverFullScan(j);'), text.index('            if (j.apkChanged())'))
        ui = (REPO / 'android/app/src/ondevice/java/dev/nxnative/android/Ondevice.java').read_text()
        self.assertIn('j.recoverableFullScan()', ui)
        self.assertIn('f.build == null && f.packDir != null', ui)
        self.assertIn('if (checking && fullScan(j) && (code == 0 || code == 3)', text)


if __name__ == '__main__': unittest.main()
