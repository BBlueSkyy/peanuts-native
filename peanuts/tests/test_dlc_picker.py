"""Run the production DLC result routing and asynchronous selection on the JVM.

Android document-provider I/O and package probing are boundaries: synthetic local
files/probe records establish selection semantics without console/game files.
"""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
JAVA = REPO / 'android/app/src/main/java/dev/peanuts/ui'


def block(source, start):
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


STUBS = r'''
class Uri { final String path; Uri(File f){path=f.getPath();} }
class ClipData {
    final Uri[] uris; ClipData(Uri... u){uris=u;}
    int getItemCount(){return uris.length;}
    Item getItemAt(int n){return new Item(uris[n]);}
    static class Item { final Uri uri; Item(Uri u){uri=u;} Uri getUri(){return uri;} }
}
class Intent {
    final Uri uri; final ClipData clip;
    Intent(Uri u,ClipData c){uri=u;clip=c;}
    Uri getData(){return uri;} ClipData getClipData(){return clip;}
}
class Activity {
    static final int RESULT_OK=-1;
    final java.util.concurrent.CountDownLatch done=new java.util.concurrent.CountDownLatch(1);
    volatile Throwable error;
    void runOnUiThread(Runnable r){try{r.run();}catch(Throwable t){error=t;}finally{done.countDown();}}
    void await() throws Exception { if(!done.await(5,java.util.concurrent.TimeUnit.SECONDS))throw new AssertionError("probe worker did not finish"); if(error!=null)throw new AssertionError(error); }
}
class Upstream {
    static String treeToPath(Uri u){return u.path;}
    static String documentToPath(Uri u){return u.path.startsWith("cloud:")?null:u.path;}
}
class Toast { static final int LENGTH_SHORT=0,LENGTH_LONG=1; static Toast makeText(Activity a,String s,int t){return new Toast();} void show(){} }
class Library { static Library now(){return null;} boolean building(String id){return false;} }
class LibraryScanner {
    static final int DLC=2;
    static final String ID="0100A250097F0000";
    static java.util.concurrent.CountDownLatch entered,release;
    LibraryScanner(Activity a){}
    static class Source {
        File file; int kind; String appId;
        Source(File f,int k,String app){file=f;kind=k;appId=app;}
    }
    static class Title { String titleId=ID; List<Source> dlcs=new ArrayList<>(); }
    List<Source> probe(File f){
        if(entered!=null){entered.countDown();try{if(!release.await(5,java.util.concurrent.TimeUnit.SECONDS))throw new AssertionError("worker blocked");}catch(InterruptedException e){throw new AssertionError(e);}}
        String name=f.getName();
        if(name.startsWith("broken"))throw new IllegalArgumentException("bad package");
        if(name.startsWith("empty"))return List.of();
        if(name.startsWith("foreign"))return List.of(new Source(f,DLC,"0100000000000000"));
        if(name.startsWith("mixed"))return List.of(new Source(f,DLC,ID),new Source(f,0,ID));
        return List.of(new Source(f,DLC,ID.toLowerCase(Locale.ROOT)));
    }
}
'''

SHEET_FIELDS = r'''
class GameSheet {
    static GameSheet current;
    final Activity a=new Activity(); final LibraryScanner.Title title=new LibraryScanner.Title();
    final String titleId=LibraryScanner.ID;
    final List<File> extraDlc=new ArrayList<>();
    int saves,refreshes;
    void saveDlc(){saves++;} void refresh(){refreshes++;}
'''

RUNNER = r'''
public class DlcPickerTest {
    static void check(boolean b,String why){if(!b)throw new AssertionError(why);}
    static File file(File d,String n)throws Exception{File f=new File(d,n);java.nio.file.Files.write(f.toPath(),new byte[]{1});return f;}
    public static void main(String[] args)throws Exception {
        File dir=new File(args[1]); dir.mkdirs();
        GameSheet sheet=new GameSheet();GameSheet.current=sheet;
        File a=file(dir,"a.nsp"),b=file(dir,"b.NSZ"),c=file(dir,"c.xci"),d=file(dir,"d.XCZ");
        switch(args[0]) {
        case "single":
            check(LibrarySettings.result(sheet.a,66,-1,new Intent(new Uri(a),null)),"single handled");sheet.a.await();
            check(sheet.extraDlc.equals(List.of(a)),"single adds file");check(sheet.saves==1,"single persists once");break;
        case "multiple":
            LibrarySettings.result(sheet.a,66,-1,new Intent(null,new ClipData(new Uri(a),new Uri(b),new Uri(c),new Uri(d),new Uri(a))));sheet.a.await();
            check(sheet.extraDlc.equals(List.of(a,b,c,d)),"ClipData accepts all supported formats, deduplicated");break;
        case "folder":
            File nested=new File(dir,"nested");nested.mkdir();file(nested,"deep.nsp");file(dir,"ignored.txt");
            LibrarySettings.result(sheet.a,63,-1,new Intent(new Uri(dir),null));sheet.a.await();
            check(sheet.extraDlc.size()==4 && sheet.extraDlc.containsAll(List.of(a,b,c,d)),"only direct supported files");break;
        case "invalid":
            List<File> inputs=new ArrayList<>(List.of(a,file(dir,"foreign.nsp"),file(dir,"mixed.nsz"),file(dir,"broken.xci"),file(dir,"empty.xcz"),file(dir,"readme.txt"),new File(dir,"missing.nsp")));
            sheet.pickDlcs(inputs);sheet.a.await();check(sheet.extraDlc.equals(List.of(a)),"reject foreign, mixed, unreadable, empty, missing and unsupported");break;
        case "known":
            sheet.title.dlcs.add(new LibraryScanner.Source(a,2,LibraryScanner.ID));sheet.extraDlc.add(b);
            sheet.pickDlcs(List.of(a,b,c,c));sheet.a.await();check(sheet.extraDlc.equals(List.of(b,c)),"do not duplicate scanned or selected files");break;
        case "cancel":
            LibrarySettings.result(sheet.a,66,0,new Intent(new Uri(a),null));
            LibrarySettings.result(sheet.a,63,-1,null);GameSheet.current=null;
            LibrarySettings.result(sheet.a,66,-1,new Intent(new Uri(a),null));
            check(sheet.saves==0 && sheet.extraDlc.isEmpty(),"cancel/null/closed sheet have no side effects");break;
        case "inaccessible":
            File cloud=new File("cloud:unavailable");
            LibrarySettings.result(sheet.a,66,-1,new Intent(null,new ClipData(new Uri(a),new Uri(cloud))));
            check(LibrarySettings.errors==1 && sheet.saves==0,"inaccessible item rejects selection before mutation");
            LibrarySettings.result(sheet.a,63,-1,new Intent(new Uri(new File(dir,"missing-folder")),null));
            check(LibrarySettings.errors==2,"unreadable folder reports error");break;
        case "stale":
            LibraryScanner.entered=new java.util.concurrent.CountDownLatch(1);LibraryScanner.release=new java.util.concurrent.CountDownLatch(1);
            sheet.pickDlcs(List.of(a));check(LibraryScanner.entered.await(5,java.util.concurrent.TimeUnit.SECONDS),"probe started");
            GameSheet.current=new GameSheet();LibraryScanner.release.countDown();sheet.a.await();
            check(sheet.saves==0 && sheet.extraDlc.isEmpty(),"late probe cannot write closed/replaced sheet");break;
        default:throw new AssertionError(args[0]);
        }
        System.out.println("ok");
    }
}
'''


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class DlcPicker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        settings = (JAVA / 'LibrarySettings.java').read_text()
        route = block(settings, settings.index('        if (request == REQ_SHEET_DLC || request == REQ_DLC_FOLDER) {'))
        # Only qualification differs: the I/O stubs live beside the runner.
        route = route.replace('android.content.ClipData', 'ClipData')
        sheet = (JAVA / 'GameSheet.java').read_text()
        match = re.search(r'^    void pickDlcs\(List<File> files\) \{', sheet, re.M)
        if match is None:
            raise AssertionError('production pickDlcs missing')
        select = block(sheet, match.start())
        program = 'package dev.peanuts.ui;\nimport java.io.File;\nimport java.util.*;\n' + STUBS + SHEET_FIELDS + select + '\n}\nclass LibrarySettings {\nstatic final int REQ_SHEET_DLC=66,REQ_DLC_FOLDER=63;\nstatic int errors; static void error(Activity a,String s){errors++;}\nstatic boolean result(Activity a,int request,int result,Intent data){\n' + route + '\nreturn false;}}\n' + RUNNER
        path = cls.root / 'DlcPickerTest.java'
        path.write_text(program.replace('dev.peanuts.ui.Toasts.makeText', 'Toast.makeText'))
        proc = subprocess.run(['javac', '-encoding', 'UTF-8', '-d', str(cls.root), str(path)], text=True, capture_output=True)
        if proc.returncode:
            raise AssertionError(proc.stderr)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, name):
        proc = subprocess.run(['java', '-cp', str(self.root), 'dev.peanuts.ui.DlcPickerTest', name, str(self.root / name)], text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), 'ok')

    def test_single_file(self): self.run_case('single')
    def test_multiple_files_clip_data(self): self.run_case('multiple')
    def test_folder_direct_children(self): self.run_case('folder')
    def test_invalid_package_records(self): self.run_case('invalid')
    def test_deduplicate_scanned_and_added(self): self.run_case('known')
    def test_cancel_and_closed_sheet(self): self.run_case('cancel')
    def test_inaccessible_files_or_folder(self): self.run_case('inaccessible')
    def test_late_probe_does_not_mutate_new_sheet(self): self.run_case('stale')


class Wiring(unittest.TestCase):
    def test_dlc_picker_allows_multiple_only_for_dlc(self):
        s = (JAVA / 'LibrarySettings.java').read_text()
        self.assertIn('if (request == REQ_SHEET_DLC) i.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);', s)
        self.assertIn('LibrarySettings.REQ_DLC_FOLDER', (JAVA / 'GameSheet.java').read_text())


if __name__ == '__main__':
    unittest.main()
