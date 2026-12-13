"""Production completion handoff regressions, restored from the prior workspace.

Use UI/queue stand-ins to exercise pending integrity checks and a lost callback;
no prepared pack is modified. These cases passed before workspace recovery.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]


def method(source, signature):
    start = source.index(signature)
    end, depth = source.index('{', start) + 1, 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'JDK required')
class CompletedBuild(unittest.TestCase):
    def run_java(self, code):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'Check.java'
            p.write_text(code)
            r = subprocess.run(['javac', '-Xlint:all', '-Werror', '-d', tmp, str(p)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run(['java', '-ea', '-cp', tmp, 'Check'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)

    def test_completed_listed_panel_releases_cover_while_integrity_is_pending(self):
        source = (REPO / 'android/app/src/ondevice/java/dev/nxnative/android/Ondevice.java').read_text()
        show = method(source, 'void show() {')
        prefix = show[:show.index('            if (!was) view.setVisibility(View.VISIBLE);')]
        prefix += 'if (!was) view.setVisibility(View.VISIBLE);\n}\n'
        self.run_java(r'''
public class Check {
    static final class View { static final int VISIBLE=0, GONE=8; int visibility; void setVisibility(int v) { visibility=v; } }
    static final class Activity { int refreshed; void refresh() { refreshed++; } }
    static final class Job { String state="done"; boolean listed=true, ready; String state() { return state; } }
    static final class Prefs {
        static Prefs open(Activity a, String name) { return new Prefs(); }
        String getString(String key, String fallback) { return "added"; }
    }
    Activity a = new Activity(); View view = new View(); Job job = new Job();
    boolean active, shown=true, screenKept=true; String placedFor="game"; int adds;
    boolean alive() { return active; } boolean ready(Job j) { return j.ready; }
    boolean listed(Job j) { return j.listed; } String addedKey(Job j) { return "added"; }
    void addGame(Job j) { adds++; j.listed=true; } void keepScreen(boolean on) { screenKept=on; }
''' + prefix + r'''
    public static void main(String[] args) {
        Check p = new Check(); p.show();
        assert p.view.visibility == View.GONE && !p.shown && p.placedFor == null;
        assert p.a.refreshed == 1 && p.adds == 0 && !p.screenKept;
        p.show(); assert p.a.refreshed == 1;
        for (String state : new String[]{"running","paused","pending","failed"}) {
            p = new Check(); p.job.state=state; p.show();
            assert p.view.visibility == View.VISIBLE && p.shown && p.a.refreshed == 0;
        }
        p = new Check(); p.active=true; p.show(); assert p.view.visibility == View.VISIBLE;
        p = new Check(); p.job.listed=false; p.show(); assert p.view.visibility == View.VISIBLE;
        p = new Check(); p.job.ready=true; p.show(); assert p.view.visibility == View.GONE;
        p = new Check(); p.job=null; p.show(); assert p.view.visibility == View.GONE;
    }
}
''')

    def test_finished_queue_reconciles_a_lost_done_callback(self):
        source = (REPO / 'android/app/src/main/java/dev/peanuts/ui/Library.java').read_text()
        take = method(source, 'private void takeRunning() {')
        self.run_java(r'''
import java.util.HashMap;
import java.util.Map;
public class Check {
    static final class Build {
        final int id; final String titleId,name; boolean failed,reimport,ended;
        Build(int i,String t,String n) { id=i;titleId=t;name=n; }
    }
    static final class BuildQueue {
        static final class Request { String replaceNup; }
        static final class Item {
            final int id; boolean ready; final String title; final Request request=new Request();
            Item(int i,String t) { id=i;title=t; }
            boolean ready() { return ready; } String titleId() { return title; } String name() { return title; }
        }
        final Map<Integer,Item> items=new HashMap<>(); Item get(int id) { return items.get(id); }
    }
    static final class BuildPipeline {
        static int running,attached; static BuildQueue q=new BuildQueue(); static BuildQueue.Item waiting;
        static int running() { return running; } static BuildQueue queue(Object a) { return q; }
        static BuildQueue.Item queued(String title) { return waiting; }
        static void attach(int id,Object listener) { attached=id; }
    }
    static Build build; final Object a=new Object(); final Map<String,Boolean> companions=new HashMap<>(); int scans;
    Object listener(int id) { return new Object(); } void scan() { scans++; }
''' + take + r'''
    public static void main(String[] args) {
        Check c=new Check(); BuildQueue.Item done=new BuildQueue.Item(1,"ARK"); done.ready=true;
        BuildPipeline.q.items.put(1,done); build=new Build(1,"ARK","ARK"); c.companions.put("ARK",true);
        c.takeRunning(); assert build == null && c.scans == 1 && c.companions.isEmpty();
        c.takeRunning(); assert c.scans == 1;
        build=new Build(1,"ARK","ARK"); BuildPipeline.running=1;
        c.takeRunning(); assert build != null && c.scans == 1;
        BuildPipeline.running=0; build.ended=true;
        c.takeRunning(); assert build != null && c.scans == 1;
        build=new Build(1,"ARK","ARK"); BuildPipeline.running=2;
        BuildQueue.Item next=new BuildQueue.Item(2,"OTHER"); BuildPipeline.q.items.put(2,next);
        c.takeRunning(); assert build != null && build.id == 2 && BuildPipeline.attached == 2 && c.scans == 2;
    }
}
''')


if __name__ == '__main__':
    unittest.main()
