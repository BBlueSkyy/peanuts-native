package dev.nxnative.android;

import android.app.AlertDialog;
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
        AlertDialog dialog;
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
          var assigned={}, footer=null;
          function closeWith(r){location.href='/__dm_end/'+r;}
          function nop(){}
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
          function invoke(k){
            var x=assigned[k];
            if(x&&typeof x.fn==='function'){x.fn();return;}
            if(k==='A'){
              var e=document.activeElement;if(e&&e!==document.body&&e.click)e.click();
            }else if(k==='B'){history.back();}
          }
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
                @Override public void onCloseWindow(WebView window) {
                    if (r.web == window && r.loaded && r.interacted) finish(r, 4);
                }
            });
            w.setWebViewClient(new WebViewClient() {
                @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                    int end = ending(req.getUrl());
                    if (end >= 0) {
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
            r.dialog = new AlertDialog.Builder(a).setView(w)
                    .setNegativeButton("Stop game", (d,which) -> stop(r,a)).setCancelable(true).create();
            r.dialog.setCanceledOnTouchOutside(false);
            r.dialog.setOnCancelListener(d -> finish(r, 1));
            r.dialog.setOnKeyListener((d,code,event) -> {
                if (code != KeyEvent.KEYCODE_BUTTON_A && code != KeyEvent.KEYCODE_BUTTON_B) return false;
                if (event.getAction() == KeyEvent.ACTION_DOWN && event.getRepeatCount() == 0 && r.web == w) {
                    r.interacted = true;
                    w.evaluateJavascript("window.__dmWebKey && window.__dmWebKey('" + (code == KeyEvent.KEYCODE_BUTTON_A ? "A" : "B") + "')", null);
                }
                return true;
            });
            r.dialog.show();
            if (r.dialog.getWindow() != null) r.dialog.getWindow().setLayout(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
            w.loadUrl(r.url);
        } catch (RuntimeException | LinkageError e) {
            failure(r, a, "Android WebView unavailable: " + e.getMessage());
        }
    }
}
