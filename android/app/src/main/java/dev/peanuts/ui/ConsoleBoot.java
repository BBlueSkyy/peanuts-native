package dev.peanuts.ui;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.os.SystemClock;
import android.view.View;

/**
 * Console Home's game-start art. Drawn locally, without extracting/copying any
 * QPlay or console firmware assets. Reference: the owner's corner-logo video.
 * Not a system boot, and no artificial wait or game-specific card.
 */
public final class ConsoleBoot extends View {
    public static final String EXTRA = "pn_console_boot";
    private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF rect = new RectF();
    private final long at = SystemClock.uptimeMillis();

    public ConsoleBoot(Context c) {
        super(c);
        setBackgroundColor(Color.BLACK);
        setContentDescription("Game starting");
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_YES);
    }

    @Override protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        // Work in the aspect-independent 320-high coordinate system of the reference.
        float unit = Math.min(getWidth() / 720f, getHeight() / 320f);
        if (unit <= 0) return;
        canvas.save();
        canvas.scale(unit, unit);
        float w = getWidth() / unit, h = getHeight() / unit;
        long ms = Math.max(0, SystemClock.uptimeMillis() - at);
        boolean motion = Motion.on() && ValueAnimator.areAnimatorsEnabled();
        int alpha = motion ? Math.min(255, (int)(255 * ms / 200f)) : 255;
        p.setColor(Color.WHITE);
        p.setAlpha(alpha);
        p.setStrokeWidth(1);
        p.setStyle(Paint.Style.STROKE);
        rect.set(17, 23, 61, 33);
        canvas.drawRoundRect(rect, 5, 5, p);
        p.setStyle(Paint.Style.FILL);
        p.setTypeface(Typeface.create("sans-serif", Typeface.BOLD));
        p.setTextAlign(Paint.Align.CENTER);
        p.setTextSize(7.2f);
        canvas.drawText("Nintendo", 39, 30.4f, p);

        float x = w - 88, y = h - 41;
        // A brief separation/snap of the two controller halves, then still while the
        // real game's existing first-frame detector decides when to remove the view.
        float shift = motion ? 5f * Math.max(0f, 1f - Math.max(0f, ms - 120f) / 460f) : 0f;
        p.setStyle(Paint.Style.STROKE);
        p.setStrokeWidth(1.4f);
        rect.set(x, y, x + 6, y + 14);
        canvas.drawRoundRect(rect, 2.6f, 2.6f, p);
        p.setStyle(Paint.Style.FILL);
        canvas.drawCircle(x + 3, y + 4, 1.25f, p);
        rect.set(x + 8, y - shift, x + 14, y + 14 - shift);
        canvas.drawRoundRect(rect, 2.6f, 2.6f, p);
        p.setColor(Color.BLACK);
        canvas.drawCircle(x + 11, y + 10 - shift, 1.25f, p);
        p.setColor(Color.WHITE); p.setAlpha(alpha);
        p.setTextAlign(Paint.Align.LEFT);
        p.setTextSize(6.1f);
        canvas.drawText("N I N T E N D O", x + 18, y + 5, p);
        p.setTextSize(11f);
        canvas.drawText("SWITCH", x + 18, y + 14, p);
        canvas.restore();
        if (motion && ms < 620 && isAttachedToWindow()) postInvalidateOnAnimation();
    }
}
