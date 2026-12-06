package dev.nxnative.android;

import android.app.AlertDialog;
import android.app.Dialog;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.webkit.ConsoleMessage;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.ViewGroup;
import android.webkit.MimeTypeMap;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import dev.peanuts.build.NspDirect;

/** Synchronous local HTML applet; no remote browsing or invented consent. */
final class OfflineWeb {
    private OfflineWeb() {}
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static final String HOST = "nx-offline.invalid";
    private static final String ORIGIN = "https://" + HOST;
    private static final String END = "/__dm_end/";
    private static volatile GameActivity screen;
    private static Request pending;
    private static boolean webInitialized;

    private static final class Request {
        final CountDownLatch ended = new CountDownLatch(1);
        File root, temporary;
        String url, error;
        int reason = -1;
        boolean interacted, loaded, done;
        Dialog dialog;
        File iconFont;
        WebView web;
    }

    // Called on nxlaunch's attached worker, never on the Activity or guest thread.
    static int ask(byte[] pathBytes) {
        if (Looper.myLooper() == Looper.getMainLooper()) return -1;
        GameActivity a = screen;
        if (a == null) return -1;
        Request r = new Request();
        synchronized (OfflineWeb.class) {
            if (pending != null) return -1;
            pending = r;
        }
        try {
            try { prepare(a, r, new String(pathBytes, StandardCharsets.UTF_8)); }
            catch (IOException | RuntimeException | LinkageError e) {
                r.error = "Unable to open the game's offline HTML document: " + e.getMessage();
                Native.note("[RED] web: " + r.error);
            }
            UI.post(OfflineWeb::show);
            boolean interrupted = false;
            for (;;) {
                try { r.ended.await(); break; }
                catch (InterruptedException e) { interrupted = true; UI.post(() -> finish(r, -1)); }
            }
            if (interrupted) Thread.currentThread().interrupt();
            return r.reason;
        } finally {
            synchronized (OfflineWeb.class) { if (pending == r) pending = null; }
            if (r.temporary != null) Pack.removeDir(r.temporary);
        }
    }

    private static void prepare(GameActivity a, Request r, String requested) throws IOException {
        Uri rel = Uri.parse(requested);
        String page = rel.getPath();
        if (rel.isAbsolute() || rel.getAuthority() != null || !safeRelative(page)) throw new IOException("Invalid document path");
        File game = new File(a.getIntent().getStringExtra("game"));
        File packDir = new File(a.getIntent().getStringExtra("pack"));
        Pack pack = Pack.read(packDir);
        if (NspDirect.isDirect(game)) {
            NspDirect.Manifest m = NspDirect.read(game);
            long version = Long.parseLong(pack.gameVersion(game));
            if (version != m.version) throw new IOException("The prepared version and direct manifest do not match");
            File keys = dev.peanuts.PeanutsPrefs.keysFile(a);
            if (!keys.isFile() || dev.peanuts.importer.Native.keys(keys.getPath()) != 0)
                throw new IOException("Unable to load console keys");
            r.temporary = Files.createTempDirectory(a.getCacheDir().toPath(), "offline-html-").toFile();
            int rc = dev.peanuts.importer.Native.extractHtml(r.temporary.getPath(), m.base.getPath(),
                    m.update == null ? null : m.update.getPath(), m.titleId, version, page);
            if (rc != 0) throw new IOException(dev.peanuts.importer.Native.lastError());
            r.root = r.temporary.getCanonicalFile();
        } else {
            // Existing extracted folders are supported; .nup does not yet store HtmlDocument NCAs.
            String version = pack.gameVersion(game);
            File v = new File(game, "0".equals(version) ? "base" : "updates/" + version);
            for (File root : new File[] {new File(v, "html"), new File(game, "html"), new File(game, "base/html")}) {
                File doc = findDocument(root, page);
                if (doc != null) { r.root = doc; break; }
            }
            if (r.root == null) throw new IOException("No extracted HTML document; use a direct NSP/XCI dump");
        }
        if (localFile(r.root, page) == null) throw new IOException("Document is missing: " + page);
        r.url = Uri.parse(ORIGIN).buildUpon().encodedPath("/" + rel.getEncodedPath())
                .encodedQuery(rel.getEncodedQuery()).encodedFragment(rel.getEncodedFragment()).build().toString();
        r.iconFont = new File(a.getFilesDir(), "fonts/" + GameFonts.EXT);
        Native.note("web: showing offline document " + page);
    }

    private static boolean safeRelative(String p) {
        if (p == null || p.isEmpty() || p.startsWith("/") || p.indexOf('\\') >= 0 || p.indexOf('\0') >= 0) return false;
        for (String s : p.split("/", -1)) if (s.isEmpty() || s.equals(".") || s.equals("..")) return false;
        return true;
    }
    private static File localFile(File root, String relative) throws IOException {
        if (!safeRelative(relative)) return null;
        File f = new File(root, relative).getCanonicalFile();
        return f.getPath().startsWith(root.getCanonicalPath() + File.separator) && f.isFile() ? f : null;
    }
    private static File findDocument(File root, String page) throws IOException {
        File[] candidates = new File[18];
        candidates[0] = root; candidates[1] = new File(root, "html-document");
        for (int i = 0; i < 16; ++i) candidates[i+2] = new File(root, "html" + i + "/html-document");
        for (File f : candidates) if (localFile(f, page) != null) return f.getCanonicalFile();
        return null;
    }
    private static boolean local(Uri u) {
        return "https".equals(u.getScheme()) && HOST.equals(u.getEncodedAuthority());
    }
    private static int ending(Uri u) {
        if (!local(u)) return -1;
        String p = u.getPath();
        if ((END + "4").equals(p)) return 4;
        if ((END + "0").equals(p)) return 0;
        return -1;
    }
    private static WebResourceResponse denied() {
        return new WebResourceResponse("text/plain", "UTF-8", 403, "Forbidden", Map.of(),
                new ByteArrayInputStream(new byte[0]));
    }

    // Inject before the document's own scripts, as WKWebView's document-start bridge
    // does. The page itself chooses when to close; the Java side also requires input.
    private static final String BRIDGE = """
        <script>
        (function(){
          var assigned={}, footer=null, sending=false;
          if (window !== window.top) return;
          function closeWith(r){console.info('offline applet close requested: '+r);window.location.assign('/__dm_end/'+r);}
          function nop(){}
          // Browser Gamepad API standard layout: the right-hand face button
          // (Switch A) is index 1. Keep a stable pad and hold virtual presses
          // long enough for a page which polls once per animation frame.
          var padIndex={A:1,B:0,X:3,Y:2,Up:12,Down:13,Left:14,Right:15,Plus:9,Minus:8};
          var pad={id:'Peanuts Virtual Controller',index:0,connected:true,mapping:'standard',
            timestamp:performance.now(),axes:[0,0,0,0],buttons:Array.from({length:17},function(){return {pressed:false,touched:false,value:0};})};
          var release={}, pollSeen=false;
          function readPads(){
            if(!pollSeen){pollSeen=true;console.info('offline applet Gamepad API polled');}
            return [pad,null,null,null];
          }
          var padAvailable=false;
          try{
            Object.defineProperty(navigator,'getGamepads',{value:readPads,configurable:true});
            padAvailable=navigator.getGamepads===readPads;
          }catch(e){console.error('offline applet Gamepad setup: '+e);}
          function pulse(k){
            var i=padIndex[k];
            if(!padAvailable||i===undefined)return false;
            var b=pad.buttons[i];
            b.pressed=true;b.touched=true;b.value=1;pad.timestamp=performance.now();
            clearTimeout(release[i]);
            release[i]=setTimeout(function(){b.pressed=false;b.touched=false;b.value=0;pad.timestamp=performance.now();},240);
            console.info('offline applet Gamepad button '+i+' pressed');
            return true;
          }
          window.addEventListener('load',function(){
            if(!padAvailable)return;
            try{
              var e=new Event('gamepadconnected');
              Object.defineProperty(e,'gamepad',{value:pad});
              window.dispatchEvent(e);
            }catch(e){console.error('offline applet Gamepad connect: '+e);}
          });
          document.addEventListener('visibilitychange',function(){
            if(!document.hidden)return;
            pad.buttons.forEach(function(b,i){clearTimeout(release[i]);b.pressed=false;b.touched=false;b.value=0;});
          });
          function render(){
            if(!document.body)return;
            if(!footer){
              footer=document.createElement('div');
              footer.style.cssText='position:fixed;bottom:0;left:0;right:0;z-index:2147483647;background:#222;color:white;text-align:right;padding:6px;display:none';
              document.body.appendChild(footer);
            }
            footer.innerHTML='';
            Object.keys(assigned).forEach(function(k){
              var x=assigned[k];if(!x)return;
              var b=document.createElement('button');b.textContent=k+' '+x.label;
              b.style.cssText='margin:4px;padding:8px 16px;font-size:16px';
              b.onclick=function(){invoke(k);};footer.appendChild(b);
            });
            footer.style.display=footer.children.length?'block':'none';
          }
          // Switch pages can be keyboard-driven even when their controls are
          // drawn as ordinary elements. Dispatch the DOM keyboard contract,
          // then use native click semantics only when appropriate.
          var selector='button,input,select,textarea,a[href],[tabindex],[onclick],label,summary,[role=button],[role=checkbox]';
          function selectable(e){
            if(!e||e.disabled||e.closest('[inert], [aria-hidden=true]'))return false;
            var r=e.getBoundingClientRect();
            return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'&&e!==footer&&!(footer&&footer.contains(e));
          }
          function items(){return Array.from(document.querySelectorAll(selector)).filter(selectable);}
          function active(){
            var e=document.activeElement;
            return e&&e!==document.body&&e!==document.documentElement?e:null;
          }
          function choose(e){
            if(!e)return null;
            if(!e.hasAttribute('tabindex')&&e.tabIndex<0)e.tabIndex=-1;
            try{e.focus({preventScroll:true});}catch(_){e.focus();}
            return e;
          }
          function initial(){return active()||choose(items()[0])||document.body;}
          function send(e,type,k){
            var codes={A:[' ','Space',32],Up:['ArrowUp','ArrowUp',38],Down:['ArrowDown','ArrowDown',40],Left:['ArrowLeft','ArrowLeft',37],Right:['ArrowRight','ArrowRight',39]};
            var v=codes[k];if(!v)return true;
            var ev=new KeyboardEvent(type,{key:v[0],code:v[1],bubbles:true,cancelable:true});
            try{Object.defineProperties(ev,{keyCode:{value:v[2]},which:{value:v[2]},charCode:{value:type==='keypress'&&k==='A'?32:0}});}catch(_){}
            return e.dispatchEvent(ev);
          }
          function activate(e,click){
            if(!e||sending)return;
            sending=true;
            try{
              var proceed=send(e,'keydown','A');
              if(proceed)send(e,'keypress','A');
              send(e,'keyup','A');
              if(proceed&&click&&e!==document.body&&e.click)e.click();
            }finally{sending=false;}
          }
          function move(k){
            var e=initial(),before=active(),ok=send(e,'keydown',k);send(e,'keyup',k);
            if(!ok||active()!==before)return;
            var r=e.getBoundingClientRect(),x=(r.left+r.right)/2,y=(r.top+r.bottom)/2;
            var horizontal=k==='Left'||k==='Right',sign=k==='Left'||k==='Up'?-1:1;
            var ranked=items().filter(function(n){return n!==e;}).map(function(n){
              var z=n.getBoundingClientRect(),dx=(z.left+z.right)/2-x,dy=(z.top+z.bottom)/2-y;
              var forward=(horizontal?dx:dy)*sign;
              return {node:n,cost:forward>1?forward+3*Math.abs(horizontal?dy:dx):Infinity};
            }).sort(function(a,b){return a.cost-b.cost;});
            if(ranked.length&&isFinite(ranked[0].cost)){choose(ranked[0].node);ranked[0].node.scrollIntoView({block:'nearest',inline:'nearest'});return;}
            var dy=horizontal?0:sign*80,dx=horizontal?sign*80:0;
            for(var n=e;n&&n!==document.body;n=n.parentElement){
              if(n.scrollHeight>n.clientHeight+2||n.scrollWidth>n.clientWidth+2){n.scrollBy(dx,dy);return;}
            }
            window.scrollBy(dx,dy);
          }
          function invoke(k){
            console.info('offline applet input: '+k);
            // Polling pages own their input and must not receive a duplicate
            // synthetic click. Non-polling documents retain keyboard navigation.
            if(pollSeen&&pulse(k))return;
            var x=assigned[k];
            if(x&&typeof x.fn==='function'){x.fn();return;}
            if(k==='A')activate(initial(),true);
            else if(k==='B'){if(history.length>1)history.back();}
            else if(k==='Up'||k==='Down'||k==='Left'||k==='Right')move(k);
          }
          // Native inputs/labels already implement touch click behavior.
          // Custom game controls can rely on Space instead of a click.
          document.addEventListener('click',function(ev){
            if(sending||!ev.isTrusted||!(ev.target instanceof Element))return;
            if(footer&&footer.contains(ev.target))return;
            var target=ev.target.closest(selector)||ev.target;
            if(target.closest('button,input,select,textarea,a[href],label,summary'))return;
            choose(target);
            activate(target,false);
          },true);
          window.addEventListener('load',function(){
            initial();
            var style=document.createElement('style');
            style.textContent='@font-face{font-family:PeanutsAppletIcons;src:url(/__dm_icon_font.ttf);unicode-range:U+E000-E1FF} body,button,input,label{font-family:PeanutsAppletIcons,sans-serif}';
            document.head.appendChild(style);
          });
          function stub(o){return new Proxy(o,{get:function(t,p){
            if(p in t||typeof p!=='string'||p==='then')return t[p];return stub(nop);
          }});}
          window.nx=stub({
            footer:stub({
              setAssign:function(b,l,f){assigned[b]={label:l||'',fn:f};render();},
              unsetAssign:function(b){delete assigned[b];render();},
              setFixed:nop
            }),
            addEventListener:nop,removeEventListener:nop,sendMessage:function(){return true;},
            playSystemSe:nop,playReport:stub({}),setCursorScrollSpeed:nop,
            endApplet:function(){closeWith(0);}
          });
          window.close=function(){closeWith(4);};
          window.__dmWebKey=invoke;
          document.addEventListener('DOMContentLoaded',render);
        })();
        </script>
        """;
    private static byte[] inject(File f) throws IOException {
        if (f.length() > 4L * 1024 * 1024) throw new IOException("HTML page too large");
        String text = new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8);
        // Preserve a leading doctype (standards mode) and a UTF-8 BOM if present.
        int start = text.startsWith("\ufeff") ? 1 : 0;
        int pos = start;
        while (pos < text.length() && Character.isWhitespace(text.charAt(pos))) ++pos;
        if (text.regionMatches(true, pos, "<!doctype", 0, 9)) {
            int end = text.indexOf('>', pos);
            if (end >= 0) start = end + 1;
        }
        return (text.substring(0, start) + BRIDGE + text.substring(start)).getBytes(StandardCharsets.UTF_8);
    }

    private static WebResourceResponse serve(Request r, Uri u) {
        if (!local(u) || u.getPath() == null || !u.getPath().startsWith("/") || u.getPath().startsWith(END)) return denied();
        try {
            if ("/__dm_icon_font.ttf".equals(u.getPath()) && r.iconFont != null && r.iconFont.isFile())
                return new WebResourceResponse("font/ttf", null, new FileInputStream(r.iconFont));
            File f = localFile(r.root, u.getPath().substring(1));
            if (f == null) return denied();
            String name = f.getName().toLowerCase(Locale.ROOT);
            String mime = MimeTypeMap.getSingleton().getMimeTypeFromExtension(name.substring(name.lastIndexOf('.') + 1));
            boolean html = name.endsWith(".html") || name.endsWith(".htm");
            if (html) mime = "text/html";
            else if (name.endsWith(".js")) mime = "application/javascript";
            else if (name.endsWith(".css")) mime = "text/css";
            if (mime == null) mime = "application/octet-stream";
            // Requests are intercepted regardless of their origin. A CSP additionally
            // prevents page scripts from opening network connections or workers.
            Map<String,String> headers = Map.of("Cache-Control", "no-store",
                    "Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; media-src 'self' blob:; connect-src 'none'; worker-src 'none'; frame-src 'self'; object-src 'self'; form-action 'none'; base-uri 'self'");
            return new WebResourceResponse(mime, html ? "UTF-8" : null, 200, "OK", headers,
                    html ? new ByteArrayInputStream(inject(f)) : new FileInputStream(f));
        } catch (IOException | RuntimeException e) { return denied(); }
    }

    static void screen(GameActivity a) { screen = a; show(); }
    static void gone(GameActivity a) {
        if (screen != a) return;
        screen = null;
        Request r; synchronized (OfflineWeb.class) { r = pending; }
        if (r == null) return;
        dispose(r);
        if (a.isFinishing()) finish(r, -1);
    }
    private static void dispose(Request r) {
        if (r.dialog != null) {
            r.dialog.setOnDismissListener(null); r.dialog.setOnCancelListener(null);
            r.dialog.dismiss(); r.dialog = null;
        }
        if (r.web != null) {
            r.web.stopLoading();
            if (r.web.getParent() instanceof ViewGroup) ((ViewGroup)r.web.getParent()).removeView(r.web);
            r.web.destroy(); r.web = null;
        }
        r.loaded = false; r.interacted = false;
    }
    private static void finish(Request r, int reason) {
        if (r.done) return;
        r.done = true; r.reason = reason;
        Native.note("web: Android applet finished, reason " + reason);
        dispose(r);
        r.ended.countDown();
    }
    private static void stop(Request r, GameActivity a) { finish(r, -1); a.stopForOfflineWeb(); }
    private static void failure(Request r, GameActivity a, String why) {
        if (r.done || screen != a) return;
        dispose(r);
        r.error = why;
        show();
    }
    private static void sendKey(Request r, WebView w, String key) {
        if (r.web != w || r.done) return;
        if (!r.loaded) { Native.note("web: input ignored before page loaded: " + key); return; }
        w.requestFocus();
        r.interacted = true;
        w.evaluateJavascript("window.__dmWebKey && window.__dmWebKey('" + key + "')", null);
    }
    private static void show() {
        Request r; synchronized (OfflineWeb.class) { r = pending; }
        GameActivity a = screen;
        if (r == null || r.done || r.dialog != null || a == null || a.isFinishing() || a.isDestroyed()) return;
        // prepare() is on the worker; only show after it has published the URL or error.
        if (r.url == null && r.error == null) return;
        if (r.error != null) {
            r.dialog = new AlertDialog.Builder(a).setTitle("Offline HTML applet").setMessage(r.error)
                    .setPositiveButton("Stop game", (d,w) -> stop(r,a)).setCancelable(false).create();
            r.dialog.show(); return;
        }
        try {
            if (!webInitialized) {
                try { WebView.setDataDirectorySuffix("offline-game"); }
                catch (IllegalStateException ignored) { /* Already initialized in this process. */ }
                webInitialized = true;
            }
            WebView w = new WebView(a);
            r.web = w;
            w.getSettings().setJavaScriptEnabled(true);
            w.getSettings().setAllowFileAccess(false);
            w.getSettings().setAllowContentAccess(false);
            w.getSettings().setAllowFileAccessFromFileURLs(false);
            w.getSettings().setAllowUniversalAccessFromFileURLs(false);
            w.getSettings().setJavaScriptCanOpenWindowsAutomatically(false);
            w.getSettings().setSupportMultipleWindows(false);
            // Fit the console's wide HTML layout into the Android dialog.
            w.getSettings().setUseWideViewPort(true);
            w.getSettings().setLoadWithOverviewMode(true);
            w.getSettings().setBuiltInZoomControls(true);
            w.getSettings().setDisplayZoomControls(false);
            w.getSettings().setDomStorageEnabled(false);
            w.getSettings().setMixedContentMode(android.webkit.WebSettings.MIXED_CONTENT_NEVER_ALLOW);
            w.setOnTouchListener((v,event) -> { if (event.getActionMasked() == MotionEvent.ACTION_DOWN) r.interacted = true; return false; });
            w.setWebChromeClient(new WebChromeClient() {
                @Override public boolean onConsoleMessage(ConsoleMessage message) {
                    String m = message.message();
                    if (m.startsWith("offline applet ") || message.messageLevel() == ConsoleMessage.MessageLevel.ERROR)
                        Native.note("web: " + m.substring(0, Math.min(m.length(), 500)));
                    return true;
                }
                @Override public void onCloseWindow(WebView window) {
                    Native.note("web: onCloseWindow loaded=" + r.loaded + " interacted=" + r.interacted);
                    if (r.web == window && r.loaded && r.interacted) finish(r, 4);
                }
            });
            w.setWebViewClient(new WebViewClient() {
                @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                    int end = ending(req.getUrl());
                    if (end >= 0) {
                        Native.note("web: close navigation reason=" + end + " main=" + req.isForMainFrame() + " loaded=" + r.loaded + " interacted=" + r.interacted);
                        if (req.isForMainFrame() && r.web == view && r.loaded && r.interacted) finish(r, end);
                        return true;
                    }
                    return !local(req.getUrl());
                }
                @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
                    int end = ending(req.getUrl());
                    if (end >= 0 && req.isForMainFrame()) {
                        UI.post(() -> { if (r.web == view && r.loaded && r.interacted) finish(r, end); });
                        return denied();
                    }
                    return serve(r, req.getUrl());
                }
                @Override public void onPageFinished(WebView view, String url) {
                    if (r.web == view && local(Uri.parse(url)) && ending(Uri.parse(url)) < 0) r.loaded = true;
                }
                @Override public void onPageStarted(WebView view, String url, android.graphics.Bitmap icon) {
                    if (r.web == view && ending(Uri.parse(url)) < 0) r.loaded = false;
                }
                @Override public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError error) {
                    if (req.isForMainFrame() && ending(req.getUrl()) < 0 && r.web == view)
                        failure(r, a, "The offline page could not load: " + error.getDescription());
                }
                @Override public void onReceivedHttpError(WebView view, WebResourceRequest req, WebResourceResponse response) {
                    if (req.isForMainFrame() && ending(req.getUrl()) < 0 && r.web == view)
                        failure(r, a, "The offline page could not load (" + response.getStatusCode() + ").");
                }
                @Override public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
                    if (r.web == view) failure(r, a, "Android WebView renderer stopped.");
                    return true;
                }
            });
            // A dedicated full-screen applet window owns the controls. The game's
            // touch overlay stays held, and no native button directly accepts terms.
            LinearLayout body = new LinearLayout(a);
            body.setOrientation(LinearLayout.VERTICAL);
            body.setBackgroundColor(0xff171717);
            body.addView(w, new LinearLayout.LayoutParams(-1, 0, 1f));
            LinearLayout bar = new LinearLayout(a);
            bar.setOrientation(LinearLayout.HORIZONTAL);
            String[] labels = {"←", "↑", "↓", "→", "A", "B"};
            String[] keys = {"Left", "Up", "Down", "Right", "A", "B"};
            for (int i=0; i<keys.length; i++) {
                final String key = keys[i];
                Button button = new Button(a);
                button.setText(labels[i]);
                button.setMinWidth(0); button.setMinimumWidth(0);
                button.setFocusable(false); button.setFocusableInTouchMode(false);
                button.setOnClickListener(v -> sendKey(r, w, key));
                bar.addView(button, new LinearLayout.LayoutParams(0, -2, 1f));
            }
            Button stopButton = new Button(a);
            stopButton.setText("Stop");
            stopButton.setOnClickListener(v -> stop(r,a));
            bar.addView(stopButton, new LinearLayout.LayoutParams(0, -2, 1.3f));
            body.addView(bar, new LinearLayout.LayoutParams(-1, -2));
            r.dialog = new Dialog(a, android.R.style.Theme_Material_NoActionBar_Fullscreen);
            r.dialog.setContentView(body);
            r.dialog.setCancelable(false);
            r.dialog.setOnKeyListener((d,code,event) -> {
                String key;
                switch(code) {
                    case KeyEvent.KEYCODE_BUTTON_A: key = "A"; break;
                    case KeyEvent.KEYCODE_BUTTON_B: key = "B"; break;
                    case KeyEvent.KEYCODE_DPAD_LEFT: key = "Left"; break;
                    case KeyEvent.KEYCODE_DPAD_RIGHT: key = "Right"; break;
                    case KeyEvent.KEYCODE_DPAD_UP: key = "Up"; break;
                    case KeyEvent.KEYCODE_DPAD_DOWN: key = "Down"; break;
                    case KeyEvent.KEYCODE_BACK: key = "B"; break;
                    default: return false;
                }
                if (event.getAction() == KeyEvent.ACTION_DOWN) sendKey(r,w,key);
                return true;
            });
            r.dialog.show();
            if (r.dialog.getWindow() != null) {
                r.dialog.getWindow().setLayout(-1,-1);
                r.dialog.getWindow().getDecorView().setSystemUiVisibility(
                    View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
            }
            w.requestFocus();
            w.loadUrl(r.url);
        } catch (RuntimeException | LinkageError e) {
            failure(r, a, "Android WebView unavailable: " + e.getMessage());
        }
    }
}
