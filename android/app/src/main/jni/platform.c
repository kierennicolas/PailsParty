/*
 * Pail's Party on Android.
 *
 * The game itself is the RISC OS program, riscos/!PailsParty/c/main,
 * compiled exactly as it is.  This file stands in for RISC OS: it answers
 * the operating system calls the game makes (drawing, sprites, keys,
 * mouse, time, sound, files) with a small software renderer and a tone
 * generator.  The Java side shows the finished 640x480 picture, turns
 * touches into "keys" and plays the sound.
 *
 * Built with -DHOST_TEST it runs on an ordinary Linux machine instead,
 * presses a few keys and writes pictures, so the layer can be tested
 * without a tablet.
 */
#include <stdio.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <signal.h>
#include <stdint.h>
#include <math.h>
#include <time.h>
#include <unistd.h>
#include <pthread.h>
#include <sys/stat.h>

static FILE *pp_fopen(const char *name, const char *mode);
static void *pp_malloc(size_t n);
static void pp_free(void *p);
static void pp_exit(int code);
static int pp_printf(const char *format, ...);

/* The game is compiled inside this file, with a few names redirected. */
#define printf       pp_printf
#define fopen        pp_fopen
#define malloc       pp_malloc
#define free         pp_free
#define exit         pp_exit
#define atexit(f)    ((void) 0)
#define signal(s, f) ((void) 0)
#define main         game_main
#include "../../../../../riscos/!PailsParty/c/main"
#undef printf
#undef fopen
#undef malloc
#undef free
#undef exit
#undef atexit
#undef signal
#undef main

#include "font8x8_basic.h"

/* ------------------------------------------------------------------ */
/* Memory.  RISC OS is a 32-bit system and the game hands addresses to */
/* it in 32-bit registers.  A tablet's addresses are 64 bits long, so  */
/* half of each one is lost on the way.  To get the whole address back */
/* everything the game allocates (and its stack) lives in one block of */
/* memory, the "arena", placed so that the half which does arrive is   */
/* enough to tell exactly where it points.                             */
/* ------------------------------------------------------------------ */

static char anchor;                     /* something in this program's own data */

#if UINTPTR_MAX > 0xFFFFFFFFu
#include <sys/mman.h>
#define BIG_ADDRESSES 1
#define HEAP_SIZE   ((size_t) 48 << 20)
#define STACK_SIZE  ((size_t) 4 << 20)
#define ARENA_SIZE  (HEAP_SIZE + STACK_SIZE)
#define OWN_DATA    ((uint32_t) 64 << 20)   /* this program's data is well inside this */

static char *arena, *last_block;
static size_t arena_used;

/* Would the short form of an address in a block here be ambiguous? */
static int bad_place(char *base)
{
    uint32_t lo = (uint32_t) (uintptr_t) base;
    uint32_t own = (uint32_t) (uintptr_t) &anchor;

    if (lo == 0 || (uint32_t) (lo + (uint32_t) ARENA_SIZE) < lo) return 1;
    return (uint32_t) (own - lo + OWN_DATA) < (uint32_t) ARENA_SIZE + 2 * OWN_DATA;
}

static void make_arena(void)
{
    char *tried[16], *p;
    int n = 0;

    while (arena == NULL && n < 16) {
        p = mmap(NULL, ARENA_SIZE, PROT_READ | PROT_WRITE,
                 MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
        if (p == MAP_FAILED) break;
        if (bad_place(p)) tried[n++] = p; else arena = p;
    }
    while (n > 0) munmap(tried[--n], ARENA_SIZE);
}

static void *pp_malloc(size_t n)
{
    size_t need = (n + 15) & ~(size_t) 15;

    if (arena == NULL || need > HEAP_SIZE - arena_used) return NULL;
    last_block = arena + arena_used;
    arena_used += need;
    return last_block;
}

static void pp_free(void *p)            /* only the newest block can be handed back */
{
    if (p != NULL && (char *) p == last_block) {
        arena_used = (size_t) (last_block - arena);
        last_block = NULL;
    }
}

static void *ptr_of(int v)
{
    uint32_t lo = (uint32_t) v, off;
    uintptr_t a;

    if (v == 0) return NULL;
    off = lo - (uint32_t) (uintptr_t) arena;
    if (arena != NULL && off < ARENA_SIZE) return arena + off;
    a = (uintptr_t) &anchor;           /* otherwise it is in the program itself */
    return (void *) (a + (intptr_t) (int32_t) (lo - (uint32_t) a));
}
#else
static void *pp_malloc(size_t n) { return malloc(n); }
static void pp_free(void *p)     { free(p); }
static void *ptr_of(int v)       { return (void *) (uintptr_t) (uint32_t) v; }
#endif

/* ------------------------------------------------------------------ */
/* Files: "<PailsParty$Dir>.Levels.Level1" is base/Levels/Level1 here  */
/* ------------------------------------------------------------------ */

static char base_dir[400];

static const char *translate(const char *name)
{
    static char path[640];
    const char *p = strchr(name, '>');
    char *q;

    snprintf(path, sizeof path, "%s/%s", base_dir, p != NULL ? p + 2 : name);
    for (q = path + strlen(base_dir) + 1; *q; q++) if (*q == '.') *q = '/';
    return path;
}

static FILE *pp_fopen(const char *name, const char *mode)
{
    return fopen(translate(name), mode);
}

/* ------------------------------------------------------------------ */
/* The picture                                                         */
/* ------------------------------------------------------------------ */

static uint32_t fb[VIEW_H][VIEW_W];     /* what the game is drawing        */
static uint32_t front[VIEW_H][VIEW_W];  /* the last finished picture       */
static pthread_mutex_t front_lock = PTHREAD_MUTEX_INITIALIZER;
static volatile int frames;
static volatile int hints;              /* which extra buttons are any use just now */
static uint32_t fg = 0xFFFFFFFFu, bg = 0xFF000000u, pal[256];
static int cx0, cy0, cx1 = VIEW_W - 1, cy1 = VIEW_H - 1;      /* clip */
static int ptx[3], pty[3];              /* the last three points plotted   */
static int chw = 8, chh = 8, curx, cury;

static void hline(int y, int x0, int x1, uint32_t c)
{
    uint32_t *p;
    if (y < cy0 || y > cy1) return;
    if (x0 < cx0) x0 = cx0;
    if (x1 > cx1) x1 = cx1;
    if (x0 > x1) return;
    for (p = &fb[y][x0]; x0 <= x1; x0++) *p++ = c;
}

static void fill_rect(int x0, int y0, int x1, int y1, uint32_t c)
{
    int t;
    if (x0 > x1) { t = x0; x0 = x1; x1 = t; }
    if (y0 > y1) { t = y0; y0 = y1; y1 = t; }
    if (y0 < cy0) y0 = cy0;
    if (y1 > cy1) y1 = cy1;
    for (; y0 <= y1; y0++) hline(y0, x0, x1, c);
}

static void fill_circle(int cx, int cy, int rad, uint32_t c)
{
    int y, half;
    for (y = -rad; y <= rad; y++) {
        if (cy + y < cy0 || cy + y > cy1) continue;
        half = (int) sqrt((double) rad * rad - (double) y * y);
        hline(cy + y, cx - half, cx + half, c);
    }
}

static void ring(int cx, int cy, int rad, uint32_t c)
{
    int a, x, y;
    for (a = 0; a < 720; a++) {
        double th = a * 3.14159265358979 / 360.0;
        x = cx + (int) (rad * cos(th));
        y = cy + (int) (rad * sin(th));
        if (x >= cx0 && x <= cx1 && y >= cy0 && y <= cy1) fb[y][x] = c;
    }
}

static long edge(int ax, int ay, int bx, int by, int x, int y)
{
    return (long) (bx - ax) * (y - ay) - (long) (by - ay) * (x - ax);
}

static void fill_tri(uint32_t c)
{
    int minx = ptx[0], maxx = ptx[0], miny = pty[0], maxy = pty[0], i, x, y;
    long a, b, d;

    for (i = 1; i < 3; i++) {
        if (ptx[i] < minx) minx = ptx[i];
        if (ptx[i] > maxx) maxx = ptx[i];
        if (pty[i] < miny) miny = pty[i];
        if (pty[i] > maxy) maxy = pty[i];
    }
    if (minx < cx0) minx = cx0;
    if (maxx > cx1) maxx = cx1;
    if (miny < cy0) miny = cy0;
    if (maxy > cy1) maxy = cy1;
    for (y = miny; y <= maxy; y++)
        for (x = minx; x <= maxx; x++) {
            a = edge(ptx[0], pty[0], ptx[1], pty[1], x, y);
            b = edge(ptx[1], pty[1], ptx[2], pty[2], x, y);
            d = edge(ptx[2], pty[2], ptx[0], pty[0], x, y);
            if ((a >= 0 && b >= 0 && d >= 0) || (a <= 0 && b <= 0 && d <= 0))
                fb[y][x] = c;
        }
}

static uint32_t rgb(int r_, int g, int b)        /* as Android stores a pixel */
{
    return 0xFF000000u | ((uint32_t) b << 16) | ((uint32_t) g << 8) | (uint32_t) r_;
}

static void make_palette(void)          /* the RISC OS 256-colour palette */
{
    int n, tint;
    for (n = 0; n < 256; n++) {
        tint = n & 3;
        pal[n] = rgb(17 * ((((n >> 4) & 1) << 3) | (((n >> 2) & 1) << 2) | tint),
                     17 * ((((n >> 6) & 1) << 3) | (((n >> 5) & 1) << 2) | tint),
                     17 * ((((n >> 7) & 1) << 3) | (((n >> 3) & 1) << 2) | tint));
    }
}

/* Plot a 256-colour sprite, stretched if "scale" says so */
static void blit(int *s, int ox, int oy_bottom, int *scale)
{
    int w = ((s[4] + 1) * 32 - (31 - s[7])) / 8, h = s[5] + 1;
    int stride = (s[4] + 1) * 4;
    unsigned char *img = (unsigned char *) s + s[8];
    unsigned char *msk = (unsigned char *) s + s[9];
    int dw = scale != NULL ? w * scale[0] / scale[2] : w;
    int dh = scale != NULL ? h * scale[1] / scale[3] : h;
    int x, y, sx, sy, top = VIEW_H - oy_bottom - dh, x_from, x_to;
    int masked = s[9] != s[8];

    if (s[10] == 0x301680B5) {          /* 16 million colours: the 3D picture */
        const uint32_t *p32 = (const uint32_t *) img;
        w = s[4] + 1;
        dw = scale != NULL ? w * scale[0] / scale[2] : w;
        if (dw <= 0 || dh <= 0) return;
        for (y = 0; y < dh; y++) {
            if (top + y < cy0 || top + y > cy1) continue;
            sy = y * h / dh;
            for (x = 0; x < dw; x++) {
                if (ox + x < cx0 || ox + x > cx1) continue;
                fb[top + y][ox + x] = 0xFF000000u | p32[sy * w + x * w / dw];
            }
        }
        return;
    }
    if (s[10] != 28 || dw <= 0 || dh <= 0) return;
    x_from = ox < cx0 ? cx0 - ox : 0;
    x_to = ox + dw - 1 > cx1 ? cx1 - ox : dw - 1;
    for (y = 0; y < dh; y++) {
        if (top + y < cy0 || top + y > cy1) continue;
        sy = y * h / dh;
        for (x = x_from; x <= x_to; x++) {
            sx = x * w / dw;
            if (masked && msk[sy * stride + sx] == 0) continue;
            fb[top + y][ox + x] = pal[img[sy * stride + sx]];
        }
    }
}

static int *find_sprite(int *area, const char *name)
{
    char *p = (char *) area + area[2];
    int i;
    for (i = 0; i < area[1]; i++) {
        if (strncmp(p + 4, name, 12) == 0) return (int *) p;
        p += *(int *) p;
    }
    return NULL;
}

/* ------------------------------------------------------------------ */
/* Keys, mouse, time                                                   */
/* ------------------------------------------------------------------ */

static volatile unsigned char key_down[256];
static volatile int mouse_x, mouse_y, mouse_buttons, mouse_polled = -1000;
static volatile int paused, finished;
static long long time_lost;             /* microseconds spent paused */

#ifdef HOST_TEST
static long host_bad_plots;             /* positions RISC OS could not have taken */
static long long pretend_us = 1000000;  /* the test runs on a pretend clock */
static void host_frame(void);
static long long micros(void) { return pretend_us; }
#else
static long long micros(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (long long) ts.tv_sec * 1000000LL + ts.tv_nsec / 1000;
}
#endif

static void wait_for_frame(void)        /* about sixty pictures a second */
{
#ifdef HOST_TEST
    pretend_us += 16667;
    host_frame();
#else
    static long long next;
    long long now_us = micros(), from;

    if (paused) {                       /* the app is in the background */
        from = now_us;
        while (paused) usleep(50000);
        now_us = micros();
        time_lost += now_us - from;
        next = 0;
    }
    if (next == 0 || now_us > next + 100000) next = now_us;
    next += 16667;
    if (next > now_us) usleep((useconds_t) (next - now_us));
#endif
}

/* ------------------------------------------------------------------ */
/* Sound: four voices, each a soft tone that dies away                 */
/* ------------------------------------------------------------------ */

#define RATE 22050
static struct { double phase, step; float amp; int left, total; } tone[5];
static pthread_mutex_t sound_lock = PTHREAD_MUTEX_INITIALIZER;

static void sound_control(int channel, int amp, int pitch, int length)
{
    float vol;

    if (channel < 1 || channel > 4) return;
    pthread_mutex_lock(&sound_lock);
    if (amp >= 0x100)   vol = (float) (amp & 0x7F) / 127.0f;
    else if (amp < 0)   vol = (float) (-amp) / 15.0f;
    else                vol = 0.0f;
    if (vol <= 0.0f || length <= 0) {
        tone[channel].left = 0;
    } else {
        tone[channel].step = 261.63 * pow(2.0, (pitch - 53) / 48.0) / RATE;
        tone[channel].phase = 0.0;
        tone[channel].amp = vol * vol * 0.30f;
        tone[channel].total = tone[channel].left = length * RATE / 20;
    }
    pthread_mutex_unlock(&sound_lock);
}

static void mix(short *out, int n)
{
    int i, c;
    float s, x, env;

    pthread_mutex_lock(&sound_lock);
    for (i = 0; i < n; i++) {
        s = 0.0f;
        if (!paused)
            for (c = 1; c <= 4; c++) {
                if (tone[c].left <= 0) continue;
                x = (float) (tone[c].phase - floor(tone[c].phase));
                env = (float) tone[c].left / (float) tone[c].total;
                if (tone[c].total - tone[c].left < 60)            /* no click at the start */
                    env *= (float) (tone[c].total - tone[c].left) / 60.0f;
                s += tone[c].amp * env
                     * (0.75f * (x < 0.5f ? 4.0f * x - 1.0f : 3.0f - 4.0f * x)
                        + 0.25f * (x < 0.5f ? 1.0f : -1.0f));
                tone[c].phase += tone[c].step;
                tone[c].left--;
            }
        if (s > 1.0f) s = 1.0f;
        if (s < -1.0f) s = -1.0f;
        out[i] = (short) (s * 30000.0f);
    }
    pthread_mutex_unlock(&sound_lock);
}

/* ------------------------------------------------------------------ */
/* The RISC OS calls                                                   */
/* ------------------------------------------------------------------ */

static _kernel_oserror no_such = { 1, "Not on Android" };

_kernel_oserror *_kernel_swi(int no, _kernel_swi_regs *in, _kernel_swi_regs *out)
{
    int *R = out->r;

    (void) in;
    switch (no) {
    case SWI_OS_Byte:
        if (R[0] == 129) R[1] = key_down[(256 - R[1]) & 0xFF] ? 0xFF : 0;
        else if (R[0] == 19) wait_for_frame();
        return NULL;

    case SWI_OS_ReadMonotonicTime:
        R[0] = (int) ((micros() - time_lost) / 10000);
        return NULL;

    case SWI_OS_ReadModeVariable:       /* "the screen" is 640 by 480 */
        R[2] = R[1] == 11 ? VIEW_W - 1 : R[1] == 12 ? VIEW_H - 1
             : R[1] == 9 ? 5 : 1;
        return NULL;

    case SWI_OS_ScreenMode:
        return &no_such;                /* the game then uses the mode it is in */

    case SWI_OS_File: {
        struct stat st;
        if (R[0] != 17 && R[0] != 5) return NULL;
        if (stat(translate((char *) ptr_of(R[1])), &st) != 0) { R[0] = 0; return NULL; }
        R[0] = 1;
        R[4] = (int) st.st_size;
        return NULL;
    }

    case SWI_OS_Mouse:
        mouse_polled = frames;
        R[0] = scr_x + mouse_x * scr_scale * scr_xmul + 1;
        R[1] = scr_y + (VIEW_H - 1 - mouse_y) * scr_scale * scr_ymul + 1;
        R[2] = mouse_buttons;
        return NULL;

    case SWI_OS_Plot: {
        int x = R[1] / 2, y = VIEW_H - 1 - R[2] / 2;
#ifdef HOST_TEST
        /* RISC OS keeps only the low 16 bits of a position.  With WRAP16
           set the test does the same, to show what the Acorn would show. */
        if (R[1] < -32768 || R[1] > 32767 || R[2] < -32768 || R[2] > 32767) {
            host_bad_plots++;
            if (getenv("WRAP16") != NULL) {
                x = (short) R[1] / 2;
                y = VIEW_H - 1 - (short) R[2] / 2;
            }
        }
#endif
        ptx[0] = ptx[1]; pty[0] = pty[1];
        ptx[1] = ptx[2]; pty[1] = pty[2];
        ptx[2] = x; pty[2] = y;
        if (R[0] == 4)        { curx = x; cury = y; }
        else if (R[0] == 101) fill_rect(ptx[1], pty[1], x, y, fg);
        else if (R[0] == 157) fill_circle(ptx[1], pty[1], abs(x - ptx[1]), fg);
        else if (R[0] == 85)  fill_tri(fg);
        else if (R[0] == 149) ring(ptx[1], pty[1], abs(x - ptx[1]), fg);
        return NULL;
    }

    case SWI_ColourTrans_SetGCOL: {
        unsigned int c = (unsigned int) R[0];
        uint32_t v = rgb((c >> 8) & 255, (c >> 16) & 255, (c >> 24) & 255);
        if (R[3] & 128) bg = v; else fg = v;
        return NULL;
    }

    case SWI_ColourTrans_GenerateTable:
        if (R[4] == 0) R[4] = 1024;
        else memset(ptr_of(R[4]), 0, 1024);
        return NULL;

    case SWI_Sound_Configure:
        R[0] = 1;
        return NULL;

    case SWI_Sound_Control:
        sound_control(R[0], R[1], R[2], R[3]);
        return NULL;

    case SWI_OS_SpriteOp: {
        int op = R[0] & 255, *area = (int *) ptr_of(R[1]), *s, *d;
        FILE *f;
        long n;

        switch (op) {
        case 9:                         /* start an empty sprite area */
            area[1] = 0; area[2] = 16; area[3] = 16;
            return NULL;
        case 10:                        /* load a sprite file */
            f = fopen(translate((char *) ptr_of(R[2])), "rb");
            if (f == NULL) return &no_such;
            n = (long) fread((char *) area + 4, 1, (size_t) (area[0] - 4), f);
            fclose(f);
            (void) n;
            return NULL;
        case 15:                        /* make a sprite (the off-screen picture) */
            s = (int *) ((char *) area + area[3]);
            n = 44 + (long) R[4] * R[5] * 4;
            if (area[3] + n > area[0]) return &no_such;
            memset(s, 0, 44);
            s[0] = (int) n;
            strncpy((char *) s + 4, (char *) ptr_of(R[2]), 12);
            s[4] = R[4] - 1; s[5] = R[5] - 1; s[7] = 31;
            s[8] = 44; s[9] = 44; s[10] = R[6];
            area[1]++;
            area[3] += (int) n;
            return NULL;
        case 24:                        /* find a sprite by name */
            s = find_sprite(area, (char *) ptr_of(R[2]));
            if (s == NULL) return &no_such;
            R[2] = (int) (intptr_t) s;
            return NULL;
        case 27:                        /* copy a sprite */
            s = find_sprite(area, (char *) ptr_of(R[2]));
            if (s == NULL || find_sprite(area, (char *) ptr_of(R[3])) != NULL)
                return &no_such;
            if (area[3] + s[0] > area[0]) return &no_such;
            d = (int *) ((char *) area + area[3]);
            memcpy(d, s, (size_t) s[0]);
            memset((char *) d + 4, 0, 12);
            strncpy((char *) d + 4, (char *) ptr_of(R[3]), 12);
            area[1]++;
            area[3] += s[0];
            return NULL;
        case 47: {                      /* flip a sprite left to right */
            int stride, h, w, x, y, k;
            unsigned char *p, tmp;
            s = find_sprite(area, (char *) ptr_of(R[2]));
            if (s == NULL) return &no_such;
            stride = (s[4] + 1) * 4;
            h = s[5] + 1;
            w = ((s[4] + 1) * 32 - (31 - s[7])) / 8;
            for (k = 8; k <= 9; k++) {
                p = (unsigned char *) s + s[k];
                for (y = 0; y < h; y++)
                    for (x = 0; x < w / 2; x++) {
                        tmp = p[y * stride + x];
                        p[y * stride + x] = p[y * stride + w - 1 - x];
                        p[y * stride + w - 1 - x] = tmp;
                    }
                if (s[9] == s[8]) break;
            }
            return NULL;
        }
        case 40:                        /* how big is a sprite? */
            s = (int *) ptr_of(R[2]);
            R[3] = ((s[4] + 1) * 32 - (31 - s[7])) / 8;
            R[4] = s[5] + 1;
            return NULL;
        case 52:                        /* plot a sprite */
            if (R[2] == 0) return NULL;
            if (area == buf_area) {     /* the finished picture: show it */
                pthread_mutex_lock(&front_lock);
                memcpy(front, fb, sizeof front);
                frames++;
                pthread_mutex_unlock(&front_lock);
                /* tell the touch screen which of the game's extras are in reach:
                   1 The Mick can be used (found in Act 3, or at a jet sign in
                   any level, home-made worlds too), 2 standing at a jet pad,
                   4 double force bought, 8 double force ready to switch on */
                hints = ((act == 3 && (friends & 8)) || pad_near || as_mick ? 1 : 0)
                      | (pad_near ? 2 : 0)
                      | (force_packs > 0 || force_hits > 0 ? 4 : 0)
                      | (force_packs > 0 && force_hits == 0 ? 8 : 0)
                      | (bombs > 0 ? 16 : 0)        /* 16 carrying Dank Bombs */
                      | (in_house ? 32 + 1 : 0);    /* 32 in the real house: the
                                                       Tab button is its MAP */
                return NULL;
            }
            blit((int *) ptr_of(R[2]), R[3] / 2, R[4] / 2, (int *) ptr_of(R[6]));
            return NULL;
        default:
            return NULL;
        }
    }
    }
    return NULL;                        /* anything else: quietly nothing */
}

/* The VDU stream: text, and a few screen commands */
int _kernel_oswrch(int ch)
{
    /* how many more bytes each VDU code wants after it */
    static const signed char wants[32] = {
        0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
        0, 1, 2, 5, 0, 0, 1, 9, 8, 5, 0, 0, 4, 4, 0, 2
    };
    static int need, got, cmd;
    static unsigned char p[10];

    if (need > 0) {
        p[got++] = (unsigned char) ch;
        if (got == need) {
            need = 0;
            if (cmd == 23 && p[0] == 17 && p[1] == 7) {
                chw = p[3] | (p[4] << 8);
                chh = p[5] | (p[6] << 8);
            } else if (cmd == 24) {
                cx0 = (short) (p[0] | (p[1] << 8)) / 2;
                cy1 = VIEW_H - 1 - (short) (p[2] | (p[3] << 8)) / 2;
                cx1 = (short) (p[4] | (p[5] << 8)) / 2;
                cy0 = VIEW_H - 1 - (short) (p[6] | (p[7] << 8)) / 2;
                if (cx0 < 0) cx0 = 0;
                if (cy0 < 0) cy0 = 0;
                if (cx1 > VIEW_W - 1) cx1 = VIEW_W - 1;
                if (cy1 > VIEW_H - 1) cy1 = VIEW_H - 1;
            }
        }
        return ch;
    }
    if (ch >= 0 && ch < 32) {
        if (wants[ch] > 0) { cmd = ch; need = wants[ch]; got = 0; }
        else if (ch == 26) { cx0 = 0; cy0 = 0; cx1 = VIEW_W - 1; cy1 = VIEW_H - 1; }
        else if (ch == 16 && in_buffer) fill_rect(cx0, cy0, cx1, cy1, bg);
        return ch;
    }
    if (ch < 127 && in_buffer) {
        const unsigned char *g = (const unsigned char *) font8x8_basic[ch];
        int x, y;
        if (chw > 0 && chh > 0)
            for (y = 0; y < chh; y++) {
                if (cury + y < cy0 || cury + y > cy1) continue;
                for (x = 0; x < chw; x++)
                    if ((g[y * 8 / chh] >> (x * 8 / chw)) & 1)
                        if (curx + x >= cx0 && curx + x <= cx1)
                            fb[cury + y][curx + x] = fg;
            }
        curx += chw;
    }
    return ch;
}

/* ------------------------------------------------------------------ */
/* Starting and stopping the game                                      */
/* ------------------------------------------------------------------ */

static char last_message[200];

#ifdef __ANDROID__
#include <android/log.h>
#endif

static int pp_printf(const char *format, ...)   /* the game only prints when it gives up */
{
    va_list args;

    va_start(args, format);
    vsnprintf(last_message, sizeof last_message, format, args);
    va_end(args);
#ifdef __ANDROID__
    __android_log_print(ANDROID_LOG_ERROR, "PailsParty", "%s", last_message);
#else
    fputs(last_message, stderr);
#endif
    return 0;
}

static void pp_exit(int code)
{
    (void) code;
    finished = 1;
    pthread_exit(NULL);
}

static void *game_thread(void *arg)
{
    (void) arg;
    make_palette();
    game_main();
    finished = 1;
    return NULL;
}

static void start_game(const char *dir)
{
    pthread_t t;
    pthread_attr_t attr;

    snprintf(base_dir, sizeof base_dir, "%s", dir);
    pthread_attr_init(&attr);
#ifdef BIG_ADDRESSES
    make_arena();
    if (arena == NULL) {
        pp_printf("Pail's Party: not enough memory to start\n");
        finished = 1;
        return;
    }
    pthread_attr_setstack(&attr, arena + HEAP_SIZE, STACK_SIZE);
#else
    pthread_attr_setstacksize(&attr, 4 * 1024 * 1024);
#endif
    pthread_create(&t, &attr, game_thread, NULL);
    pthread_attr_destroy(&attr);
}

#ifdef __ANDROID__
/* ------------------------------------------------------------------ */
/* The Java side calls these                                           */
/* ------------------------------------------------------------------ */
#include <jni.h>
#include <android/bitmap.h>

#define JAVA(name) Java_com_judasstudios_pailsparty_MainActivity_##name

JNIEXPORT void JNICALL JAVA(nativeStart)(JNIEnv *env, jclass c, jstring dir)
{
    const char *d = (*env)->GetStringUTFChars(env, dir, NULL);
    (void) c;
    start_game(d);
    (*env)->ReleaseStringUTFChars(env, dir, d);
}

/* Copy the last finished picture into a 640x480 bitmap.  Returns how
   many pictures the game has finished so far. */
JNIEXPORT jint JNICALL JAVA(nativeRender)(JNIEnv *env, jclass c, jobject bitmap)
{
    AndroidBitmapInfo info;
    void *pixels;
    int y;

    (void) c;
    if (AndroidBitmap_getInfo(env, bitmap, &info) < 0) return frames;
    if (info.width != VIEW_W || info.height != VIEW_H) return frames;
    if (info.format != ANDROID_BITMAP_FORMAT_RGBA_8888) return frames;
    if (AndroidBitmap_lockPixels(env, bitmap, &pixels) < 0) return frames;
    pthread_mutex_lock(&front_lock);
    for (y = 0; y < VIEW_H; y++)
        memcpy((char *) pixels + (size_t) y * info.stride, front[y],
               VIEW_W * sizeof(uint32_t));
    pthread_mutex_unlock(&front_lock);
    AndroidBitmap_unlockPixels(env, bitmap);
    return frames;
}

JNIEXPORT void JNICALL JAVA(nativeKey)(JNIEnv *env, jclass c, jint key_no, jboolean down)
{
    (void) env; (void) c;
    if (key_no > 0 && key_no < 256) key_down[key_no] = down ? 1 : 0;
}

JNIEXPORT void JNICALL JAVA(nativeMouse)(JNIEnv *env, jclass c, jint x, jint y, jint buttons)
{
    (void) env; (void) c;
    mouse_x = x < 0 ? 0 : x > VIEW_W - 1 ? VIEW_W - 1 : x;
    mouse_y = y < 0 ? 0 : y > VIEW_H - 1 ? VIEW_H - 1 : y;
    mouse_buttons = buttons;
}

/* Is the game reading the mouse just now?  (Only the level maker does.) */
JNIEXPORT jboolean JNICALL JAVA(nativeMouseWanted)(JNIEnv *env, jclass c)
{
    (void) env; (void) c;
    return frames - mouse_polled < 20;
}

JNIEXPORT void JNICALL JAVA(nativeAudio)(JNIEnv *env, jclass c, jshortArray buf, jint n)
{
    jshort *p = (*env)->GetShortArrayElements(env, buf, NULL);
    (void) c;
    if (p == NULL) return;
    mix(p, n);
    (*env)->ReleaseShortArrayElements(env, buf, p, 0);
}

JNIEXPORT void JNICALL JAVA(nativePause)(JNIEnv *env, jclass c, jboolean p)
{
    (void) env; (void) c;
    paused = p ? 1 : 0;
}

JNIEXPORT jboolean JNICALL JAVA(nativeFinished)(JNIEnv *env, jclass c)
{
    (void) env; (void) c;
    return finished != 0;
}

/* Which extra buttons are worth showing (see where "hints" is set) */
JNIEXPORT jint JNICALL JAVA(nativeHints)(JNIEnv *env, jclass c)
{
    (void) env; (void) c;
    return hints;
}

/* What the game said if it had to give up (empty if it just finished) */
JNIEXPORT jstring JNICALL JAVA(nativeMessage)(JNIEnv *env, jclass c)
{
    (void) c;
    return (*env)->NewStringUTF(env, last_message);
}
#endif

#ifdef HOST_TEST
/* ------------------------------------------------------------------ */
/* A test on an ordinary computer.  The game runs as fast as it can on */
/* a pretend clock while this presses keys and saves pictures.         */
/*   pp_host <game folder> [play|mash|house|housemash] [frames] [seed] */
/* "play" taps SPACE through the story, then walks right and jumps.    */
/* "mash" presses keys and moves the mouse at random.                  */
/* "house" and "housemash" carry on a saved game that is in the real   */
/* house of Act 4: a robot plays it through, or keys at random.        */
/* ------------------------------------------------------------------ */
static int host_mash, host_frames = 1500, host_tick, host_shots;
static const char *host_seq;            /* "seq" mode: one letter for each key tap */
static int host_edit;                   /* "edit" mode: then scribble in the level maker */
static int host_house;                  /* "house" mode: a robot plays the real house of
                                           Act 4, from a saved game (2 = it has been
                                           indoors, 3 = and came out the far end) */
#include "housebot.h"
static long host_loud, host_samples;
static int host_peak;

static void save_ppm(const char *name)
{
    FILE *f = fopen(name, "wb");
    int x, y;
    if (f == NULL) return;
    fprintf(f, "P6\n%d %d\n255\n", VIEW_W, VIEW_H);
    for (y = 0; y < VIEW_H; y++)
        for (x = 0; x < VIEW_W; x++) {
            fputc(front[y][x] & 255, f);
            fputc((front[y][x] >> 8) & 255, f);
            fputc((front[y][x] >> 16) & 255, f);
        }
    fclose(f);
}

static void host_frame(void)            /* once for every picture */
{
    static const int keys[] = { KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN, KEY_SPACE,
                                KEY_X, KEY_RETURN, KEY_TAB, KEY_ALT, KEY_P, KEY_S, KEY_B };
    static short sound_out[RATE / 60];
    char name[64];
    int i = host_tick++, k;

    if (host_seq != NULL) {
        /* Each letter is a key held for 10 pictures then let go for 40:
           U D L R, S = SPACE, X, E = ESCAPE, T = TAB, W = just wait.
           A capital-free ">" or "<" holds RIGHT or LEFT for 120 pictures.
           A picture is saved at the end of every step. */
        static int step, at;
        int n = (int) strlen(host_seq), c, k = 0, hold, len;
        if (step >= n) {
            if (!host_edit && !host_house && !host_mash) pp_exit(0);
            host_seq = NULL;            /* now in the level maker: start scribbling */
            return;
        }
        c = host_seq[step];
        k = c == 'U' ? KEY_UP : c == 'D' ? KEY_DOWN : c == 'L' || c == '<' ? KEY_LEFT
          : c == 'R' || c == '>' ? KEY_RIGHT : c == 'S' ? KEY_SPACE : c == 'X' ? KEY_X
          : c == 'E' ? KEY_ESCAPE : c == 'T' ? KEY_TAB : c == 'B' ? KEY_B
          : c == '^' ? KEY_SPACE : 0;
        hold = c == '<' || c == '>' || c == '^' ? 120 : 10;    /* ^ holds SPACE (flying) */
        len = c == '<' || c == '>' || c == '^' ? 121 : 50;
        if (k) key_down[k] = (unsigned char) (at < hold);
        if (c == 'X' && at == 5) {      /* a picture just as the shot leaves */
            sprintf(name, "seq_%02d_x.ppm", step);
            save_ppm(name);
        }
        if (++at >= len) {
            sprintf(name, "seq_%02d_%c.ppm", step, c == '<' ? 'l' : c == '>' ? 'r' : c == '^' ? 'u' : c);
            save_ppm(name);
            if (k) key_down[k] = 0;
            at = 0;
            step++;
        }
        return;
    }
    if (host_house) {
        if (in_house) {
            housebot();
            key_down[KEY_LEFT] = (unsigned char) hb_left;
            key_down[KEY_RIGHT] = (unsigned char) hb_right;
            key_down[KEY_UP] = (unsigned char) hb_up;
            key_down[KEY_X] = (unsigned char) hb_fire;
            key_down[KEY_ESCAPE] = (unsigned char) hb_esc;
            key_down[KEY_SPACE] = 0;
            host_house = 2;
            if (i % 700 == 350 && host_shots < 40) {
                sprintf(name, "house_%02d.ppm", host_shots++);
                save_ppm(name);
            }
        } else if (host_house == 2) {
            printf("the robot finished the house: %d of %d pieces, %d hearts lost, "
                   "%d wrong numbers tried, %d fights lost\n",
                   coins, total_coins, st_lost, hb_wrongs, hb_losses);
            key_down[KEY_ESCAPE] = 0;
            host_house = 3;
            pp_exit(0);
        } else {
            key_down[KEY_SPACE] = (unsigned char) ((i % 40) < 5);   /* past any page on the way in */
        }
    } else if (host_edit) {
        /* Random mouse work in the level maker: mostly drawing on the
           world, often picking a piece or turning the page, now and then
           scrolling along.  The buttons along the bottom are left alone. */
        if (i % 3 == 0) {
            mouse_x = rand() % VIEW_W;
            mouse_y = rand() % 3 == 0 ? 376 + rand() % 36 : 4 + rand() % 360;
            if (rand() % 4 == 0) mouse_x = 606 + rand() % 28;       /* the arrow */
            mouse_buttons = rand() % 2 ? 4 : rand() % 5 == 0 ? 1 : 0;
            key_down[KEY_RIGHT] = (unsigned char) (rand() % 6 == 0);
            key_down[KEY_LEFT] = (unsigned char) (rand() % 9 == 0);
        }
    } else if (host_mash) {
        if (i % 4 == 0) {
            k = keys[rand() % (int) (sizeof keys / sizeof keys[0])];
            key_down[k] = (unsigned char) (rand() % 3 == 0);
            key_down[KEY_RIGHT] |= (unsigned char) (rand() % 3 == 0);
            key_down[KEY_ESCAPE] = (unsigned char) (rand() % 3000 == 0);
            mouse_x = rand() % VIEW_W;
            mouse_y = rand() % VIEW_H;
            mouse_buttons = rand() % 3 == 0 ? 4 : 0;
        }
    } else {
        key_down[KEY_SPACE] = (i % 45) < 6;
        key_down[KEY_RIGHT] = i > 500;
        key_down[KEY_X] = i > 500 && (i % 30) < 4;
    }
    mix(sound_out, RATE / 60);
    for (k = 0; k < RATE / 60; k++) {
        if (abs(sound_out[k]) > host_peak) host_peak = abs(sound_out[k]);
        if (sound_out[k] != 0) host_loud++;
        host_samples++;
    }
    if (i >= host_frames) pp_exit(0);
    if (i % (host_frames / 10) == host_frames / 10 - 1 && host_shots < 10) {
        sprintf(name, "host_%02d.ppm", host_shots++);
        save_ppm(name);
    }
    if (i >= host_frames) pp_exit(0);
}

int main(int argc, char **argv)
{
    if (argc < 2) return 2;
    if (argc > 2) host_mash = strcmp(argv[2], "mash") == 0;
    if (argc > 3 && strcmp(argv[2], "seq") == 0) { host_seq = argv[3]; argc = 3; }
    if (argc > 2 && strcmp(argv[2], "edit") == 0) { host_seq = "WWDDSWSW"; host_edit = 1; }
    if (argc > 2 && strcmp(argv[2], "housemash") == 0) {   /* random keys, indoors */
        host_seq = "WWDSW";
        host_mash = 1;
    }
    if (argc > 2 && strcmp(argv[2], "house") == 0) {
        host_seq = "WWDSW";
        host_house = 1;
        if (argc > 4) hb_test = atoi(argv[4]);  /* (see housebot.h) */
    }
    if (argc > 3) host_frames = atoi(argv[3]);
    if (argc > 4) srand((unsigned) atoi(argv[4]));
    if (host_frames < 10) host_frames = 10;
    start_game(argv[1]);
    while (!finished) usleep(20000);
    printf("frames %d of %d, pictures %d, sound: %ld of %ld samples not silent, peak %d\n",
           frames, host_frames, host_shots, host_loud, host_samples, host_peak);
#ifdef BIG_ADDRESSES
    printf("arena at %p, %lu bytes used, own data at %p\n", (void *) arena,
           (unsigned long) arena_used, (void *) &anchor);
#endif
    if (last_message[0]) printf("the game said: %s", last_message);
    printf("positions beyond what RISC OS can take: %ld\n", host_bad_plots);
    if (last_message[0]) return 1;                  /* the game gave up */
    if (host_house) return host_house == 3 ? 0 : 1; /* the robot must get right through */
    if (host_mash || host_seq != NULL || host_edit) return 0;   /* random keys may choose "Quit" early */
    return frames > 100 && host_loud > 0 ? 0 : 1;   /* it must have drawn and made sound */
}
#endif
