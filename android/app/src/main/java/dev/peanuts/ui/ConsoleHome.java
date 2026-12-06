package dev.peanuts.ui;

import android.app.Activity;
import android.content.Context;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.StateListDrawable;
import android.os.BatteryManager;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextClock;
import android.widget.TextView;

import java.util.WeakHashMap;

/**
 * Optional console-style Home. Independent Android Views implementation inspired by QPlay's
 * horizontal library, focus outline and lower dock. No QPlay source, images or resources.
 * Library owns every game, cover, state and action; this class only arranges the views.
 */
final class ConsoleHome extends LinearLayout {
    private static final int BG = 0xff24262b, PANEL = 0xff363941, INK = Color.WHITE;
    private static final int CYAN = 0xff52e0e1, MUTED = 0xffb8bbc3;
    private static final WeakHashMap<ScrollView, Drawable> backgrounds = new WeakHashMap<>();
    private static final WeakHashMap<View, Integer> headers = new WeakHashMap<>();
    private final Activity a;
    private final int coverDp;
    private final HorizontalScrollView scroller;
    private final LinearLayout strip;
    private final TextView title, detail;
    private View selected;

    /** The original page keeps its insets, accessibility, and lifecycle. Restore its chrome on exit. */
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
        if (on) {
            if (!backgrounds.containsKey(page)) backgrounds.put(page, page.getBackground());
            page.setBackgroundColor(BG);
        } else if (backgrounds.containsKey(page)) {
            page.setBackground(backgrounds.remove(page));
        }
    }

    ConsoleHome(Activity activity, int heightDp, int widthDp, int count, int building,
                boolean scanning, boolean accessNeeded, Runnable add, Runnable settings,
                Runnable builds, Runnable original, Runnable rescan) {
        super(activity);
        a = activity;
        setOrientation(VERTICAL);
        setGravity(Gravity.CENTER_VERTICAL);
        setBackgroundColor(BG);
        setPadding(dp(4), dp(4), dp(4), dp(12));
        boolean wide = widthDp > heightDp;
        coverDp = Math.max(88, Math.min(210, wide ? heightDp - 184 : widthDp / 2));
        LinearLayout head = row();
        TextView profile = words("Peanuts Native", 17, INK, true);
        head.addView(profile, new LayoutParams(0, -2, 1));
        TextClock clock = new TextClock(a);
        clock.setTextColor(INK);
        clock.setTextSize(15);
        head.addView(clock);
        BatteryManager bm = (BatteryManager) a.getSystemService(Context.BATTERY_SERVICE);
        int battery = bm == null ? -1 : bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY);
        if (battery >= 0 && battery <= 100) {
            TextView charge = words("  " + battery + "%", 15, INK, false);
            head.addView(charge);
        }
        addView(head, new LayoutParams(-1, -2));
        title = words(count == 0 ? "Your games" : "", 18, CYAN, true);
        title.setSingleLine(true);
        title.setEllipsize(TextUtils.TruncateAt.END);
        addView(title, gap(10));
        scroller = new HorizontalScrollView(a);
        scroller.setHorizontalScrollBarEnabled(false);
        scroller.setFillViewport(false);
        scroller.setOverScrollMode(OVER_SCROLL_NEVER);
        strip = row();
        strip.setGravity(Gravity.CENTER_VERTICAL);
        strip.setPadding(dp(3), dp(5), dp(3), dp(5));
        scroller.addView(strip, new FrameLayout.LayoutParams(-2, -2));
        addView(scroller, gap(2));
        detail = words(scanning ? "Scanning library…" : count == 0 ? "Add a game or rescan your folders." : "", 13, MUTED, false);
        detail.setSingleLine(true);
        detail.setEllipsize(TextUtils.TruncateAt.END);
        addView(detail, gap(3));
        if (accessNeeded) addView(words("File access is needed for some games. Open Settings or add a game.", 12, MUTED, false), gap(4));
        HorizontalScrollView dockScroll = new HorizontalScrollView(a);
        dockScroll.setHorizontalScrollBarEnabled(false);
        dockScroll.setFillViewport(true);
        LinearLayout dock = row();
        dock.setGravity(Gravity.CENTER);
        action(dock, "+", "Add game", add);
        action(dock, "↻", "Rescan", rescan);
        action(dock, "▤", building > 0 ? "Builds (" + building + ")" : "Builds", builds);
        action(dock, "⚙", "Settings", settings);
        action(dock, "▦", "Original", original);
        dockScroll.addView(dock, new FrameLayout.LayoutParams(-2, -2));
        addView(dockScroll, gap(8));
        View rule = new View(a);
        rule.setBackgroundColor(0xff555961);
        addView(rule, new LayoutParams(-1, dp(1)));
        TextView help = words("A  Open     Y  Game page     Hold  Options", 12, MUTED, false);
        help.setGravity(Gravity.END);
        addView(help, gap(6));
    }

    int coverDp() { return coverDp; }

    View addCover(FrameLayout art, String name, CharSequence description) {
        FrameLayout tile = new FrameLayout(a);
        tile.setPadding(dp(4), dp(4), dp(4), dp(4));
        tile.setBackground(outline());
        tile.setDefaultFocusHighlightEnabled(false);
        tile.setFocusable(true);
        tile.setClickable(true);
        tile.setContentDescription(description);
        tile.addView(art, new FrameLayout.LayoutParams(-1, -1));
        LayoutParams lp = new LayoutParams(dp(coverDp + 8), dp(coverDp + 8));
        lp.rightMargin = dp(7);
        strip.addView(tile, lp);
        return tile;
    }

    void select(View tile, String name, CharSequence state) {
        if (selected != null && selected != tile) selected.setSelected(false);
        selected = tile;
        tile.setSelected(true);
        title.setText(name);
        detail.setText(state);
        // Keep D-pad selection inside the viewport, including after a rebuild or return from a game.
        tile.post(() -> {
            if (selected != tile || !tile.isAttachedToWindow()) return;
            int l = tile.getLeft(), r = tile.getRight(), x = scroller.getScrollX(), w = scroller.getWidth();
            if (l < x) scroller.smoothScrollTo(l, 0);
            else if (r > x + w) scroller.smoothScrollTo(r - w, 0);
        });
    }

    private void action(LinearLayout dock, String glyph, String label, Runnable run) {
        LinearLayout button = new LinearLayout(a);
        button.setOrientation(VERTICAL);
        button.setGravity(Gravity.CENTER);
        button.setPadding(dp(7), dp(2), dp(7), dp(3));
        button.setFocusable(true);
        button.setClickable(true);
        button.setDefaultFocusHighlightEnabled(false);
        button.setBackground(outline());
        button.setContentDescription(label);
        TextView icon = words(glyph, 24, INK, true);
        icon.setGravity(Gravity.CENTER);
        GradientDrawable circle = new GradientDrawable();
        circle.setShape(GradientDrawable.OVAL);
        circle.setColor(PANEL);
        icon.setBackground(circle);
        button.addView(icon, new LayoutParams(dp(42), dp(42)));
        TextView text = words(label, 11, INK, false);
        text.setGravity(Gravity.CENTER);
        button.addView(text, gap(3));
        button.setOnClickListener(v -> run.run());
        button.setOnKeyListener((v, code, e) -> {
            if (code != android.view.KeyEvent.KEYCODE_BUTTON_A) return false;
            if (e.getAction() == android.view.KeyEvent.ACTION_UP && !e.isCanceled()) v.performClick();
            return true;
        });
        dock.addView(button, new LayoutParams(-2, -2));
    }

    private StateListDrawable outline() {
        StateListDrawable d = new StateListDrawable();
        d.addState(new int[] {android.R.attr.state_focused}, border(CYAN, 3));
        d.addState(new int[] {android.R.attr.state_selected}, border(CYAN, 2));
        d.addState(new int[0], border(0xff41444b, 1));
        return d;
    }
    private GradientDrawable border(int color, int stroke) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(BG); d.setCornerRadius(dp(4)); d.setStroke(dp(stroke), color);
        return d;
    }
    private LinearLayout row() {
        LinearLayout r = new LinearLayout(a); r.setOrientation(HORIZONTAL); r.setGravity(Gravity.CENTER_VERTICAL); return r;
    }
    private TextView words(String value, int sp, int color, boolean bold) {
        TextView t = new TextView(a); t.setText(value); t.setTextSize(sp); t.setTextColor(color);
        if (bold) t.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        return t;
    }
    private LayoutParams gap(int top) {
        LayoutParams p = new LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        p.topMargin = dp(top); return p;
    }
    private int dp(float n) { return Math.round(n * getResources().getDisplayMetrics().density); }
}
