"""Execute production touch-layout/editor methods on the JVM, with Android I/O stubs.

Rendering and physical multi-touch still need phone runs; these cases exercise the
actual editor state transitions, persisted layouts, and host-input suppression.
"""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java/dev/nxnative/android'


def method(source, name):
    match = re.search(r'^    (?:private |public |protected |static |final |@Override )*(?:[\w<>\[\].]+) ' + re.escape(name) + r'\([^\n]*\)\s*\{', source, re.M)
    if match is None:
        raise AssertionError('missing production method: ' + name)
    start = source.index('{', match.start())
    depth = 1
    end = start + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[match.start():end].replace('@Override ', '').replace('android.util.DisplayMetrics', 'DisplayMetrics')


STUBS = r'''
class Context {}
class DisplayMetrics { float density=1, xdpi=135, ydpi=135; }
class Resources { DisplayMetrics getDisplayMetrics() { return new DisplayMetrics(); } }
class TypedValue { static final int COMPLEX_UNIT_DIP=1; static float applyDimension(int k,float f,DisplayMetrics d){ return f*d.density; } }
class HapticFeedbackConstants { static final int KEYBOARD_TAP=1; }
class RectF { boolean contains(float x,float y){ return false; } }
class SharedPreferences {
    final java.util.Map<String,String> values = new java.util.HashMap<>();
    String getString(String k,String d){ return values.getOrDefault(k,d); }
    Editor edit(){ return new Editor(); }
    final class Editor {
        Editor putString(String k,String v){ values.put(k,v); return this; }
        Editor putBoolean(String k,boolean v){ values.put(k,Boolean.toString(v)); return this; }
        boolean commit(){ return true; }
    }
}
class Prefs {
    static final SharedPreferences STORE = new SharedPreferences();
    static SharedPreferences open(Context c,String n){ return STORE; }
}
class Native {
    static boolean enabled;
    static int touches;
    static void touchControlsEnable(boolean b){ enabled=b; }
    static void picturePlace(float x,float y){}
    static void touchLayout(int w,int h,float x,float y,float pw,float ph){}
    static int touchControlsSet(float[] f){ return f.length/6; }
    static void touchControlsState(long[] p,float[] s){}
    static void note(String s){}
    static void touch(int action,int id,float x,float y){ touches++; }
}
class TestView {
    int width=1000,height=600;
    int getWidth(){ return width; } int getHeight(){ return height; }
    Context getContext(){ return new Context(); }
    Resources getResources(){ return new Resources(); }
    void invalidate(){} boolean performHapticFeedback(int n){ return true; }
    void postDelayed(Runnable r,int ms){} void removeCallbacks(Runnable r){}
}
class MotionEvent {
    static final int ACTION_DOWN=0,ACTION_UP=1,ACTION_MOVE=2,ACTION_CANCEL=3,ACTION_POINTER_DOWN=5,ACTION_POINTER_UP=6;
    final int act,index; final int[] ids; final float[] xs,ys;
    MotionEvent(int a,int i,int[] p,float[] x,float[] y){act=a;index=i;ids=p;xs=x;ys=y;}
    int getActionMasked(){return act;} int getActionIndex(){return index;}
    int getPointerId(int i){return ids[i];} int getPointerCount(){return ids.length;}
    float getX(int i){return xs[i];} float getY(int i){return ys[i];}
    int findPointerIndex(int id){for(int i=0;i<ids.length;i++) if(ids[i]==id)return i; return -1;}
}
'''

RUNNER = r'''
    private static final int MODE_AUTO=0,MODE_ON=1,MODE_OFF=2;
    private static final String[] MODE_NAMES={"Auto","On","Off"};
    private final Runnable longPress=()->{};
    java.util.function.Consumer<Boolean> onSwitch;
    private boolean told=true;
    Runnable onEditStart,onEditEnd;
    TouchControls(){input=true;scale=1;}
    static boolean toggleButton(Context c){return true;}
    static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
    static void near(float a,float b,String m){check(Math.abs(a-b)<0.001,m+": "+a+" != "+b);}
    MotionEvent point(int act,int id,float x,float y){return new MotionEvent(act,0,new int[]{id},new float[]{x},new float[]{y});}
    static void caseRun(String name){
        Prefs.STORE.values.clear(); Native.touches=0;
        TouchControls c=new TouchControls(); c.layout(c.width,c.height);
        int a=10; float x=c.cx[a], y=c.cy[a], other=c.cx[a+1], radius=c.r[a];
        switch(name){
        case "independent":
            c.startEditLayout(); check(!Native.enabled,"editing must release guest controls");
            c.onTouchEvent(c.point(MotionEvent.ACTION_DOWN,17,x,y));
            check(c.dragG==a,"hit selects individual control");
            c.onTouchEvent(c.point(MotionEvent.ACTION_MOVE,17,x+12,y-8));
            near(c.cx[a],x+12,"move selected"); near(c.cy[a],y-8,"move y"); near(c.cx[a+1],other,"neighbor unchanged");
            c.onTouchEvent(c.point(MotionEvent.ACTION_UP,17,x+12,y-8));
            check(c.dragId<0 && c.pinchId<0,"release clears IDs"); check(Native.touches==0,"editor never forwards guest touches");
            c.endEditLayout(); check(Native.enabled,"Done restores controls");
            TouchControls restored=new TouchControls(); restored.layout(c.width,c.height);
            near(restored.cx[a],x+12,"relaunch persists move"); near(restored.cy[a],y-8,"relaunch persists y");
            break;
        case "legacy":
            int group=c.groupOf(a); Prefs.STORE.values.put("group"+group+"@"+c.prof,"-10 -5 1.1");
            TouchControls legacy=new TouchControls(); legacy.layout(c.width,c.height);
            check(legacy.custom(),"legacy group detected"); check(legacy.cx[a]!=x,"legacy move retained");
            near(legacy.r[a],radius*1.1f,"legacy scale retained");
            legacy.saveLayout(); TouchControls again=new TouchControls(); again.layout(c.width,c.height);
            near(again.cx[a],legacy.cx[a],"legacy survives new save"); break;
        case "profiles":
            c.dx[a]=-10; c.zoom[a]=1.5f; c.saveLayout();
            c.width=600;c.height=1000;c.layout(c.width,c.height);
            near(c.dx[a],0,"portrait separate move");near(c.zoom[a],1,"portrait separate zoom");near(c.placeY,0,"portrait default picture");
            c.width=1000;c.height=600;c.layout(c.width,c.height);
            near(c.dx[a],-10,"return restores landscape move");near(c.zoom[a],1.5f,"return restores zoom"); break;
        case "resize":
            c.startEditLayout();c.selected=a;
            for(int i=0;i<50;i++)c.toolTap(6);near(c.zoom[a],2,"button upper bound");
            for(int i=0;i<60;i++)c.toolTap(5);near(c.zoom[a],0.5f,"button lower bound");
            c.onTouchEvent(c.point(MotionEvent.ACTION_DOWN,17,c.cx[a],c.cy[a]));
            c.onTouchEvent(new MotionEvent(MotionEvent.ACTION_POINTER_DOWN,1,new int[]{17,42},new float[]{x,x+20},new float[]{y,y}));
            c.onTouchEvent(new MotionEvent(MotionEvent.ACTION_MOVE,0,new int[]{42,17},new float[]{x+200,x},new float[]{y,y}));
            near(c.zoom[a],2,"pinch uses pointer IDs and clamp");
            c.onTouchEvent(new MotionEvent(MotionEvent.ACTION_POINTER_UP,0,new int[]{42,17},new float[]{x+200,x},new float[]{y,y}));
            check(c.pinchId<0 && c.dragId==17,"secondary lift retains drag");
            c.onTouchEvent(c.point(MotionEvent.ACTION_CANCEL,17,x,y)); check(c.dragG<0 && c.dragId<0 && c.pinchId<0,"cancel clears gesture"); break;
        case "edge":
            c.startEditLayout();c.onTouchEvent(c.point(MotionEvent.ACTION_DOWN,17,x,y));
            c.onTouchEvent(c.point(MotionEvent.ACTION_MOVE,17,-10000,y));
            near(c.cx[a],c.r[a],"clamped to edge");
            c.onTouchEvent(c.point(MotionEvent.ACTION_MOVE,17,-9990,y));
            near(c.cx[a],c.r[a]+10,"reverse drag immediately leaves edge");break;
        case "malformed":
            Prefs.STORE.values.put("control"+a+"@"+c.prof,"NaN 2 Infinity"); c.load();
            near(c.dx[a],0,"invalid offset reset");near(c.zoom[a],1,"invalid scale reset");
            Prefs.STORE.values.put("control"+a+"@"+c.prof,"1 2 100");c.load();near(c.zoom[a],2,"saved zoom clamp");break;
        case "modes":
            c.setGamepad(true);check(!Native.enabled,"auto hides for pad");c.setMode(MODE_ON);check(Native.enabled,"on overrides pad");
            c.setMode(MODE_OFF);check(!Native.enabled,"off suppresses controls");
            c.onTouchEvent(c.point(MotionEvent.ACTION_DOWN,4,x,y));check(Native.touches==1,"non-editor forwards touchscreen");
            c.setGamepad(false);c.setMode(MODE_AUTO);check(Native.enabled,"auto returns without pad");break;
        default:throw new AssertionError(name);
        }
        System.out.println("ok");
    }
    public static void main(String[] args){caseRun(args[0]);}
'''


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class TouchLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        source = (JAVA / 'TouchControls.java').read_text()
        # Copy real fields and methods verbatim; only Android I/O is supplied here.
        fields = source[source.index('    // DM_BTN_'):source.index('    private final Runnable longPress')]
        names = ('setGamepad', 'active', 'visible', 'tell', 'setMode', 'apply', 'toggle', 'add', 'unit', 'defY', 'layout', 'groupOf', 'groups', 'individualLayout', 'custom', 'load', 'saveLayout', 'relayout', 'startEditLayout', 'endEditLayout', 'resetLayout', 'editTouch', 'snap', 'snapEnd', 'toolTap', 'send', 'onToggle', 'onTouchEvent', 'poll')
        program = 'package dev.nxnative.android;\nimport java.util.Arrays;\n' + STUBS + '\npublic final class TouchControls extends TestView {\n' + fields + '\n' + '\n'.join(method(source, n) for n in names) + RUNNER + '\n}'
        runner = cls.root / 'TouchControls.java'
        runner.write_text(program)
        proc = subprocess.run(['javac', '-encoding', 'UTF-8', '-d', str(cls.root), str(runner), str(JAVA / 'PictureFit.java')], text=True, capture_output=True)
        if proc.returncode:
            raise AssertionError(proc.stderr)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, name):
        proc = subprocess.run(['java', '-cp', str(self.root), 'dev.nxnative.android.TouchControls', name], text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), 'ok')

    def test_independent_drag_persist_and_input(self): self.run_case('independent')
    def test_legacy_group_migration(self): self.run_case('legacy')
    def test_rotation_profiles(self): self.run_case('profiles')
    def test_resize_and_pointer_lifecycle(self): self.run_case('resize')
    def test_edge_drag_reversal(self): self.run_case('edge')
    def test_malformed_saved_controls(self): self.run_case('malformed')
    def test_modes_and_guest_touch_forwarding(self): self.run_case('modes')


if __name__ == '__main__':
    unittest.main()
