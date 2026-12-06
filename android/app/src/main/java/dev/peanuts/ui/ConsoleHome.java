package dev.peanuts.ui;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Outline;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.StateListDrawable;
import android.net.ConnectivityManager;
import android.net.NetworkCapabilities;
import android.os.BatteryManager;
import android.text.TextUtils;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewOutlineProvider;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.widget.FrameLayout;
import android.widget.GridLayout;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextClock;
import android.widget.TextView;

import java.lang.ref.WeakReference;
import java.util.ArrayList;
import java.util.List;
import java.util.WeakHashMap;

import dev.peanuts.PeanutsPrefs;
import dev.peanuts.users.UserFace;
import dev.peanuts.users.UserPictures;
import dev.peanuts.users.UsersPort;

/**
 * Console Home, independently drawn Android UI. Its 1280x720 reference geometry follows
 * the owner's Eden HOME recording (not Eden or QLaunch code/assets). On a tall display
 * use a taller reference canvas. Library owns every game and checked launch action.
 */
public final class ConsoleHome extends FrameLayout {
    private static final WeakHashMap<ScrollView, Drawable> backgrounds = new WeakHashMap<>();
    private static final WeakHashMap<View, Integer> headers = new WeakHashMap<>();
    private static final WeakHashMap<Activity, WeakReference<ScrollView>> immersive = new WeakHashMap<>();

    private final Activity a;
    private final boolean dark;
    private final int bg, panel, ink, muted, cyan;
    private final FrameLayout stage;
    private final HorizontalScrollView scroller;
    private final LinearLayout strip, dock, status;
    private final TextView title, footer, controller, dockName;
    private final View avatar, rule;
    private final List<Entry> entries = new ArrayList<>();
    private final List<View> dockButtons = new ArrayList<>();
    private View selected, all;
    private String state = "";
    private float scale = 1f;
    private int canvasW, canvasH, tileSide, titleLeft, titleWidth;
    private boolean portrait;

    private static final class Entry {
        final View button;
        final TextView art;
        final String name;
        Entry(View button, TextView art, String name) { this.button = button; this.art = art; this.name = name; }
    }

    /** Ui.page uses the cutout's insets only for this particular page, never for Settings. */
    public static boolean isPage(View page) { return page instanceof ScrollView && backgrounds.containsKey(page); }

    public static boolean active(Activity a) {
        WeakReference<ScrollView> r = immersive.get(a);
        ScrollView v = r == null ? null : r.get();
        return v != null && v.isAttachedToWindow() && v.isShown();
    }

    private static void bars(Activity a, boolean hide) {
        WindowInsetsController c = a.getWindow().getInsetsController();
        if (c == null) return;
        if (hide) {
            c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            c.hide(WindowInsets.Type.systemBars());
        } else {
            c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_DEFAULT);
            c.show(WindowInsets.Type.systemBars());
        }
    }

    public static void focus(Activity a) { if (active(a)) bars(a, true); }

    /** MainActivity rebuilds pages: only restore the bars if this mode had hidden them. */
    public static void leave(Activity a) { if (immersive.remove(a) != null) bars(a, false); }

    static void chrome(LinearLayout box, boolean on) {
        if (!(box.getParent() instanceof LinearLayout)) return;
        LinearLayout content = (LinearLayout) box.getParent();
        if (content.getChildCount() == 0 || content.getChildAt(0) == box) return;
        View header = content.getChildAt(0);
        if (on) {
            if (!headers.containsKey(header)) headers.put(header, header.getVisibility());
            header.setVisibility(GONE);
        } else if (headers.containsKey(header)) {
            header.setVisibility(headers.remove(header));
        }
        if (!(content.getParent() instanceof ScrollView)) return;
        ScrollView page = (ScrollView) content.getParent();
        if (!(box.getContext() instanceof Activity)) return;
        Activity a = (Activity) box.getContext();
        if (on) {
            if (!backgrounds.containsKey(page)) backgrounds.put(page, page.getBackground());
            page.setBackgroundColor(Color.BLACK);
            page.post(() -> {
                if (!page.isAttachedToWindow() || !page.isShown() || !isPage(page)) return;
                immersive.put(a, new WeakReference<>(page));
                bars(a, true);
                page.requestApplyInsets();
                page.scrollTo(0, 0);
            });
        } else {
            if (backgrounds.containsKey(page)) page.setBackground(backgrounds.remove(page));
            WeakReference<ScrollView> r = immersive.get(a);
            if (r != null && r.get() == page) leave(a);
        }
        page.requestApplyInsets();
    }

    ConsoleHome(Activity activity, int heightDp, int widthDp, int count, int building,
                boolean scanning, boolean accessNeeded, Runnable add, Runnable settings,
                Runnable builds, Runnable original, Runnable rescan) {
        super(activity);
        a = activity;
        dark = PeanutsPrefs.consoleDark(a);
        bg = dark ? 0xff2d2d2d : 0xffe9e9e9;
        panel = dark ? 0xff414141 : Color.WHITE;
        ink = dark ? 0xffeeeeee : 0xff303030;
        muted = dark ? 0xffb9b9b9 : 0xff676f72;
        cyan = dark ? 0xff59e8df : 0xff00b9c4;
        setBackgroundColor(Color.BLACK);
        setClipChildren(true);

        stage = new FrameLayout(a);
        stage.setBackgroundColor(bg);
        stage.setClipChildren(true);
        addView(stage, new LayoutParams(-1, -1, Gravity.CENTER));

        avatar = makeAvatar(() -> {
            settings.run();
            a.getWindow().getDecorView().post(() -> SettingsPage.go(a, "users"));
        });
        stage.addView(avatar);

        status = new LinearLayout(a);
        status.setGravity(Gravity.CENTER_VERTICAL | Gravity.END);
        TextClock clock = new TextClock(a);
        clock.setTextColor(ink);
        clock.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        clock.setIncludeFontPadding(false);
        status.addView(clock);
        String network = networkKind();
        if (!network.isEmpty()) status.addView(new Glyph(network, ink, 0));
        int percent = battery();
        TextView charge = words(percent < 0 ? "  —" : "  " + percent + "%", ink);
        status.addView(charge);
        status.addView(new Glyph("battery", ink, percent));
        stage.addView(status);

        title = words(count == 0 ? "All Software" : "", cyan);
        title.setGravity(Gravity.CENTER_VERTICAL | Gravity.START);
        title.setSingleLine(true);
        title.setEllipsize(TextUtils.TruncateAt.END);
        stage.addView(title);

        scroller = new HorizontalScrollView(a);
        scroller.setHorizontalScrollBarEnabled(false);
        scroller.setOverScrollMode(OVER_SCROLL_NEVER);
        scroller.setClipToPadding(false);
        scroller.setClipChildren(false);
        strip = new LinearLayout(a);
        strip.setGravity(Gravity.CENTER_VERTICAL);
        strip.setClipChildren(false);
        scroller.addView(strip, new FrameLayout.LayoutParams(-2, -1));
        scroller.setOnScrollChangeListener((v, x, y, ox, oy) -> positionTitle());
        stage.addView(scroller);

        dockName = words(scanning ? "Scanning…" : accessNeeded ? "File access required" : "", muted);
        dockName.setGravity(Gravity.CENTER);
        dockName.setSingleLine(true);
        dockName.setEllipsize(TextUtils.TruncateAt.END);
        stage.addView(dockName);
        dock = new LinearLayout(a);
        dock.setGravity(Gravity.CENTER);
        dock.setClipChildren(false);
        action("add", "Add game", 0xffe84938, add);
        action("rescan", "Rescan", 0xff42a924, rescan);
        action("builds", building > 0 ? "Builds (" + building + ")" : "Builds", 0xff1676df, builds);
        action("grid", "All Software", 0xff00aab8, this::allSoftware);
        action("controller", "Controllers", 0xff737f80, () -> {
            settings.run();
            a.getWindow().getDecorView().post(() -> SettingsPage.go(a, "controls"));
        });
        action("settings", "Settings", 0xff737f80, settings);
        action("grid", "Original launcher", 0xff00aab8, original);
        stage.addView(dock);

        rule = new View(a);
        rule.setBackgroundColor(dark ? 0xffa0a0a0 : 0xff585858);
        stage.addView(rule);
        controller = words("●", ink);
        Drawable gamepad = CoverMarks.icon(a, "controller", ink);
        if (gamepad != null) { controller.setText(""); controller.setBackground(gamepad); }
        controller.setContentDescription("Controller navigation");
        stage.addView(controller);
        footer = words("⊕ Options     Ⓐ Start", ink);
        footer.setGravity(Gravity.END | Gravity.CENTER_VERTICAL);
        footer.setSingleLine(true);
        stage.addView(footer);
    }

    private View makeAvatar(Runnable open) {
        FrameLayout outer = new FrameLayout(a);
        outer.setBackground(circle(panel));
        outer.setFocusable(true);
        outer.setClickable(true);
        outer.setDefaultFocusHighlightEnabled(false);
        outer.setForeground(ring(true));
        List<UsersPort.User> users = UsersPort.list(a);
        if (!users.isEmpty()) {
            int n = 0;
            String uid = UsersPort.defaultUid(a);
            for (int i = 0; i < users.size(); i++) if (users.get(i).uid.equals(uid)) { n = i; break; }
            UsersPort.User u = users.get(n);
            FrameLayout face = UserFace.box(a, u.name, UserPictures.of(a.getFilesDir(), u.uid, n), 44, 22, false);
            face.setOutlineProvider(new ViewOutlineProvider() {
                @Override public void getOutline(View v, Outline o) { o.setOval(0, 0, v.getWidth(), v.getHeight()); }
            });
            face.setClipToOutline(true);
            outer.addView(face, new LayoutParams(-1, -1));
            outer.setContentDescription(u.name + ", profile");
        } else {
            outer.addView(new Glyph("user", cyan, 0), new LayoutParams(-1, -1));
            outer.setContentDescription("Profile");
        }
        outer.setOnClickListener(v -> open.run());
        padClick(outer);
        return outer;
    }

    // Only the fallback letter in Library.cover depends on this DP; actual squares
    // are measured in reference pixels below, not screen-height guesses.
    int coverDp() { return 144; }

    View addCover(FrameLayout art, TextView image, String name, CharSequence description) {
        FrameLayout tile = new FrameLayout(a);
        tile.setForeground(ring(false));
        tile.setDefaultFocusHighlightEnabled(false);
        tile.setFocusable(true);
        tile.setClickable(true);
        tile.setContentDescription(description);
        image.setLayoutParams(new FrameLayout.LayoutParams(-1, -1));
        image.setClipToOutline(false);
        // Motion.cover may later enable clipping again. The console-specific
        // square override in PUi.tileIcon keeps asynchronous artwork square too.
        image.setTag("pn_console_square");
        image.setOutlineProvider(ViewOutlineProvider.BOUNDS);
        art.setPadding(0, 0, 0, 0);
        tile.addView(art, new FrameLayout.LayoutParams(-1, -1));
        entries.add(new Entry(tile, image, name));
        strip.addView(tile, new LinearLayout.LayoutParams(1, 1));
        return tile;
    }

    void finishCovers() {
        FrameLayout tile = new FrameLayout(a);
        tile.setForeground(ring(true));
        tile.setDefaultFocusHighlightEnabled(false);
        tile.setFocusable(true);
        tile.setClickable(true);
        tile.setContentDescription("All Software");
        tile.addView(new Glyph("grid", muted, 0), new LayoutParams(-1, -1));
        tile.setOnClickListener(v -> allSoftware());
        tile.setOnFocusChangeListener((v, f) -> {
            if (f) { select(v, "All Software", ""); footer.setText("Ⓐ OK"); }
        });
        padClick(tile);
        strip.addView(tile, new LinearLayout.LayoutParams(1, 1));
        all = tile;
    }

    void select(View tile, String name, CharSequence gameState) {
        if (selected != null && selected != tile) selected.setSelected(false);
        selected = tile;
        tile.setSelected(true);
        title.setText(name);
        state = gameState == null ? "" : gameState.toString();
        footer.setText(tile == all ? "Ⓐ OK" : "⊕ Options     Ⓐ Start");
        dockName.setText("");
        positionTitle();
        tile.post(() -> {
            if (selected != tile || !tile.isAttachedToWindow()) return;
            int l = tile.getLeft(), r = tile.getRight(), x = scroller.getScrollX(), w = scroller.getWidth();
            int edge = px(38);
            if (l < x + edge) scroller.smoothScrollTo(Math.max(0, l - edge), 0);
            else if (r > x + w - edge) scroller.smoothScrollTo(Math.max(0, r - w + edge), 0);
            positionTitle();
        });
    }

    private void positionTitle() {
        if (selected == null || selected.getWidth() == 0) { title.setTranslationX(0); return; }
        int w = Math.max(1, Math.min(titleWidth, (int) Math.ceil(title.getPaint().measureText(title.getText().toString())) + px(12)));
        LayoutParams lp = (LayoutParams) title.getLayoutParams();
        if (lp.width != w) { lp.width = w; title.setLayoutParams(lp); }
        int center = selected.getLeft() + selected.getWidth() / 2 - scroller.getScrollX();
        int x = Math.max(px(30), Math.min(center - w / 2, canvasW - px(30) - w));
        title.setTranslationX(x - titleLeft);
    }

    /** All Software: actual shared game actions in a grid, not a second library. */
    private void allSoftware() {
        if (entries.isEmpty()) {
            new AlertDialog.Builder(a).setTitle("All Software").setMessage("No games found. Add a game or rescan your folders.").setPositiveButton("OK", null).show();
            return;
        }
        ScrollView scroll = new ScrollView(a);
        GridLayout grid = new GridLayout(a);
        grid.setColumnCount(portrait ? 2 : 5);
        grid.setPadding(dp(10), dp(8), dp(10), dp(8));
        scroll.setBackgroundColor(bg);
        scroll.addView(grid);
        AlertDialog dialog = new AlertDialog.Builder(a).setTitle("All Software").setView(scroll).setNegativeButton("Back", null).create();
        int cols = portrait ? 2 : 5;
        int side = Math.max(dp(56), Math.min(dp(128), (canvasW - dp(70)) / cols - dp(8)));
        for (Entry e : entries) {
            LinearLayout cell = new LinearLayout(a);
            cell.setOrientation(LinearLayout.VERTICAL);
            cell.setGravity(Gravity.CENTER);
            cell.setFocusable(true);
            cell.setClickable(true);
            cell.setDefaultFocusHighlightEnabled(false);
            cell.setForeground(ring(false));
            TextView art = words(e.name, ink);
            art.setGravity(Gravity.CENTER);
            art.setSingleLine(true);
            art.setEllipsize(TextUtils.TruncateAt.END);
            Drawable source = e.art.getBackground();
            if (source != null && source.getConstantState() != null) {
                art.setBackground(source.getConstantState().newDrawable(a.getResources()).mutate());
                art.setTextColor(e.art.getCurrentTextColor());
            }
            cell.addView(art, new LinearLayout.LayoutParams(side, side));
            TextView label = words(e.name, ink);
            label.setTextSize(10);
            label.setSingleLine(true);
            label.setEllipsize(TextUtils.TruncateAt.END);
            cell.addView(label, new LinearLayout.LayoutParams(side, -2));
            GridLayout.LayoutParams gp = new GridLayout.LayoutParams();
            gp.setMargins(dp(4), dp(4), dp(4), dp(4));
            grid.addView(cell, gp);
            cell.setContentDescription(e.button.getContentDescription());
            cell.setOnClickListener(v -> { dialog.dismiss(); e.button.performClick(); });
            cell.setOnLongClickListener(v -> { dialog.dismiss(); return e.button.performLongClick(); });
            padClick(cell);
        }
        dialog.show();
    }

    private void action(String icon, String label, int color, Runnable run) {
        FrameLayout button = new FrameLayout(a);
        button.setFocusable(true);
        button.setClickable(true);
        button.setDefaultFocusHighlightEnabled(false);
        button.setBackground(circle(panel));
        button.setForeground(ring(true));
        button.setContentDescription(label);
        button.addView(new Glyph(icon, color, 0), new LayoutParams(-1, -1));
        button.setOnClickListener(v -> run.run());
        button.setOnFocusChangeListener((v, f) -> {
            if (f) {
                if (selected != null) selected.setSelected(false);
                title.setText("");
                dockName.setText(label);
                footer.setText("Ⓐ OK");
            }
        });
         padClick(button);
        dockButtons.add(button);
        dock.addView(button, new LinearLayout.LayoutParams(1, 1));
    }

    private void padClick(View v) {
        v.setOnKeyListener((button, code, event) -> {
            if (code != KeyEvent.KEYCODE_BUTTON_A) return false;
            if (event.getAction() == KeyEvent.ACTION_UP && !event.isCanceled()) button.performClick();
            return true;
        });
    }

    private int battery() {
        BatteryManager manager = (BatteryManager) a.getSystemService(Context.BATTERY_SERVICE);
        int level = manager == null ? -1 : manager.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY);
        return level >= 0 && level <= 100 ? level : -1;
    }

    private String networkKind() {
        try {
            ConnectivityManager cm = (ConnectivityManager) a.getSystemService(Context.CONNECTIVITY_SERVICE);
            NetworkCapabilities cap = cm == null ? null : cm.getNetworkCapabilities(cm.getActiveNetwork());
            if (cap != null && cap.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) return "wifi";
            if (cap != null && cap.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)) return "signal";
        } catch (SecurityException ignored) { /* no network permission */ }
        return "";
    }

    @Override protected void onMeasure(int widthSpec, int heightSpec) {
        int w = MeasureSpec.getSize(widthSpec), h = MeasureSpec.getSize(heightSpec);
        if (MeasureSpec.getMode(heightSpec) == MeasureSpec.UNSPECIFIED || h <= 0)
            h = Math.max(1, dp(a.getResources().getConfiguration().screenHeightDp));
        w = Math.max(1, w);
        boolean tall = h > w;
        float u = Math.min(w / (tall ? 720f : 1280f), h / (tall ? 900f : 720f));
        if (u <= 0f) u = 1f;
        int cw = Math.max(1, Math.round((tall ? 720 : 1280) * u));
        int ch = Math.max(1, Math.round((tall ? 900 : 720) * u));
        if (cw != canvasW || ch != canvasH || tall != portrait) {
            canvasW = cw; canvasH = ch; portrait = tall; scale = u;
            geometry();
        }
        super.onMeasure(MeasureSpec.makeMeasureSpec(w, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(h, MeasureSpec.EXACTLY));
    }

    private void geometry() {
        int rw = portrait ? 720 : 1280, rh = portrait ? 900 : 720;
        LayoutParams stageParams = (LayoutParams) stage.getLayoutParams();
        stageParams.width = canvasW; stageParams.height = canvasH;
        stageParams.gravity = Gravity.CENTER;
        place(avatar, 60, 34, 62, 62);
        avatar.setPadding(px(5), px(5), px(5), px(5));
        place(status, rw - 420, 38, 360, 52);
        for (int i = 0; i < status.getChildCount(); i++) {
            View v = status.getChildAt(i);
            if (v instanceof TextView) ((TextView) v).setTextSize(TypedValue.COMPLEX_UNIT_PX, px(25));
            else { v.getLayoutParams().width = px(38); v.getLayoutParams().height = px(28); }
        }
        titleLeft = px(46);
        titleWidth = px(portrait ? 620 : 760);
        place(title, 46, portrait ? 184 : 137, portrait ? 620 : 760, 46);
        title.setTextSize(TypedValue.COMPLEX_UNIT_PX, px(30));
        int rowY = portrait ? 235 : 183;
        tileSide = portrait ? 252 : 272;
        place(scroller, 0, rowY, rw, tileSide + 8);
        strip.setPadding(px(42), 0, px(42), 0);
        for (Entry e : entries) {
            configureTile(e.button, tileSide);
            e.art.setTextSize(TypedValue.COMPLEX_UNIT_PX, px(88));
        }
        if (all != null) {
            configureTile(all, tileSide);
            all.setPadding(px(78), px(78), px(78), px(78));
            all.setBackgroundColor(Color.TRANSPARENT);
        }
        int dockY = portrait ? 600 : 505;
        int spacing = portrait ? 14 : 18;
        int diameter = portrait ? 80 : 72;
        int dockWidth = dockButtons.size() * (diameter + spacing);
        place(dock, (rw - dockWidth) / 2, dockY, dockWidth, diameter + 12);
        for (View v : dockButtons) {
            LinearLayout.LayoutParams lp = (LinearLayout.LayoutParams) v.getLayoutParams();
            lp.width = px(diameter); lp.height = px(diameter);
            lp.setMargins(px(spacing / 2), 0, px(spacing / 2), 0);
            v.setForeground(ring(true));
        }
        place(dockName, 40, dockY + diameter + 12, rw - 80, 32);
        dockName.setTextSize(TypedValue.COMPLEX_UNIT_PX, px(22));
        place(rule, 30, rh - 73, rw - 60, 1);
        place(controller, 62, rh - 62, 76, 48);
        controller.setTextSize(TypedValue.COMPLEX_UNIT_PX, px(32));
        place(footer, rw - (portrait ? 550 : 600), rh - 62, portrait ? 510 : 560, 48);
        footer.setTextSize(TypedValue.COMPLEX_UNIT_PX, px(23));
        avatar.setForeground(ring(true));
        positionTitle();
    }

    private void configureTile(View v, int size) {
        LinearLayout.LayoutParams lp = (LinearLayout.LayoutParams) v.getLayoutParams();
        lp.width = px(size); lp.height = px(size);
        lp.rightMargin = px(1);
        v.setPadding(px(8), px(8), px(8), px(8));
        v.setForeground(ring(false));
    }

    private void place(View view, int x, int y, int w, int h) {
        LayoutParams lp = new LayoutParams(px(w), Math.max(1, px(h)), Gravity.TOP | Gravity.LEFT);
        lp.leftMargin = px(x); lp.topMargin = px(y);
        view.setLayoutParams(lp);
    }

    private StateListDrawable ring(boolean round) {
        StateListDrawable states = new StateListDrawable();
        states.addState(new int[] {android.R.attr.state_focused}, border(round, cyan, 5));
        states.addState(new int[] {android.R.attr.state_selected}, border(round, cyan, 4));
        states.addState(new int[0], border(round, Color.TRANSPARENT, 0));
        return states;
    }
    private GradientDrawable border(boolean round, int color, int width) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(Color.TRANSPARENT);
        d.setShape(round ? GradientDrawable.OVAL : GradientDrawable.RECTANGLE);
        if (width > 0) d.setStroke(Math.max(1, px(width)), color);
        return d;
    }
    private GradientDrawable circle(int color) {
        GradientDrawable d = new GradientDrawable();
        d.setShape(GradientDrawable.OVAL); d.setColor(color); return d;
    }
    private TextView words(String value, int color) {
        TextView t = new TextView(a);
        t.setText(value); t.setTextColor(color);
        t.setTypeface(Typeface.create("sans-serif", Typeface.NORMAL));
        t.setIncludeFontPadding(false);
        return t;
    }
    private int px(float n) { return Math.round(n * scale); }
    private int dp(float n) { return Math.round(n * getResources().getDisplayMetrics().density); }

    /** Small original vector pictograms: the actions are Peanuts functions, not Nintendo services. */
    private final class Glyph extends View {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final String kind;
        private final int color, value;
        Glyph(String kind, int color, int value) {
            super(ConsoleHome.this.a); this.kind = kind; this.color = color; this.value = value;
            setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        }
        @Override protected void onDraw(Canvas c) {
            super.onDraw(c);
            float s = Math.min(getWidth(), getHeight()) / 72f;
            if (s <= 0) return;
            c.save();
            c.translate((getWidth() - 72 * s) / 2f, (getHeight() - 72 * s) / 2f);
            c.scale(s, s);
            paint.setColor(color); paint.setStyle(Paint.Style.STROKE); paint.setStrokeWidth(3.6f);
            paint.setStrokeCap(Paint.Cap.ROUND); paint.setStrokeJoin(Paint.Join.ROUND);
            switch (kind) {
                case "add":
                    c.drawRoundRect(new RectF(20, 25, 52, 52), 3, 3, paint);
                    c.drawLine(28, 25, 28, 19, paint); c.drawLine(28, 19, 44, 19, paint); c.drawLine(44, 19, 44, 25, paint);
                    c.drawLine(29, 38, 43, 38, paint); c.drawLine(36, 31, 36, 45, paint); break;
                case "rescan":
                    c.drawArc(new RectF(20, 20, 52, 52), 38, 296, false, paint);
                    c.drawLine(51, 21, 51, 33, paint); c.drawLine(51, 33, 40, 30, paint); break;
                case "builds":
                    c.drawRect(20, 21, 52, 51, paint);
                    for (int i = 0; i < 3; i++) { c.drawLine(27, 28 + i * 8, 45, 28 + i * 8, paint); } break;
                case "settings":
                    c.drawCircle(36, 36, 13, paint); c.drawCircle(36, 36, 5, paint);
                    for (int i = 0; i < 8; i++) {
                        c.save(); c.rotate(45 * i, 36, 36); c.drawLine(36, 16, 36, 23, paint); c.restore();
                    } break;
                case "grid":
                    paint.setStyle(Paint.Style.FILL);
                    paint.setColor(panel); c.drawCircle(36, 36, 35, paint);
                    paint.setColor(color); paint.setStyle(Paint.Style.STROKE);
                    for (int y = 0; y < 2; y++) for (int x = 0; x < 2; x++)
                        c.drawRect(23 + 15 * x, 23 + 15 * y, 34 + 15 * x, 34 + 15 * y, paint);
                    break;
                case "user":
                    c.drawCircle(36, 27, 11, paint); c.drawArc(new RectF(16, 38, 56, 65), 180, 180, false, paint); break;
                case "controller":
                    c.drawRoundRect(new RectF(15, 23, 57, 49), 11, 11, paint);
                    c.drawLine(23, 36, 35, 36, paint); c.drawLine(29, 30, 29, 42, paint);
                    paint.setStyle(Paint.Style.FILL);
                    c.drawCircle(43, 32, 2.8f, paint); c.drawCircle(49, 39, 2.8f, paint); break;
                case "wifi":
                    for (int i = 0; i < 3; i++) {
                        int r = 27 - i * 8;
                        c.drawArc(new RectF(36-r, 56-r, 36+r, 56+r), 224, 92, false, paint);
                    }
                    paint.setStyle(Paint.Style.FILL); c.drawCircle(36, 55, 3.5f, paint); break;
                case "signal":
                    paint.setStyle(Paint.Style.FILL);
                    for (int i = 0; i < 4; i++) c.drawRect(12 + 13*i, 55 - (i+1)*9, 20 + 13*i, 55, paint);
                    break;
                case "battery":
                    c.drawRect(5, 23, 62, 49, paint); c.drawLine(66, 30, 66, 42, paint);
                    if (value >= 0) { paint.setStyle(Paint.Style.FILL); c.drawRect(9, 27, 9 + 49 * value / 100f, 45, paint); } break;
                default: break;
            }
            c.restore();
        }
    }
}
