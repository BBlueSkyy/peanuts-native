"""Standalone DLC transactions with real NUP reading, manifests and mount resolution.

Only Android Context, the JNI importer and the isolated shader processor are test
boundaries. The latter two have independent native/Python tests. Synthetic dumps
contain no game data. A separate JVM process verifies restart persistence.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
JAVA = ROOT / 'android/app/src/main/java'
sys.path.insert(0, str(ROOT / 'dm/tools/tests'))
import test_nup

ID = '0100A250097F0000'

STUBS = {
    'android/content/Context.java': '''package android.content;
public class Context { private final java.io.File dir; public Context(java.io.File f){dir=f;}
public Context getApplicationContext(){return this;} public java.io.File getFilesDir(){return dir;} }''',
    'dev/peanuts/PeanutsPrefs.java': '''package dev.peanuts;
public class PeanutsPrefs { public static java.io.File keysFile(android.content.Context c){return new java.io.File(c.getFilesDir(),"keys");} }''',
    'dev/peanuts/pack/PackImport.java': '''package dev.peanuts.pack;
public class PackImport { public static boolean busy(String id){return false;} }''',
    'dev/peanuts/build/DlcProcessor.java': '''package dev.peanuts.build;
public class DlcProcessor { static boolean fail;
static void check(android.content.Context c,String id,java.io.File pack,java.io.File file)throws Exception {
if(fail)throw new java.io.IOException("interrupted processing");
java.io.File assets=dev.nxnative.android.DlcStore.assets(file.getParentFile(),file.getName());
java.io.File gen=new java.io.File(assets,"gen-"+java.util.UUID.randomUUID());
java.io.File ver=new java.io.File(gen,"shaders/v-6607c8d19abc");ver.mkdirs();new java.io.File(ver,"none").createNewFile();
dev.nxnative.android.DlcAssets.publish(assets,gen,dev.nxnative.android.DlcAssets.fingerprint(pack,dev.nxnative.android.DlcContainers.library(pack,id),"6607c8d19abc"),"6607c8d19abc");
} }''',
    'dev/nxnative/android/DlcTestApi.java': '''package dev.nxnative.android;
public class DlcTestApi {
public static java.util.Map<String,String> links(java.io.File dir,String id,java.util.Map<String,String> initial) {
java.util.List<String> errors=new java.util.ArrayList<>();DlcContainers.addLinks(dir,id,initial,errors);
if(!errors.isEmpty())throw new AssertionError(errors);return initial;}
}''',
    'org/json/JSONArray.java': '''package org.json;
public class JSONArray { private final String[] rows; public JSONArray(String s){rows=s.isEmpty()?new String[0]:s.split(";");}
public int length(){return rows.length;} public JSONObject getJSONObject(int j){return new JSONObject(rows[j]);} }''',
    'org/json/JSONObject.java': '''package org.json;
public class JSONObject { private final String tid; public JSONObject(String t){tid=t;}
public int optInt(String k,int d){return 2;} public String optString(String k){return k.equals("title_id")?tid:"0100A250097F0000";} }''',
    'dev/peanuts/build/Importer.java': '''package dev.peanuts.build;
import java.io.*; import java.nio.file.*; import java.util.*;
class Importer { interface Progress{void on(String s,long d,long t);}
static volatile boolean fail; static java.util.concurrent.CountDownLatch entered,release;
static int keys(File f){return 0;} static String lastError(){return "interrupted import";}
static void cancel(boolean on){}
static String probe(File f)throws Exception{return Files.readString(f.toPath());}
static int writeNup(File out,List<File> inputs,String app,FileChoice take,Progress cb)throws Exception {
if(entered!=null){entered.countDown();if(!release.await(10,java.util.concurrent.TimeUnit.SECONDS))throw new AssertionError("timeout");}
if(fail){Files.writeString(out.toPath(),"partial");return -1;}
Set<Integer> ids=new TreeSet<>();for(File f:inputs)for(String tid:probe(f).split(";"))if(take.dlc(tid))ids.add((int)(Long.parseUnsignedLong(tid,16)&4095));
String key="";for(int i:ids)key+=i;
Files.copy(new File(inputs.get(0).getParentFile(),"fixture-"+key+".nup").toPath(),out.toPath());return 0;
} }''',
}

RUNNER = r'''
package dev.peanuts.build;
import dev.nxnative.android.*;
import java.io.*; import java.nio.file.*; import java.util.*; import java.util.concurrent.*;
public class StandaloneDlcTest {
static final String ID="0100A250097F0000";
static void check(boolean ok,String why){if(!ok)throw new AssertionError(why);}
static File input(File root,String name,int... ids)throws Exception {
File f=new File(root,name+".nsp");StringJoiner text=new StringJoiner(";");
for(int i:ids)text.add(String.format("%016X",Long.parseUnsignedLong(ID,16)+4096+i));Files.writeString(f.toPath(),text.toString());return f;}
static int install(android.content.Context c,File game,File pack,File... f)throws Exception{return DlcInstall.install(c,ID,game,pack,List.of(f),FileChoice.ALL);}
public static void main(String[] args)throws Exception {
File root=new File(args[1]);root.mkdirs();android.content.Context c=new android.content.Context(root);
File game=new File(root,"game.nsp"),pack=new File(root,"pack");
File dir=DlcStore.dir(root,ID);File a=input(root,"a",1),b=input(root,"b",2),both=input(root,"both",1,2),third=input(root,"third",3);
String before="";
switch(args[0]) {
case "multiple": check(install(c,game,null,a,b)==2,"two DLC atomically");check(DlcStore.read(dir).size()==2,"two IDs persisted");break;
case "incremental":
check(install(c,game,null,a)==1,"first");String old=DlcStore.read(dir).get(1);
check(install(c,game,null,both)==1,"overlap imports only new ID");check(DlcStore.read(dir).get(1).equals(old),"old container preserved");
check(install(c,game,null,third)==1,"third");check(install(c,game,null,a,b,third)==0,"duplicates ignored");break;
case "remove":
install(c,game,null,a,b);String kept=DlcStore.read(dir).get(2);DlcInstall.remove(c,ID,1);
check(DlcStore.read(dir).get(1).equals("-"),"tombstone");check(DlcStore.read(dir).get(2).equals(kept),"other DLC kept");
check(new File(dir,kept).isFile(),"running snapshot container retained");check(install(c,game,null,a)==1,"removed DLC can be installed again");break;
case "repair":
install(c,game,null,a);new File(dir,DlcStore.read(dir).get(1)).delete();
check(install(c,game,null,a)==1,"missing installed container repaired");break;
case "failure":
install(c,game,null,a);before=Files.readString(new File(dir,"installed.tsv").toPath());Importer.fail=true;
try{install(c,game,null,b);throw new AssertionError("accepted failed import");}catch(IOException expected){}
check(Files.readString(new File(dir,"installed.tsv").toPath()).equals(before),"failed writer preserves old manifest");break;
case "after-prepare":
pack.mkdirs();Files.writeString(new File(pack,"pack.tsv").toPath(),"title_id\t"+ID+"\nname\tFixture\nformat\t1\nversion\t0\nromfs\tbase/romfs\nmodules\tmain\n");
File bin=new File(pack,"main.patched.bin");Files.writeString(bin.toPath(),"prepared code");
check(install(c,game,null,a)==1,"installed before Prepare");before=Files.readString(new File(dir,"installed.tsv").toPath());
DlcProcessor.fail=true;try{install(c,game,pack,b);throw new AssertionError("processing failure accepted");}catch(IOException expected){}
check(Files.readString(new File(dir,"installed.tsv").toPath()).equals(before),"processing failure preserves install");
check(Files.readString(bin.toPath()).equals("prepared code"),"rewritten code unchanged");
check(Files.readString(new File(pack,"pack.tsv").toPath()).contains("version\t0"),"pack unchanged");break;
case "concurrent":
Importer.entered=new CountDownLatch(1);Importer.release=new CountDownLatch(1);List<Throwable> errors=new CopyOnWriteArrayList<>();
Thread one=new Thread(()->{try{install(c,game,null,a);}catch(Throwable e){errors.add(e);}});one.start();
check(Importer.entered.await(5,TimeUnit.SECONDS),"installer entered");
Thread two=new Thread(()->{try{install(c,game,null,b);}catch(Throwable e){errors.add(e);}});two.start();
Thread build=new Thread(()->{try(ContentLock l=ContentLock.acquire(root)){check(DlcStore.read(dir).size()>=1,"build waits for commit");}catch(Throwable e){errors.add(e);}});build.start();
Importer.release.countDown();one.join(10000);two.join(10000);build.join(10000);
check(!one.isAlive()&&!two.isAlive()&&!build.isAlive()&&errors.isEmpty(),"workers finish: "+errors);
check(DlcStore.read(dir).size()==2,"no lost update");break;
case "interrupted":
install(c,game,null,a);Files.writeString(new File(dir,"dlc-00000000-0000-0000-0000-000000000000.nup").toPath(),"partial");
Files.writeString(new File(dir,".index-interrupted.tmp").toPath(),"garbled");
check(DlcStore.read(dir).size()==1,"uncommitted outputs ignored after restart");check(install(c,game,null,b)==1,"next transaction recovers");break;
case "prepare-lock":
try(ContentLock buildLease=ContentLock.acquire(root)) {
check(ContentLock.ownedBy(Thread.currentThread()),"owner token");
try(ContentLock prepare=ContentLock.acquire(root)){check(ContentLock.ownedBy(Thread.currentThread()),"reentrant Prepare");}
}
check(!ContentLock.ownedBy(Thread.currentThread()),"released token");break;
case "mounts":
install(c,game,null,a,b);Map<String,String> links=new LinkedHashMap<>();links.put("7.nsp","prepared-dlc.nsp");
DlcTestApi.links(dir,ID,links);check(links.keySet().equals(Set.of("1.nup","2.nup","7.nsp")),"NUP and direct NSP mounts coexist");
DlcInstall.remove(c,ID,1);DlcInstall.remove(c,ID,7);links=new LinkedHashMap<>();links.put("1.nsp","old.nsp");links.put("7.nsp","prepared-dlc.nsp");
DlcTestApi.links(dir,ID,links);check(links.keySet().equals(Set.of("2.nup")),"removal suppresses prepared and standalone mounts");break;
case "assets":
install(c,game,null,a);DlcInstall.refresh(c,ID,null);
check(!DlcAssets.needsCheck(dir,null,ID,"6607c8d19abc"),"successful checked receipt");
File assets=DlcStore.assets(dir,DlcStore.read(dir).get(1));String receipt=Files.readString(new File(assets,"checked.tsv").toPath());
File unfinished=new File(assets,"gen-"+UUID.randomUUID());unfinished.mkdirs();
try{DlcAssets.publish(assets,unfinished,"other","6607c8d19abc");throw new AssertionError("unfinished assets published");}catch(IOException expected){}
check(Files.readString(new File(assets,"checked.tsv").toPath()).equals(receipt),"old assets survive interrupted processing");
check(DlcAssets.needsCheck(dir,null,ID,"new-chain"),"APK shader change requires only affected processing");break;
case "read": check(DlcStore.read(dir).size()==2,"manifest survives separate JVM");break;
case "bad-index":
dir.mkdirs();Files.writeString(new File(dir,"installed.tsv").toPath(),"1\t../../bad.nup\n");
try{DlcStore.read(dir);throw new AssertionError("path traversal accepted");}catch(IOException expected){}break;
default:throw new AssertionError(args[0]);
}
System.out.println("ok "+args[0]);
}
}
'''


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Transactions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='standalone-dlc-')
        cls.root = Path(cls.temp.name)
        sources = []
        for name, source in STUBS.items():
            path = cls.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source)
            sources.append(str(path))
        config = cls.root / 'BuildConfig.java'
        config.write_text(test_nup.Launcher.STUB.replace("public final class BuildConfig {", 'public final class BuildConfig { public static final String NX_DLC_SOURCE = "test";'))
        runner = cls.root / 'StandaloneDlcTest.java'
        runner.write_text(RUNNER)
        modules = ('Nup', 'Nsp', 'Zstd', 'Pack', 'DumpLayout', 'BuildCheck', 'RomfsCheck', 'Profile', 'ShaderLibs', 'PickedPath', 'CopyPlan', 'Verdict', 'GameList', 'Frontend',
                   'DlcStore', 'DlcContainers', 'DlcAssets', 'ContentLock', 'RunVersions')
        sources.extend(str(JAVA / 'dev/nxnative/android' / (name + '.java')) for name in modules)
        sources.extend(str(JAVA / 'dev/peanuts/build' / (name + '.java')) for name in ('DlcInstall', 'BuildRequest', 'FileChoice', 'Reimport'))
        result = subprocess.run(['javac', '-Xlint:all', '-Xlint:-try', '-d', str(cls.root / 'classes'), *sources, str(config), str(runner)], capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(result.stderr)
        fixtures = cls.root / 'fixtures'
        for ids in ('1', '2', '3', '12'):
            source = fixtures / ('dump-' + ids)
            for i in ids:
                path = source / f'dlc/{int(ID, 16) + 4096 + int(i):016X}/0/romfs'
                path.mkdir(parents=True)
                (path / 'license.dat').write_bytes(bytes([int(i)]))
            test_nup.write_nup(source, fixtures / ('fixture-' + ids + '.nup'), '--raw', '--only', 'addon')
        cls.fixtures = fixtures

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def run_case(self, name):
        root = Path(tempfile.mkdtemp(prefix=name + '-', dir=self.root))
        for path in self.fixtures.glob('*.nup'):
            shutil.copyfile(path, root / path.name)
        result = subprocess.run(['java', '-cp', str(self.root / 'classes'), 'dev.peanuts.build.StandaloneDlcTest', name, str(root)], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return root

    def test_multiple(self): self.run_case('multiple')
    def test_incremental_duplicates(self): self.run_case('incremental')
    def test_individual_removal(self): self.run_case('remove')
    def test_missing_container_repair(self): self.run_case('repair')
    def test_failed_import(self): self.run_case('failure')
    def test_after_prepare_processing_failure(self): self.run_case('after-prepare')
    def test_concurrent_install_and_prepare(self): self.run_case('concurrent')
    def test_interrupted_transaction(self): self.run_case('interrupted')
    def test_nup_and_direct_mounts(self): self.run_case('mounts')
    def test_asset_generations(self): self.run_case('assets')
    def test_nested_prepare_lock(self): self.run_case('prepare-lock')
    def test_invalid_manifest(self): self.run_case('bad-index')
    def test_restart(self):
        root = self.run_case('multiple')
        subprocess.run(['java', '-cp', str(self.root / 'classes'), 'dev.peanuts.build.StandaloneDlcTest', 'read', str(root)], check=True, capture_output=True)


if __name__ == '__main__':
    unittest.main()
