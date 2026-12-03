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
            'private static boolean fullScanRepairCandidate', 'private boolean recoverFullScan', 'private int validateFullScan',
            'private void finishFullScanPublication', 'private static boolean fullScan(Job'))
        job_text = (REPO / 'android/app/src/ondevice/java/dev/nxnative/android/Job.java').read_text()
        job_functions = '\n'.join(method(job_text, signature) for signature in (
            'synchronized boolean recoverableFullScan()', 'String fullScanSourceDigest(', 'boolean fullScanSourceUnchanged('))
        shader_text = (REPO / 'android/app/src/main/java/dev/nxnative/android/ShaderLibs.java').read_text()
        guard_functions = '\n'.join(method(shader_text, signature) for signature in ('static boolean recoveryPending(', 'static void recoveryBegin(', 'static void recoveryEnd('))
        java = r'''
package dev.nxnative.android;
import java.io.*;
import java.nio.file.*;
class PrepareRecoveryCheck {
 static class Profile { static Profile of(String id) { return new Profile(); } boolean fullScan() { return true; } }
 static class Job {
  File root, input; boolean changed=false, reused=false, restarted=false, completed=true, sourceComplete=true; String source=""; long made=Long.MAX_VALUE;
  Job(File root) { this.root=root; }
  String titleId() { return "010044700DEB0000"; }
  String modArgs() { return ""; } boolean splitChanged() { return changed; }
  String stepState(String s) { return completed?"done":"pending"; } long created() { return made; }
  File dump() { return input!=null?input:new File(root,"game.nup"); } File work() { return new File(root,"work"); }
  String fullScanSource() { return source; } boolean fullScanSourceComplete() { return sourceComplete; }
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
  static String libraryProblem(File f,String id) { return problem || new File(f,".full-scan-recovery-pending").exists() || !new File(f,"full-scan.tsv").isFile()?"validation required":null; }
 }
 static class ShaderLibs { static class FullScanLibrary {
  static final String RECOVERY_PENDING=".full-scan-recovery-pending";
GUARD_FUNCTIONS
 } }
 static class Nup { static boolean picked(File f) { return false; } }
 static class PackNative { static File repo() { return new File("."); } }
 static class BuildConfig { static String NX_DMSH_VK_CHAIN="version", NX_DMSH_VK_ABI="abi"; }
 static class PackEngine {
  static final int INTERRUPTED=130; int result=0,calls=0; File changedSource, proofDir; boolean forcePublish; Runnable afterPublish;
  boolean simulated() { return false; } static void setenv(String k,String v) {}
  int run(String tool,String[] argv,String log) {
   if (!tool.equals("dm/peanuts/reuse/full_scan.py") || !argv[0].equals("--recover")) throw new AssertionError("translation was requested");
   calls++; if(result==0 || forcePublish) {
    Pack.problem=false;
    try { Files.write(new File(proofDir,"full-scan.tsv").toPath(),new byte[]{2}); } catch(IOException e) { throw new RuntimeException(e); }
    if(Pack.libraryProblem(proofDir,"game")==null)throw new AssertionError("published proof bypassed pending source check");
    if(afterPublish!=null)afterPublish.run();
   }
   if(changedSource!=null) try { Files.write(changedSource.toPath(),new byte[]{7}); } catch(IOException e) { throw new RuntimeException(e); }
   return result;
  }
 }
 PackEngine engine=new PackEngine(); String stopReason=null,autoReason=null; boolean inTool;
 File getCacheDir(){return new File(".");} void stepLog(Job j,String text){} void save(Job j,boolean v){}
METHODS
 public static void main(String[] argv) throws Exception {
  File root=new File(argv[0]); new File(root,"scan-profile/010044700DEB0000").mkdirs(); Files.write(new File(root,"scan-profile/010044700DEB0000/game.tsv").toPath(),new byte[]{1});
  File packDir=new File(root,"pack"); packDir.mkdirs(); Files.write(new File(root,"game.nup").toPath(),new byte[]{1});
  File lib=new File(packDir,"dmsh_vk.lib"); byte[] original=new byte[128]; java.nio.ByteBuffer.wrap(original).order(java.nio.ByteOrder.LITTLE_ENDIAN).putInt(72,33147); Files.write(lib.toPath(),original);
  for(int mode=0;mode<14;mode++) {
   PrepareRecoveryCheck service=new PrepareRecoveryCheck(); Job job=new Job(root); Pack.problem=mode!=4;
   File proof=new File(packDir,"full-scan.tsv"); Files.deleteIfExists(proof.toPath());
   if(mode==4)Files.write(proof.toPath(),new byte[]{9});
   service.engine.proofDir=packDir;
   Files.write(new File(root,"scan-profile/010044700DEB0000/game.tsv").toPath(),new byte[]{1});
   job.source=FullScanSources.digest(job.dump(),job.work(),job.pack(),()->false);
   if(mode==5) job.source="0".repeat(64);
   if(mode==6) job.completed=false;
   if(mode==7) new File(root,"scan-profile/010044700DEB0000/game.tsv").delete();
   if(mode==8) job.source=""; if(mode==9) job.sourceComplete=false;
   if(mode==10) service.engine.changedSource=job.dump();
   if(mode==11) job.dump().setLastModified(1);
   if(mode==12) service.engine.afterPublish=()->service.stopReason="user";
   if(mode==13) {service.engine.result=130; service.engine.forcePublish=true;}
   if(mode==1) job.changed=true; if(mode==2) service.engine.result=1; if(mode==3) service.engine.result=130;
   boolean interrupted=false; try { service.recoverFullScan(job); } catch(IOException e) { interrupted=true; }
   if(job.restarted!=(mode==2 || mode==5 || mode==8 || mode==9 || mode==10)) throw new AssertionError("wrong invalid-library retry policy: "+mode);
   if(interrupted!=(mode==3 || mode==13)) throw new AssertionError("interruption policy");
   if(job.reused!=(mode==0 || mode==4 || mode==11)) throw new AssertionError("invalid shader adoption: "+mode);
   if(service.engine.calls!=((mode==0 || mode==2 || mode==3 || mode==10 || mode==11 || mode==12 || mode==13)?1:0)) throw new AssertionError("wrong validation count: "+mode);
   if((Pack.libraryProblem(packDir,job.titleId())==null)!=(mode==0 || mode==4 || mode==11))throw new AssertionError("wrong independent Play trust: "+mode);
   if(mode==4 && Files.readAllBytes(proof.toPath())[0]!=9)throw new AssertionError("prior valid proof changed");
   if(new File(packDir,".full-scan-recovery-pending").exists())throw new AssertionError("guard leaked after completed cleanup");
   if(!java.util.Arrays.equals(Files.readAllBytes(lib.toPath()),original)) throw new AssertionError("compiled shaders changed");
  }
  Job direct=new Job(root); direct.input=new File(root,"direct"); direct.input.mkdirs();
  File[] external={new File(root,"base.nsp"),new File(root,"update.nsp"),new File(root,"dlc.nsp")};
  for(File f:external) Files.write(f.toPath(),new byte[]{1});
  Files.writeString(new File(direct.dump(),"nsp-direct.tsv").toPath(),"format\t1\nbase\t"+external[0]+"\nupdate\t"+external[1]+"\naoc\t1\t010044700DEB1001\t"+external[2]+"\n");
  direct.source=direct.fullScanSourceDigest(()->false);
  if(!direct.fullScanSourceUnchanged(()->false))throw new AssertionError("unchanged direct sources rejected");
  for(File f:external) {
   long mtime=f.lastModified(); Files.write(f.toPath(),new byte[]{2}); f.setLastModified(mtime);
   if(direct.fullScanSourceUnchanged(()->false))throw new AssertionError("external source change accepted: "+f);
   Files.write(f.toPath(),new byte[]{1});f.setLastModified(mtime);
  }
  external[2].delete();
  if(direct.fullScanSourceUnchanged(()->false))throw new AssertionError("missing external DLC accepted");
  PrepareRecoveryCheck retry=new PrepareRecoveryCheck(); Job rebuilt=new Job(root);
  rebuilt.source=rebuilt.fullScanSourceDigest(()->false); Pack.problem=false;
  Files.write(new File(packDir,"full-scan.tsv").toPath(),new byte[]{2});
  ShaderLibs.FullScanLibrary.recoveryBegin(packDir); // a previous process died after publication
  Files.write(rebuilt.dump().toPath(),new byte[]{4});
  retry.recoverFullScan(rebuilt);
  if(!rebuilt.restarted || Pack.libraryProblem(packDir,rebuilt.titleId())==null)throw new AssertionError("stale crashed proof escaped fallback");
  try { retry.finishFullScanPublication(rebuilt,packDir); throw new AssertionError("changed sources cleared stale guard"); } catch(IOException expected) {}
  rebuilt.source=rebuilt.fullScanSourceDigest(()->false); rebuilt.sourceComplete=false;
  try { retry.finishFullScanPublication(rebuilt,packDir); throw new AssertionError("incomplete capture cleared stale guard"); } catch(IOException expected) {}
  rebuilt.sourceComplete=true; // ordinary Prepare has completed a new matching source capture and proof
  retry.finishFullScanPublication(rebuilt,packDir);
  if(Pack.libraryProblem(packDir,rebuilt.titleId())!=null)throw new AssertionError("successful fresh Prepare remained blocked");
  System.out.println("recovery cases passed");
 }
}'''.replace('GUARD_FUNCTIONS', guard_functions).replace('JOB_METHODS', job_functions).replace('METHODS', functions)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stub = root / 'org/json/JSONException.java'; stub.parent.mkdir(parents=True)
            stub.write_text('package org.json; public class JSONException extends Exception {}')
            importer = root / 'dev/peanuts/build/Importer.java'; importer.parent.mkdir(parents=True)
            importer.write_text('package dev.peanuts.build; public class Importer { public static final String CLASS="unused"; }')
            source = root / 'PrepareRecoveryCheck.java'; source.write_text(java)
            production = REPO / 'android/app/src/ondevice/java/dev/nxnative/android/FullScanSources.java'
            direct = REPO / 'android/app/src/main/java/dev/peanuts/build/NspDirect.java'
            compressed = direct.with_name('Compressed.java')
            compiled = subprocess.run(['javac','-d',str(root),str(source),str(stub),str(production),str(direct),str(compressed),str(importer)],capture_output=True,text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            r = subprocess.run(['java','-cp',str(root),'dev.nxnative.android.PrepareRecoveryCheck',str(root/'work')],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        self.assertLess(text.index('recoverFullScan(j);'), text.index('            if (j.apkChanged())'))
        ui = (REPO / 'android/app/src/ondevice/java/dev/nxnative/android/Ondevice.java').read_text()
        self.assertIn('j.recoverableFullScan()', ui)
        self.assertIn('f.build == null && f.packDir != null', ui)
        self.assertIn('if (checking && fullScan(j) && (code == 0 || code == 3)', text)


if __name__ == '__main__': unittest.main()
