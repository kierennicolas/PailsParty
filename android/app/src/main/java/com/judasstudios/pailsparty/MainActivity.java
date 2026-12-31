/*
 * Pail's Party on Android: the screen, the touch buttons and the sound.
 *
 * The game itself is the RISC OS program, running in native code (see
 * jni/platform.c).  This side shows its 640x480 picture as big as will
 * fit, turns touches into the keys the game asks about, and plays the
 * notes it makes.
 */
package com.judasstudios.pailsparty;

import android.app.Activity;
import android.content.Context;
import android.content.res.AssetManager;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioTrack;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public class MainActivity extends Activity {
    static {
        System.loadLibrary("pailsparty");
    }

    static native void nativeStart(String dir);
    static native int nativeRender(Bitmap picture);
    static native void nativeKey(int key, boolean down);
    static native void nativeMouse(int x, int y, int buttons);
    static native boolean nativeMouseWanted();
    static native void nativeAudio(short[] samples, int count);
    static native void nativePause(boolean paused);
    static native boolean nativeFinished();
    static native String nativeMessage();
    static native int nativeHints();

    /* What nativeHints() says about the game just now */
    static final int HINT_MICK = 1;         /* The Mick has been found (Act 3)     */
    static final int HINT_MICK_NOW = 2;     /* standing at a jet pad: MICK works    */
    static final int HINT_FORCE = 4;        /* double force has been bought         */
    static final int HINT_FORCE_NOW = 8;    /* ...and can be switched on            */
    static final int HINT_BOMB = 16;        /* carrying Dank Bombs                  */
    static final int HINT_HOUSE = 32;       /* in the 3D house: Tab is its MAP, and
                                               the up and down arrows walk          */

    /* The key numbers the game asks RISC OS about */
    static final int K_LEFT = 26, K_RIGHT = 122, K_UP = 58, K_DOWN = 42;
    static final int K_SPACE = 99, K_X = 67, K_RETURN = 74, K_ESCAPE = 113;
    static final int K_ALT = 3, K_TAB = 97, K_P = 56, K_S = 82, K_B = 101;

    static final int RATE = 22050;      /* the same as RATE in platform.c */

    private static boolean started;
    private String version = "";        /* shown small in a corner of the screen */
    private GameView view;
    private Thread sound;
    private volatile boolean soundOn;

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
                | WindowManager.LayoutParams.FLAG_FULLSCREEN);
        setVolumeControlStream(AudioManager.STREAM_MUSIC);

        File dir = new File(getFilesDir(), "game");
        try {
            copyAssets("game", dir);
        } catch (IOException e) {
            /* the game says what is missing when it starts */
        }
        try {
            version = "v" + getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
        } catch (Exception e) {
            version = "";
        }
        view = new GameView(this);
        setContentView(view);
        if (!started) {
            started = true;
            nativeStart(dir.getAbsolutePath());
        }
    }

    /* The levels and pictures travel inside the app; the game wants them
       as ordinary files.  Worlds made in the level maker are never
       overwritten. */
    private void copyAssets(String from, File to) throws IOException {
        AssetManager assets = getAssets();
        String[] inside = assets.list(from);
        if (inside != null && inside.length > 0) {
            to.mkdirs();
            for (String name : inside) copyAssets(from + "/" + name, new File(to, name));
            return;
        }
        File parent = to.getParentFile();
        if (to.exists() && parent != null && parent.getName().equals("Worlds")) return;
        InputStream in;
        try {
            in = assets.open(from);
        } catch (IOException e) {
            return;                     /* an empty folder */
        }
        OutputStream out = new FileOutputStream(to);
        byte[] buffer = new byte[65536];
        int n;
        while ((n = in.read(buffer)) > 0) out.write(buffer, 0, n);
        out.close();
        in.close();
    }

    private void hideBars() {
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
    }

    @Override
    public void onWindowFocusChanged(boolean focus) {
        super.onWindowFocusChanged(focus);
        if (focus) hideBars();
    }

    @Override
    protected void onResume() {
        super.onResume();
        hideBars();
        nativePause(false);
        soundOn = true;
        sound = new Thread("sound") {
            @Override
            public void run() {
                playSound();
            }
        };
        sound.start();
    }

    @Override
    protected void onPause() {
        super.onPause();
        nativePause(true);
        soundOn = false;
        if (view != null) view.letGo();
    }

    private void playSound() {
        AudioTrack track = null;
        try {
            int smallest = AudioTrack.getMinBufferSize(RATE,
                    AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT);
            track = new AudioTrack(AudioManager.STREAM_MUSIC, RATE,
                    AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT,
                    Math.max(smallest, 4096), AudioTrack.MODE_STREAM);
            short[] samples = new short[512];
            track.play();
            while (soundOn) {
                nativeAudio(samples, samples.length);
                track.write(samples, 0, samples.length);
            }
            track.stop();
        } catch (RuntimeException e) {
            /* no sound on this device: the game carries on silently */
        } finally {
            if (track != null) track.release();
        }
    }

    /* A keyboard or a game controller works too */
    private static int keyFor(int code) {
        switch (code) {
            case KeyEvent.KEYCODE_DPAD_LEFT:   return K_LEFT;
            case KeyEvent.KEYCODE_DPAD_RIGHT:  return K_RIGHT;
            case KeyEvent.KEYCODE_DPAD_UP:     return K_UP;
            case KeyEvent.KEYCODE_DPAD_DOWN:   return K_DOWN;
            case KeyEvent.KEYCODE_SPACE:
            case KeyEvent.KEYCODE_DPAD_CENTER:
            case KeyEvent.KEYCODE_BUTTON_A:    return K_SPACE;
            case KeyEvent.KEYCODE_X:
            case KeyEvent.KEYCODE_BUTTON_X:
            case KeyEvent.KEYCODE_BUTTON_B:    return K_X;
            case KeyEvent.KEYCODE_ENTER:       return K_RETURN;
            case KeyEvent.KEYCODE_ESCAPE:
            case KeyEvent.KEYCODE_BACK:
            case KeyEvent.KEYCODE_BUTTON_START: return K_ESCAPE;
            case KeyEvent.KEYCODE_TAB:
            case KeyEvent.KEYCODE_BUTTON_L1:   return K_TAB;
            case KeyEvent.KEYCODE_ALT_LEFT:
            case KeyEvent.KEYCODE_ALT_RIGHT:
            case KeyEvent.KEYCODE_BUTTON_R1:   return K_ALT;
            case KeyEvent.KEYCODE_B:
            case KeyEvent.KEYCODE_BUTTON_Y:    return K_B;
            case KeyEvent.KEYCODE_P:           return K_P;
            case KeyEvent.KEYCODE_S:           return K_S;
            default:                           return 0;
        }
    }

    @Override
    public boolean onKeyDown(int code, KeyEvent event) {
        int key = keyFor(code);
        if (key == 0) return super.onKeyDown(code, event);
        nativeKey(key, true);
        return true;
    }

    @Override
    public boolean onKeyUp(int code, KeyEvent event) {
        int key = keyFor(code);
        if (key == 0) return super.onKeyUp(code, event);
        nativeKey(key, false);
        return true;
    }

    /* One button on the glass */
    static final class Button {
        final int key;
        String label;                   /* (the Tab button is MICK or MAP)   */
        final String small;
        float x, y, r;
        boolean down;
        boolean shown = true;           /* hidden buttons cannot be pressed   */
        boolean glow;                   /* lit up: pressing it does something */

        Button(int key, String label, String small) {
            this.key = key;
            this.label = label;
            this.small = small;
        }

        void put(float x, float y, float r) {
            this.x = x;
            this.y = y;
            this.r = r;
        }
    }

    final class GameView extends View {
        private final Bitmap picture = Bitmap.createBitmap(640, 480, Bitmap.Config.ARGB_8888);
        private final Paint smooth = new Paint(Paint.FILTER_BITMAP_FLAG);
        private final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint edge = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint words = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path arrow = new Path();
        private final RectF where = new RectF();    /* where the picture goes */

        /* Playing: arrows on the left, jump and fire on the right.  The small
           word on a button is the key the game's own messages talk about. */
        private final Button left = new Button(K_LEFT, "<", null), right = new Button(K_RIGHT, ">", null);
        private final Button up = new Button(K_UP, "^", null), down = new Button(K_DOWN, "v", null);
        private final Button jump = new Button(K_SPACE, "JUMP", "SPACE"), fire = new Button(K_X, "FIRE", "X");
        private final Button mick = new Button(K_TAB, "MICK", "Tab"), force = new Button(K_ALT, "x2", "Alt");
        private final Button bomb = new Button(K_B, "BOMB", "B");
        private final Button pause = new Button(K_ESCAPE, "II", "Esc");
        private final Button[] playing = { left, right, up, down, jump, fire, mick, force, bomb, pause };

        /* In the level maker a finger is the mouse, so only three small
           buttons stay, out at the edges */
        private final Button scrollLeft = new Button(K_LEFT, "<", null), scrollRight = new Button(K_RIGHT, ">", null);
        private final Button leave = new Button(K_ESCAPE, "II", "Esc");
        private final Button[] making = { scrollLeft, scrollRight, leave };

        private final boolean[] want = new boolean[256];    /* keys the fingers ask for */
        private final boolean[] sent = new boolean[256];    /* keys the game has been told */
        private final boolean[] onButton = new boolean[32]; /* finger first came down on a button */
        private boolean mouseMode;
        private int mouseX, mouseY, hints = -1;
        private float unit = 1f, tall = 1f;
        private float tapLeft, tapRight;    /* the middle of the screen, clear of the buttons */
        private String message;             /* set if the game had to give up */

        GameView(Context context) {
            super(context);
            setFocusable(true);
            setFocusableInTouchMode(true);
            edge.setStyle(Paint.Style.STROKE);
            words.setTextAlign(Paint.Align.CENTER);
            words.setFakeBoldText(true);
        }

        @Override
        protected void onSizeChanged(int w, int h, int oldW, int oldH) {
            float u = Math.min(h / 10f, w / 16f);

            /* the picture: as big as fits, in the middle, keeping its shape */
            float scale = Math.min(w / 640f, h / 480f);
            float pw = 640 * scale, ph = 480 * scale;
            where.set((w - pw) / 2, (h - ph) / 2, (w + pw) / 2, (h + ph) / 2);

            left.put(1.25f * u, h - 2.2f * u, 1.0f * u);
            right.put(3.55f * u, h - 2.2f * u, 1.0f * u);
            unit = u;
            tall = h;
            placeUpDown((hints & HINT_HOUSE) != 0 && hints != -1);
            jump.put(w - 1.5f * u, h - 1.7f * u, 1.2f * u);
            fire.put(w - 3.9f * u, h - 1.3f * u, 0.95f * u);
            mick.put(w - 1.2f * u, h - 4.3f * u, 0.7f * u);
            force.put(w - 3.0f * u, h - 3.6f * u, 0.7f * u);
            bomb.put(w - 5.9f * u, h - 1.0f * u, 0.8f * u);
            pause.put(w - 0.8f * u, 0.8f * u, 0.6f * u);
            tapLeft = right.x + right.r * 1.4f;
            tapRight = bomb.x - bomb.r * 1.4f;

            scrollLeft.put(0.7f * u, h / 2f, 0.6f * u);
            scrollRight.put(w - 0.7f * u, h / 2f, 0.6f * u);
            leave.put(w - 0.8f * u, 0.8f * u, 0.6f * u);
            edge.setStrokeWidth(Math.max(2f, u / 30f));
        }

        /* Up and down are small while they only jump and duck; in the 3D
           house they are how you walk, so there they are full size. */
        private void placeUpDown(boolean walking) {
            if (walking) {
                up.put(2.4f * unit, tall - 4.2f * unit, 0.95f * unit);
                down.put(2.4f * unit, tall - 0.8f * unit, 0.75f * unit);
            } else {
                up.put(2.4f * unit, tall - 4.0f * unit, 0.7f * unit);
                down.put(2.4f * unit, tall - 0.75f * unit, 0.7f * unit);
            }
        }

        /* Every key up: used when the buttons change or the app is put away */
        void letGo() {
            for (Button b : playing) b.down = false;
            for (Button b : making) b.down = false;
            for (int k = 0; k < 256; k++) {
                if (sent[k]) {
                    sent[k] = false;
                    nativeKey(k, false);
                }
            }
            nativeMouse(mouseX, mouseY, 0);
        }

        /* The button under a finger: the nearest one it is close enough to */
        private Button under(Button[] buttons, float x, float y) {
            Button best = null;
            float bestD = 0;
            for (Button b : buttons) {
                if (!b.shown) continue;
                float dx = x - b.x, dy = y - b.y, d = dx * dx + dy * dy, reach = b.r * 1.2f;
                if (d <= reach * reach && (best == null || d < bestD)) {
                    best = b;
                    bestD = d;
                }
            }
            return best;
        }

        @Override
        public boolean onTouchEvent(MotionEvent event) {
            int action = event.getActionMasked();
            int lifted = (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_POINTER_UP)
                    ? event.getActionIndex() : -1;
            Button[] buttons = mouseMode ? making : playing;
            boolean onPicture = false;

            if (message != null) {      /* the game has stopped: a tap closes the app */
                if (action == MotionEvent.ACTION_DOWN) {
                    finish();
                    System.exit(0);
                }
                return true;
            }
            if (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_POINTER_DOWN) {
                int i = event.getActionIndex(), id = event.getPointerId(i);
                if (id >= 0 && id < onButton.length)
                    onButton[id] = under(buttons, event.getX(i), event.getY(i)) != null;
            }
            for (Button b : buttons) b.down = false;
            if (action != MotionEvent.ACTION_CANCEL) {
                for (int i = 0; i < event.getPointerCount(); i++) {
                    if (i == lifted) continue;
                    float x = event.getX(i), y = event.getY(i);
                    int id = event.getPointerId(i);
                    Button b = under(buttons, x, y);
                    if (b != null) {
                        b.down = true;
                        continue;
                    }
                    /* A finger on the picture itself.  One that began on a button
                       and slid off does not count, nor (while playing) one beside
                       the buttons, so a thumb that strays does not make you jump. */
                    if (onPicture || !where.contains(x, y)) continue;
                    if (id < 0 || id >= onButton.length || onButton[id]) continue;
                    if (!mouseMode && (x < tapLeft || x > tapRight)) continue;
                    onPicture = true;
                    mouseX = (int) ((x - where.left) * 640 / where.width());
                    mouseY = (int) ((y - where.top) * 480 / where.height());
                }
            }

            /* Work out which keys are wanted, and tell the game what changed.
               While playing, a tap on the middle of the picture is the same as
               JUMP (SPACE), so "tap to carry on" works in the story and menus. */
            for (Button b : buttons) want[b.key] = false;
            want[K_SPACE] = false;
            for (Button b : buttons) if (b.down) want[b.key] = true;
            if (onPicture && !mouseMode) want[K_SPACE] = true;
            for (int k = 0; k < 256; k++) {
                if (want[k] != sent[k]) {
                    sent[k] = want[k];
                    nativeKey(k, want[k]);
                }
            }
            /* In the level maker a finger on the picture is the mouse, with
               its left button (4) held down */
            nativeMouse(mouseX, mouseY, onPicture && mouseMode ? 4 : 0);
            return true;
        }

        private void drawButton(Canvas canvas, Button b) {
            if (!b.shown) return;
            if (b.down) fill.setColor(Color.argb(150, 255, 224, 64));
            else if (b.glow) fill.setColor(Color.argb(130, 64, 224, 255));
            else fill.setColor(Color.argb(60, 255, 255, 255));
            edge.setColor(Color.argb(170, 255, 255, 255));
            canvas.drawCircle(b.x, b.y, b.r, fill);
            canvas.drawCircle(b.x, b.y, b.r, edge);
            fill.setColor(Color.argb(220, 255, 255, 255));
            float s = b.r * 0.45f;
            arrow.rewind();
            if (b.label.equals("<")) {
                arrow.moveTo(b.x - s, b.y); arrow.lineTo(b.x + s * 0.7f, b.y - s); arrow.lineTo(b.x + s * 0.7f, b.y + s);
            } else if (b.label.equals(">")) {
                arrow.moveTo(b.x + s, b.y); arrow.lineTo(b.x - s * 0.7f, b.y - s); arrow.lineTo(b.x - s * 0.7f, b.y + s);
            } else if (b.label.equals("^")) {
                arrow.moveTo(b.x, b.y - s); arrow.lineTo(b.x - s, b.y + s * 0.7f); arrow.lineTo(b.x + s, b.y + s * 0.7f);
            } else if (b.label.equals("v")) {
                arrow.moveTo(b.x, b.y + s); arrow.lineTo(b.x - s, b.y - s * 0.7f); arrow.lineTo(b.x + s, b.y - s * 0.7f);
            } else {
                float lift = b.small != null ? b.r * 0.14f : 0f;
                words.setColor(Color.argb(230, 255, 255, 255));
                words.setTextSize(b.r * (b.label.length() > 2 ? 0.5f : 0.7f));
                canvas.drawText(b.label, b.x, b.y - lift + words.getTextSize() * 0.36f, words);
                if (b.small != null) {
                    words.setColor(Color.argb(170, 255, 255, 255));
                    words.setTextSize(b.r * 0.3f);
                    canvas.drawText(b.small, b.x, b.y + b.r * 0.62f, words);
                }
                return;
            }
            arrow.close();
            canvas.drawPath(arrow, fill);
        }

        @Override
        protected void onDraw(Canvas canvas) {
            nativeRender(picture);
            boolean wanted = nativeMouseWanted();
            int now = nativeHints();
            if (wanted != mouseMode || now != hints) {
                /* the buttons are changing: let go of everything first */
                letGo();
                mouseMode = wanted;
                hints = now;
                mick.shown = (now & HINT_MICK) != 0;
                mick.label = (now & HINT_HOUSE) != 0 ? "MAP" : "MICK";
                placeUpDown((now & HINT_HOUSE) != 0);
                mick.glow = (now & HINT_MICK_NOW) != 0;
                force.shown = (now & HINT_FORCE) != 0;
                force.glow = (now & HINT_FORCE_NOW) != 0;
                bomb.shown = (now & HINT_BOMB) != 0;
                bomb.glow = bomb.shown;
            }
            canvas.drawColor(Color.BLACK);
            canvas.drawBitmap(picture, null, where, smooth);
            for (Button b : mouseMode ? making : playing) drawButton(canvas, b);

            /* which build this is, small and faint in the bottom left corner */
            words.setTextAlign(Paint.Align.LEFT);
            words.setColor(Color.argb(150, 255, 255, 255));
            words.setTextSize(getHeight() / 45f);
            canvas.drawText(version, getHeight() / 90f, getHeight() - getHeight() / 90f, words);
            words.setTextAlign(Paint.Align.CENTER);

            if (message != null) {
                canvas.drawColor(Color.argb(200, 0, 0, 0));
                words.setColor(Color.WHITE);
                words.setTextSize(getHeight() / 24f);
                canvas.drawText(message, getWidth() / 2f, getHeight() / 2f, words);
                words.setTextSize(getHeight() / 32f);
                canvas.drawText("Tap to close", getWidth() / 2f, getHeight() * 0.6f, words);
                return;                 /* nothing more to draw until the tap */
            }
            if (nativeFinished()) {
                String said = nativeMessage();
                if (said == null || said.trim().length() == 0) {
                    finish();           /* "Quit" was chosen in the game */
                    System.exit(0);
                }
                message = said.trim();  /* the game could not carry on: say why */
                letGo();
            }
            postInvalidateOnAnimation();
        }
    }
}
