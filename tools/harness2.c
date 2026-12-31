/* Host test for Pail's Party: runs the real game code against fake OS calls,
   with a bot player and a small software renderer so frames can be looked at. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <malloc.h>
#include <sys/stat.h>
static FILE *test_fopen(const char *name, const char *mode);
#define fopen test_fopen
#define main game_main
#include GAME
#undef main
#undef fopen
#include "font8.h"
#include "housebot.h"

static const char *base;
static char path[512];
static const char *translate(const char *name)
{
    const char *p = strchr(name, '>'); char *q;
    sprintf(path, "%s/%s", base, p ? p + 2 : name);
    for (q = path + strlen(base) + 1; *q; q++) if (*q == '.') *q = '/';
    return path;
}
static FILE *test_fopen(const char *name, const char *mode) { return fopen(translate(name), mode); }

/* ------------------------------------------------------------ renderer */
static unsigned char fb[VIEW_H][VIEW_W][3];
static unsigned char fg[3], bgc[3];
static int cx0, cy0, cx1 = VIEW_W - 1, cy1 = VIEW_H - 1;      /* clip, pixels */
static int ptx[3], pty[3];                                    /* last points, pixels (y down) */
static int chw = 8, chh = 8, curx, cury;
static int frames, dump_next, dumps;
static const char *dump_tag = "";

static void px_set(int x, int y, const unsigned char *c)
{
    if (x < cx0 || x > cx1 || y < cy0 || y > cy1) return;
    fb[y][x][0] = c[0]; fb[y][x][1] = c[1]; fb[y][x][2] = c[2];
}
static void fill_rect(int x0, int y0, int x1, int y1, const unsigned char *c)
{
    int x, y, t;
    if (x0 > x1) { t = x0; x0 = x1; x1 = t; }
    if (y0 > y1) { t = y0; y0 = y1; y1 = t; }
    for (y = y0; y <= y1; y++) for (x = x0; x <= x1; x++) px_set(x, y, c);
}
static void fill_circle(int cx, int cy, int rad, const unsigned char *c)
{
    int x, y;
    for (y = -rad; y <= rad; y++) for (x = -rad; x <= rad; x++) if (x * x + y * y <= rad * rad) px_set(cx + x, cy + y, c);
}
static int edge(int ax, int ay, int bx, int by, int px_, int py_) { return (bx - ax) * (py_ - ay) - (by - ay) * (px_ - ax); }
static void fill_tri(const unsigned char *c)
{
    int minx = VIEW_W, maxx = 0, miny = VIEW_H, maxy = 0, i, x, y, a, b, d;
    for (i = 0; i < 3; i++) { if (ptx[i] < minx) minx = ptx[i]; if (ptx[i] > maxx) maxx = ptx[i]; if (pty[i] < miny) miny = pty[i]; if (pty[i] > maxy) maxy = pty[i]; }
    for (y = miny; y <= maxy; y++) for (x = minx; x <= maxx; x++) {
        a = edge(ptx[0], pty[0], ptx[1], pty[1], x, y); b = edge(ptx[1], pty[1], ptx[2], pty[2], x, y); d = edge(ptx[2], pty[2], ptx[0], pty[0], x, y);
        if ((a >= 0 && b >= 0 && d >= 0) || (a <= 0 && b <= 0 && d <= 0)) px_set(x, y, c);
    }
}
static void pal28(int n, unsigned char *c)
{
    int tint = n & 3;
    c[0] = 17 * ((((n >> 4) & 1) << 3) | (((n >> 2) & 1) << 2) | tint);
    c[1] = 17 * ((((n >> 6) & 1) << 3) | (((n >> 5) & 1) << 2) | tint);
    c[2] = 17 * ((((n >> 7) & 1) << 3) | (((n >> 3) & 1) << 2) | tint);
}
static void blit(int *s, int ox, int oy_bottom, int *scale)
{
    int w = ((s[4] + 1) * 32 - (31 - s[7])) / 8, h = s[5] + 1, stride = (s[4] + 1) * 4;
    unsigned char *img = (unsigned char *) s + s[8], *msk = (unsigned char *) s + s[9], c[3];
    int dw = scale ? w * scale[0] / scale[2] : w, dh = scale ? h * scale[1] / scale[3] : h;
    int x, y, sx, sy, top = VIEW_H - oy_bottom - dh;
    if (s[10] == 0x301680B5) {          /* 16 million colours: the 3D picture */
        unsigned int *p32 = (unsigned int *) img, v;
        w = s[4] + 1; dw = scale ? w * scale[0] / scale[2] : w;
        if (ox < 0 || top < 0 || ox + dw > VIEW_W || top + dh > VIEW_H) { printf("BAD VIEW PLOT %d,%d %dx%d\n", ox, top, dw, dh); exit(3); }
        for (y = 0; y < dh; y++) for (x = 0; x < dw; x++) {
            v = p32[(y * h / dh) * w + x * w / dw];
            c[0] = v & 255; c[1] = (v >> 8) & 255; c[2] = (v >> 16) & 255; px_set(ox + x, top + y, c);
        }
        return;
    }
    if (s[10] != 28) { printf("BAD SPRITE MODE %d\n", s[10]); exit(3); }
    if (dw <= 0 || dh <= 0) return;
    for (y = 0; y < dh; y++) for (x = 0; x < dw; x++) {
        sx = x * w / dw; sy = y * h / dh;
        if (s[9] != s[8] && msk[sy * stride + sx] == 0) continue;
        pal28(img[sy * stride + sx], c); px_set(ox + x, top + y, c);
    }
}
static void dump_frame(void)
{
    char name[128]; FILE *f;
    if (dumps > 400) return;
    sprintf(name, "%s/f%04d_%s.ppm", getenv("FRAMES") ? getenv("FRAMES") : "/tmp/frames", dumps++, dump_tag);
    f = fopen(name, "wb"); if (!f) return;
    fprintf(f, "P6 %d %d 255\n", VIEW_W, VIEW_H); fwrite(fb, 1, sizeof fb, f); fclose(f);
}

/* ------------------------------------------------------------ fake OS + bot */
static _kernel_oserror err = { 1, "fake error" };
static long ticks; static int prompt, done, levels_done, level_start, editor_mode, ef, editor_seen, editor_done;
static char seen[8192]; static int seen_n, in_menu, in_choose, in_editor, in_shop;
static int bot_right, bot_left, bot_jump, bot_fire, fire_phase, dodge, look = 1, bdist = 70, plots, sounds, kos, play_frames, boss_dumped;
static long bad_plots;
static int dr_queue, dr_frames, dr_active; static FILE *dr_out;
static int menu_keys_left = -1, pulse, latched, minis, mini_frames;

static int *find(int *area, const char *name)
{
    char *p = (char *) area + area[2]; int i;
    for (i = 0; i < area[1]; i++) { if (strncmp(p + 4, name, 12) == 0) return (int *) p; p += *(int *) p; }
    return NULL;
}

/* flying The Mick through a jet part: find the tightest opening in the next few columns and hold that height */
static void run_of(int c, int *top, int *bot)
{
    int r, best = 0, cur = 0, s0 = 1;
    *top = 2; *bot = 2;
    for (r = 1; r <= 14; r++) {
        int t = tile_at(c, r), fr = !solid(t) && t != '^';
        if (fr) { if (cur == 0) s0 = r; cur++; if (cur > best) { best = cur; *top = s0; *bot = r; } }
        else cur = 0;
    }
}
static int landable(int c) { int top, bot; run_of(c, &top, &bot); return bot <= 12 && bot - top + 1 >= 6 && solid(tile_at(c, bot + 1)) && tile_at(c, bot + 1) != '^'; }
static void fly_bot(void)
{
    int col = tdiv((px >> FP) + 16), feet = (py >> FP) + 32, k, top, bot, target = 8 * TILE, tight = 0;
    bot_right = 1; bot_left = 0; bot_fire = 0;
    for (k = 0; k <= 7; k++) { run_of(col + k, &top, &bot); if (bot - top + 1 <= 5) { target = (top * TILE + (bot + 1) * TILE) / 2 + 14; tight = 1; break; } }
    if (!tight && landable(col)) {
        if (fuel < JET_FUEL - 6) { bot_jump = 0; bot_right = on_ground ? 0 : landable(col + 1); return; }
        if (landable(col + 1)) { bot_jump = 0; return; }
    }
    bot_jump = feet + vy * 12 / 256 > target;
}

static void bot(void)
{
    int col = tdiv((px >> FP) + 16), foot = tdiv((py >> FP) + 31), k, i, t, feet = (py >> FP) + 32;
    Baddie *boss = NULL;
    static int lasthearts;
    if (as_mick) { fly_bot(); lasthearts = hearts; return; }
    if (hearts > lasthearts + 1 && lasthearts <= 1) { kos++; look = 1 + rand() % 2; bdist = 40 + rand() % 90; }
    lasthearts = hearts;
    bot_right = 1; bot_left = 0; bot_fire = 0;
    for (i = 0; i < baddies; i++) if (baddie[i].alive && villain[baddie[i].type].boss && baddie[i].type != B_DESTROY && abs((baddie[i].x >> FP) - (px >> FP)) < 420) boss = &baddie[i];
    if (boss) {
        int d = (boss->x >> FP) + boss->w / 2 - ((px >> FP) + 16), ad = abs(d);
        if (!boss_dumped && ad < 170 && safe == 0 && boss->flash == 0) { boss_dumped = 1; dump_tag = "boss"; dump_next = 1; }
        { static int last_hp, stale; if (boss->hp != last_hp) { last_hp = boss->hp; stale = 0; } else stale++;
          if (stale > 500) { bot_right = d > 0; bot_left = d < 0; if (stale > 650) stale = 0; goto charged; } }   /* nothing happening: go in */
        if (hero[hero_no].shot_kind < 0) { bot_right = d > 0; bot_left = d < 0; }      /* must stomp: go straight at it */
        else if (dodge > 0) { dodge--; bot_right = d < 0; bot_left = d > 0; }
        else if (ad > 250) { bot_right = d > 0; bot_left = d < 0; }
        else if (ad < 150) { bot_right = d < 0; bot_left = d > 0; }
        else { bot_right = 0; bot_left = 0; if ((facing > 0) != (d > 0)) { bot_right = d > 0; bot_left = d < 0; } }
        charged:
        if ((facing > 0) == (d > 0) && ad < 340) { fire_phase++; bot_fire = (fire_phase / 3) & 1; }
        if (on_ground) { bot_jump = ad < 110 + rand() % 40; if (bot_jump && hero[hero_no].shot_kind >= 0) dodge = 50; }
        else if (vy >= 0 && !hero[hero_no].flies) bot_jump = 0;
    } else if (on_ground) {
        bot_jump = 0;
        for (k = 1; k <= look; k++) {
            t = tile_at(col + k, foot);
            if (solid(t) || t == '^' || !solid(tile_at(col + k, foot + 1))) bot_jump = 1;
        }
        for (i = 0; i < baddies; i++) if (baddie[i].alive) {
            int d = (baddie[i].x >> FP) - (px >> FP), dy = abs((baddie[i].y >> FP) + baddie[i].h - feet);
            if (d > 0 && d < bdist && dy < 48) bot_jump = 1;
            if (d > 30 && d < 300 && dy < 30) { fire_phase++; bot_fire = (fire_phase / 3) & 1; }
        }
        if (bot_jump && rand() % 4 == 0) bot_jump = 0;
    } else if (vy >= 0) bot_jump = 0;
    { static int air_ticks; air_ticks = on_ground ? 0 : air_ticks + 1;      /* a flier: an ordinary-sized jump, then let go */
      if (hero[hero_no].flies && !on_ground && !in_water && air_ticks > 40) bot_jump = 0;
      if (hero[hero_no].flies && !on_ground && !in_water && getenv("FLY_HOLD")) {   /* a flier over a hole keeps flying */
          int r3, hole = 1, c3 = ((px >> FP) + 16) / TILE;
          for (r3 = 0; r3 < ROWS; r3++) if (solid(tile_at(c3, r3)) && r3 > 2) hole = 0;
          if (hole || !solid(tile_at(c3 + 1, ROWS - 1))) bot_jump = (py >> FP) > 150;
      } }
    if (in_water) bot_jump = (ticks / 14) & 1;                       /* swim: tap, tap, tap */
    if (slam_t > 0 && slam_t < 16 && !getenv("NO_DODGE")) bot_jump = 1;                     /* Taksee's fist is coming down: jump! */
    for (i = 0; i < baddies; i++) if (baddie[i].alive && baddie[i].type == B_DESTROY && (px >> FP) > (baddie[i].x >> FP) + baddie[i].w - 8 && abs((baddie[i].x >> FP) - (px >> FP)) < 700) {
        bot_right = 0; bot_left = 1; bot_fire = (ticks / 20) & 1;    /* past the machine: turn round and have at it */
    }
    { static int goal = -1, glev = -1, gw = -1; int r2, c2;          /* ran past the finish during a boss fight?  go back */
      if (glev != level_no || gw != map_w) { glev = level_no; gw = map_w; goal = -1; for (r2 = 0; r2 < ROWS; r2++) for (c2 = 0; c2 < map_w; c2++) if (map[r2][c2] == 'F' || map[r2][c2] == 'V') goal = c2; }
      if (!boss && bosses == 0 && goal >= 0 && (px >> FP) > goal * TILE + 4) { bot_right = 0; bot_left = 1; } }
    for (i = 0; i < MAX_ESHOTS; i++) if (eshot[i].life > 0) {       /* hop over lasers */
        int d = (eshot[i].x >> FP) - (px >> FP);
        if ((eshot[i].kind == S_LASER || eshot[i].kind == S_FIST) && abs(d) < 100 && abs(d) > 20 && ((d > 0) != (eshot[i].vx > 0)) && on_ground && abs((eshot[i].y >> FP) - feet + 30) < 30) bot_jump = 1;
    }
}

/* EDITOR_TEST=2: turn to the Act 2 page and put down each of its pieces,
   then the same for Act 3, then SAVE.  Each step is three frames with
   the button down and three with it up. */
static void mouse_script2(int *bx, int *by, int *buttons)
{
    int step = (ef - 5) / 6, down = ef >= 5 && (ef - 5) % 6 < 3, k;

    *bx = 320; *by = 200; *buttons = 0;
    if (ef < 5) return;
    if (step == 0 || step == 31) { *bx = 615; *by = 394; }              /* the arrow: more pieces */
    else if (step <= 30) {
        k = (step - 1) / 2 + 1;
        if ((step - 1) % 2 == 0) { *bx = 6 + k * 33 + 15; *by = 394; }  /* pick */
        else { *bx = 8 + (4 + k) * 24 + 12; *by = 4 + 12 * 24 + 12; }   /* place on the ground */
    } else if (step <= 55) {
        k = (step - 32) / 2 + 1;
        if ((step - 32) % 2 == 0) { *bx = 6 + k * 33 + 15; *by = 394; }
        else { *bx = 8 + (4 + k) * 24 + 12; *by = 4 + 9 * 24 + 12; }    /* place higher up */
    } else if (step == 56) { *bx = 164; *by = 462; }                    /* SAVE */
    else return;
    *buttons = down ? 4 : 0;
}

static void mouse_script(int *bx, int *by, int *buttons)
{
    if (editor_mode == 2) { mouse_script2(bx, by, buttons); return; }
    *bx = 320; *by = 200; *buttons = 0;
    if (ef >= 5 && ef <= 8)        { *bx = 162; *by = 394; *buttons = 4; }
    else if (ef >= 12 && ef <= 40) { *bx = 100 + (ef - 12) * 7; *by = 250; *buttons = 4; }
    else if (ef >= 45 && ef <= 48) { *bx = 372; *by = 394; *buttons = 4; }
    else if (ef >= 52 && ef <= 54) { *bx = 340; *by = 300; *buttons = 4; }
    else if (ef >= 58 && ef <= 70) { *bx = 100 + (ef - 58) * 4; *by = 250; *buttons = 1; }
    else if (ef >= 75 && ef <= 77) { *bx = 268; *by = 462; *buttons = 4; }
    else if (ef >= 82 && ef <= 84) { *bx = 372; *by = 462; *buttons = 4; }
    else if (ef >= 86 && ef <= 94) { *bx = 300; *by = 180; }
    else if (ef >= 95 && ef <= 97) { *bx = 60; *by = 462; *buttons = 4; }
}

static void finish(void)
{
    int i;
    printf("frames %d, levels done %d, knock-outs %d, plots %d, sounds %d, clip frames fed %d, mini game pages %d\n", frames, levels_done, kos, plots, sounds, dr_frames, minis);
    for (i = 0; i < S_COUNT; i++) if (!spr[i].ptr) printf("  sprite %s MISSING\n", spr[i].name);
    if (bad_plots) printf("BAD positions or windows in all: %ld\n", bad_plots);
    if (dr_out) fclose(dr_out);
    exit(editor_mode ? (editor_done ? 0 : 1) : (levels_done >= (getenv("EXPECT") ? atoi(getenv("EXPECT")) : 4) ? 0 : 1));
}

_kernel_oserror *_kernel_swi(int no, _kernel_swi_regs *in, _kernel_swi_regs *out)
{
    int *R = out->r; (void) in;
    switch (no) {
    case SWI_OS_Byte:
        if (R[0] == 129) {
            int n = 256 - R[1], down = 0;
            if (in_house) {                 /* the robot plays the real house */
                static long thought = -1;
                if (thought != ticks) { thought = ticks; housebot(); }
                if (getenv("HOUSE_TEST")) hb_test = atoi(getenv("HOUSE_TEST"));
                down = n == KEY_LEFT ? hb_left : n == KEY_RIGHT ? hb_right : n == KEY_UP ? hb_up : n == KEY_X ? hb_fire : n == KEY_ESCAPE ? hb_esc : 0;
                if (n == KEY_TAB && getenv("HOUSE_MAP")) down = (ticks % 900) < 12 || ((ticks + 450) % 900) < 12;   /* look at the map now and then */
            } else if (in_shop) {
                if (n == KEY_ESCAPE) down = (int) ((ticks / 9) & 1);
            } else if (in_editor) {
                static int esc_n; if (n == KEY_ESCAPE) down = ef > (editor_mode == 2 ? 380 : 130) && esc_n++ < 4;
            } else if (in_menu || prompt || in_choose) {
                pulse = (int) ((ticks / 9) & 1);
                if (in_menu && menu_keys_left > 0) { static int last; if (n == KEY_DOWN) { down = pulse; if (last && !pulse) menu_keys_left--; last = pulse; } }
                else if (n == KEY_SPACE) down = pulse && !(getenv("WAIT_CLIP") && dr_active);
            } else {
                static int stale;
                if (n == KEY_LEFT) { bot(); stale = 0; down = bot_left; }
                else if (n == KEY_RIGHT) down = bot_right;
                else if (n == KEY_SPACE) down = bot_jump && stale++ < 3;      /* let go when nobody is playing */
                else if (n == KEY_X) down = bot_fire;
                else if (n == KEY_ALT) down = force_packs > 0;
                else if (n == KEY_TAB) down = pad_near && !as_mick;
                else if (n == KEY_B) down = bombs > 0 && boss_near && ((ticks / 12) & 1);   /* bombs are for the boss */
            }
            R[1] = down ? 0xFF : 0;
        }
        if (R[0] == 19) { ticks++; dr_queue -= 2; if (dr_queue < 0) dr_queue = 0; }
        return NULL;
    case SWI_OS_ReadMonotonicTime:
        R[0] = (int) ++ticks;
        if (ticks > (getenv("TICK_LIMIT") ? atol(getenv("TICK_LIMIT")) : 60000000L)) { printf("TIMEOUT in level %d at x=%d (KOs %d)\n", level_no, px >> FP, kos); finish(); }
        return NULL;
    case SWI_OS_ReadModeVariable:
        if (in_buffer) R[2] = R[1] == 11 ? 639 : R[1] == 12 ? 479 : R[1] == 9 ? 5 : 1;
        else R[2] = R[1] == 11 ? 1919 : R[1] == 12 ? 1079 : R[1] == 9 ? 5 : 1;
        return NULL;
    case SWI_OS_ScreenMode: return &err;                   /* force the fallback path */
    case SWI_OS_File: { struct stat st; if (stat(translate((char *) (long) R[1]), &st)) { R[0] = 0; return NULL; }
                        R[0] = 1; R[4] = (int) st.st_size; return NULL; }
    case SWI_OS_Mouse: { int bx, by, b; mouse_script(&bx, &by, &b);
                         R[0] = scr_x + bx * scr_scale * scr_xmul + 1; R[1] = scr_y + (VIEW_H - 1 - by) * scr_scale * scr_ymul + 1; R[2] = b; return NULL; }
    case SWI_OS_Plot: {
        /* RISC OS only keeps the low 16 bits of a position: anything further
           than 32767 units away wraps round to the other side.  Do the same
           here, and say so, because on a real machine it shows as a glitch. */
        int x = (short) R[1] / 2, y = VIEW_H - 1 - (short) R[2] / 2;
        if (R[1] < -32768 || R[1] > 32767 || R[2] < -32768 || R[2] > 32767) {
            static int warned;
            bad_plots++;
            if (warned++ < 6) printf("BAD PLOT beyond 16 bits: code %d at %d,%d (level %d, player x=%d)\n", R[0], R[1], R[2], level_no, px >> FP);
        }
        plots++;
        ptx[0] = ptx[1]; pty[0] = pty[1]; ptx[1] = ptx[2]; pty[1] = pty[2]; ptx[2] = x; pty[2] = y;
        if (R[0] == 4) { curx = x; cury = y; }
        else if (R[0] == 101) fill_rect(ptx[1], pty[1], x, y, fg);
        else if (R[0] == 157) fill_circle(ptx[1], pty[1], abs(x - ptx[1]), fg);
        else if (R[0] == 85) fill_tri(fg);
        else if (R[0] == 149) { int a, rad = abs(x - ptx[1]); for (a = 0; a < 720; a++) { double th = a * 3.14159265 / 360.0; px_set(ptx[1] + (int) (rad * __builtin_cos(th)), pty[1] + (int) (rad * __builtin_sin(th)), fg); } }
        else { printf("UNKNOWN PLOT %d\n", R[0]); exit(3); }
        return NULL; }
    case SWI_ColourTrans_SetGCOL: {
        unsigned int c = (unsigned int) R[0]; unsigned char *d = (R[3] & 128) ? bgc : fg;
        d[0] = (c >> 8) & 255; d[1] = (c >> 16) & 255; d[2] = (c >> 24) & 255; return NULL; }
    case SWI_ColourTrans_GenerateTable:
        if (R[4] == 0) R[4] = 1024; else memset((char *) (long) R[4], 0, 1024);
        return NULL;
    case SWI_Sound_Configure: R[0] = 1; return NULL;
    case SWI_Sound_AttachNamedVoice: return NULL;
    case SWI_Sound_Control:
        sounds++;
        if (R[0] < 1 || R[0] > 4 || R[2] < 0 || R[2] > 255) { printf("BAD SOUND %d %d\n", R[0], R[2]); exit(3); }
        return NULL;
    case SWI_OS_SpriteOp: {
        int op = R[0] & 255, *area = (int *) (long) R[1], *s; FILE *f; long n;
        switch (op) {
        case 9: area[1] = 0; area[2] = 16; area[3] = 16; return NULL;
        case 10: f = fopen(translate((char *) (long) R[2]), "rb"); if (!f) return &err;
                 n = fread((char *) area + 4, 1, area[0] - 4, f); fclose(f);
                 if (area[3] != n + 4) { printf("BAD SPRITE FILE free=%d len=%ld\n", area[3], n); exit(3); }
                 return NULL;
        case 15: s = (int *) ((char *) area + area[3]); n = 44 + R[4] * R[5] * 4;
                 if (area[3] + n > area[0]) { printf("BUFFER TOO SMALL\n"); return &err; }
                 memset(s, 0, 44); s[0] = (int) n; strncpy((char *) s + 4, (char *) (long) R[2], 12);
                 s[4] = R[4] - 1; s[5] = R[5] - 1; s[7] = 31; s[8] = 44; s[9] = 44; s[10] = R[6];
                 area[1]++; area[3] += (int) n; return NULL;
        case 24: s = find(area, (char *) (long) R[2]); if (!s) return &err; R[2] = (int) (long) s; return NULL;
        case 27: { int *d; s = find(area, (char *) (long) R[2]); if (!s || find(area, (char *) (long) R[3])) return &err;
                   if (area[3] + s[0] > area[0]) { printf("SPRITE AREA TOO SMALL\n"); exit(3); }
                   d = (int *) ((char *) area + area[3]); memcpy(d, s, s[0]); memset((char *) d + 4, 0, 12); strncpy((char *) d + 4, (char *) (long) R[3], 12);
                   area[1]++; area[3] += s[0]; return NULL; }
        case 47: { int stride, h, y, x; unsigned char *p, tmp; int w, k;
                   s = find(area, (char *) (long) R[2]); if (!s) return &err;
                   stride = (s[4] + 1) * 4; h = s[5] + 1; w = ((s[4] + 1) * 32 - (31 - s[7])) / 8;
                   for (k = 8; k <= 9; k++) { p = (unsigned char *) s + s[k];
                       for (y = 0; y < h; y++) for (x = 0; x < w / 2; x++) { tmp = p[y * stride + x]; p[y * stride + x] = p[y * stride + w - 1 - x]; p[y * stride + w - 1 - x] = tmp; } }
                   return NULL; }
        case 40: s = (int *) (long) R[2]; R[3] = ((s[4] + 1) * 32 - (31 - s[7])) / 8; R[4] = s[5] + 1; return NULL;
        case 52:
            if (R[2] == 0) { printf("NULL SPRITE PLOT\n"); exit(3); }
            if ((int *) (long) R[1] == buf_area) {          /* the finished picture goes to the screen */
                static int was_prompt;
                frames++;
                if (in_house) seen_n = 0;       /* (the house never wipes the screen: forget its words each picture) */
                if (getenv("SHOT_EVERY") && frames % atoi(getenv("SHOT_EVERY")) == 0) { dump_tag = "every"; dump_next = 1; }
                if (in_house && getenv("HOUSE_SHOTS") && frames % atoi(getenv("HOUSE_SHOTS")) == 0) { dump_tag = hpad_open ? "lock" : hboss >= 3 ? "garden" : "house"; dump_next = 1; }
                if (getenv("PROGRESS") && frames % 5000 == 0) { printf("  frame %d: level %d x=%d y=%d hearts %d KOs %d baddies beaten %d bosses %d\n", frames, level_no, px >> FP, py >> FP, hearts, kos, st_beaten, bosses); fflush(stdout); }
                if (in_editor) { ef++; if (editor_mode == 2 ? (ef == 20 || ef == 189 || ef == 200 || ef == 339 || ef == 360) : (ef == 92 || ef == 120)) { dump_tag = "editor"; dump_next = 1; } }
                if (!in_menu && !prompt && !in_choose && !in_editor && !in_shop) { static int lastlev, since; if (level_no != lastlev) { lastlev = level_no; since = 0; } if (++since == 150 && getenv("LEVEL_SHOTS")) { dump_tag = "level"; dump_next = 1; } latched = 0; play_frames++; if (play_frames % 420 == 200 && play_frames < 420 * 5) { dump_tag = "play"; dump_next = 1; } }
                { static int tn; if (turn_t > 0 && turn_t < 12 && tn++ < 40 && tn % 5 == 0) { dump_tag = "turn"; dump_next = 1; } }
                { static int jn; if (as_mick && in_zone && !on_ground && jn++ % 60 == 30 && jn < 400) { dump_tag = "jet"; dump_next = 1; } }
                { static int sn, qn; if (stuck > 0 && sn++ == 20) { dump_tag = "stuck"; dump_next = 1; } if (getenv("SLAMLOG") && (quake > 280 || (stuck > 0 && stuck % 60 == 0))) printf("slam_t %d quake %d stuck %d on_ground %d\n", slam_t, quake, stuck, on_ground); (void) qn; }
                { static int na, ns, nm, minair = 99999; if (air < minair) { minair = air; if (getenv("AIRLOG")) printf("min air %d (elem %d, in_water %d, x %d)\n", air, elem, in_water, px >> FP); }
                  if (in_water && elem != 2 && air < 1250 && na++ == 0) { dump_tag = "air"; dump_next = 1; }
                  if (sucking > 0 && sucking < 30 && ns++ % 400 == 0 && ns < 1300) { dump_tag = "suck"; dump_next = 1; }
                  if (ammo != 0 && nm++ % 300 == 20 && nm < 1000) { dump_tag = "mouth"; dump_next = 1; } }
                if ((prompt || in_menu || in_choose) && !was_prompt) { dump_tag = in_menu ? "menu" : in_choose ? "choose" : "page"; dump_next = 1; }
                was_prompt = prompt || in_menu || in_choose;
                if (dump_next && --dump_next == 0) dump_frame();
                if (editor_mode && editor_seen && !in_editor && in_menu && ef > 130) { editor_done = 1; finish(); }
                if (done && in_menu) finish();
                return NULL;
            }
            plots++; blit((int *) (long) R[2], R[3] / 2, R[4] / 2, (int *) (long) R[6]);
            return NULL;
        default: return NULL;
        }
    }
    }
    printf("UNKNOWN SWI %x\n", no); exit(3);
}

static int ends(const char *t) { int n = (int) strlen(t); return seen_n >= n && strcmp(seen + seen_n - n, t) == 0; }

int _kernel_oswrch(int ch)
{
    static int need, got, cmd; static unsigned char p[10];
    if (need > 0) {
        p[got++] = (unsigned char) ch;
        if (got == need) {
            need = 0;
            if (cmd == 23 && p[0] == 17 && p[1] == 7) { chw = p[3] | (p[4] << 8); chh = p[5] | (p[6] << 8); }
            if (cmd == 24) {
                /* RISC OS ignores a window that is inside out or not wholly on the screen */
                int l = (short) (p[0] | (p[1] << 8)), bt = (short) (p[2] | (p[3] << 8)), rt = (short) (p[4] | (p[5] << 8)), tp = (short) (p[6] | (p[7] << 8));
                if (l > rt || bt > tp || l < 0 || bt < 0 || rt > VIEW_W * 2 - 1 || tp > VIEW_H * 2 - 1) {
                    static int warned;
                    bad_plots++;
                    if (warned++ < 6) printf("BAD WINDOW %d,%d to %d,%d (level %d, player x=%d)\n", l, bt, rt, tp, level_no, px >> FP);
                } else { cx0 = l / 2; cy1 = VIEW_H - 1 - bt / 2; cx1 = rt / 2; cy0 = VIEW_H - 1 - tp / 2; }
            }
        }
        return ch;
    }
    if (ch == 23) { cmd = 23; need = 9; got = 0; return ch; }
    if (ch == 24) { cmd = 24; need = 8; got = 0; return ch; }
    if (ch == 26) { cx0 = 0; cy0 = 0; cx1 = VIEW_W - 1; cy1 = VIEW_H - 1; return ch; }
    if (ch == 16) { if (in_buffer) fill_rect(cx0, cy0, cx1, cy1, bgc); seen_n = 0; prompt = 0; in_menu = 0; in_choose = 0; in_editor = 0; in_shop = 0; return ch; }
    if (ch >= 32 && ch < 127 && in_buffer) {
        int x, y; const unsigned char *g = font8[ch - 32];
        for (y = 0; y < chh; y++) for (x = 0; x < chw; x++) if (g[y * 8 / chh] & (0x80 >> (x * 8 / chw))) px_set(curx + x, cury + y, fg);
        if (curx + chw > VIEW_W + 4 && !(ch == ' ')) { static int warned; if (warned++ < 5) printf("TEXT OFF SCREEN: ...%s%c\n", seen_n > 30 ? seen + seen_n - 30 : seen, ch); }
        curx += chw;
        if (seen_n < 8000) {
            seen[seen_n++] = (char) ch; seen[seen_n] = 0;
            if (ends("SPACE")) prompt = 1;
            if (ends("SPACE to choose")) { in_menu = 1; if (menu_keys_left < 0) menu_keys_left = editor_mode ? 2 : getenv("MENU_DOWN") ? atoi(getenv("MENU_DOWN")) : 0; }
            if (ends("WHICH ACT?")) { static int set; if (!set && !pulse) { set = 1; menu_keys_left = getenv("ACT") ? atoi(getenv("ACT")) - 1 : 0; } }
            if (ends("INTO TONY...")) { static int n; if (++n == 60) { dump_tag = "intotony"; dump_next = 1; } }
            if (seen_n < 8000 && (seen[seen_n] = 0, strstr(seen, "INSIDE TONY") != NULL)) { static int n; if (++n == 60) { dump_tag = "inside"; dump_next = 1; } }
            if (seen_n < 8000 && (seen[seen_n] = 0, strstr(seen, "STUCK!") != NULL)) { static int n; if (++n == 30) { dump_tag = "stuck"; dump_next = 1; } }
            if (seen_n < 8000 && (seen[seen_n] = 0, strstr(seen, "MASS DESTRUCTION MACHINE!") != NULL)) { static int n; if (n++ == 0) { dump_tag = "destroy"; dump_next = 1; } }
            if (ends("JOINS YOU!")) { static int n; if (++n == 20 || n == 3000) { dump_tag = "joins"; dump_next = 1; } }
            if (seen_n < 8000 && (seen[seen_n] = 0, strstr(seen, "WANTS 100 COINS") != NULL)) { static int n; if (++n == 20) { dump_tag = "albert"; dump_next = 1; } }
            if (ends("from Pail xxx") || ends("From Pail xxx")) { static int n; if (++n == 5 || n == 400) { dump_tag = "note"; dump_next = 1; } }
            if (ends("I can't read.")) { static int n; if (++n == 5) { dump_tag = "cantread"; dump_next = 1; } }
            if (seen_n < 8000 && (seen[seen_n] = 0, strstr(seen, "PRESS TAB TO BE") != NULL)) { static int n; if (n++ == 0) { dump_tag = "pad"; dump_next = 1; } }
            if (seen_n < 8000 && (seen[seen_n] = 0, strstr(seen, "WELL FLOWN!") != NULL)) { static int n; if (++n == 10) { dump_tag = "flown"; dump_next = 1; } }
            if (ends("SHOP")) { static int n; in_shop = 1; if (n++ == 0) { dump_tag = "shop"; dump_next = 3; } }
            if (ends("MINI GAME")) { minis++; mini_frames = 0; }
            if (ends("Time ") && seen_n < 60) { mini_frames++; if (mini_frames == 40 || mini_frames == 140 || mini_frames == 600) { dump_tag = "mini"; dump_next = 2; } }
            if (ends("CHOOSE YOUR")) { static int n; in_choose = 1; if (n++ == 0) { dump_tag = "choose"; dump_next = 2; } }
            if (ends("MUSIC")) { in_editor = 1; editor_seen = 1; }
            if (ends("MACHINE WORKS!") && !latched && !in_house) { static int n; if (n++ == 0) { printf("house complete: %ld ticks, pieces %d of %d, hearts lost %d, wrong numbers tried %d, fights lost %d\n", ticks, coins, total_coins, st_lost, hb_wrongs, hb_losses); levels_done++; } }
            if (ends("COMPLETE!") && !ends("WORLD COMPLETE!") && !latched) {
                latched = 1;
                printf("level %d complete: %ld ticks, coins %d/%d, baddies %d/%d, hearts lost %d\n", level_no, ticks - level_start, coins, total_coins, st_beaten, st_baddies, st_lost);
                levels_done++; level_start = (int) ticks; boss_dumped = 0; play_frames = 0;
            }
            if (ends("THE REVENGE")) { static int n; if (n++ == 0) { dump_tag = "advert"; dump_next = 3; } }
            if (ends("if you dare")) { static int n; if (n++ == 0) { dump_tag = "dare"; dump_next = 3; } }
            if (ends("GRAY'S VORTEX")) { static int n; if (++n == 60 || n == 300) { dump_tag = "vortex"; dump_next = 1; } }
            if (ends("MEGA PAIL!")) { static int n; if (n++ == 0) { dump_tag = "mega"; dump_next = 1; } }
            if (ends("HIS MACHINE...")) { static int n; if (++n == 60) { dump_tag = "machine"; dump_next = 1; } }
            if (ends("ZAP!")) { static int n; if (n++ == 0) { dump_tag = "zap"; dump_next = 1; } }
            if (ends("Bazinger!")) { static int n; if (n++ == 0) { dump_tag = "bazinger"; dump_next = 1; } }
            if (ends("to play as!")) { static int n; if (++n == 20 || n == 2000 || n == 4000) { dump_tag = "freed"; dump_next = 1; } }
            if (ends("THE END")) { if (!done) { dump_tag = "end"; dump_next = 2; } done = 1; }
        }
    }
    return ch;
}

int main(int argc, char **argv)
{
    mallopt(M_MMAP_MAX, 0); setvbuf(stdout, NULL, _IOLBF, 0);
    base = argv[1]; srand(argc > 2 ? atoi(argv[2]) : 1);
    if (argc > 3) hero_no = atoi(argv[3]);
    if (getenv("EDITOR_TEST")) editor_mode = atoi(getenv("EDITOR_TEST")) == 2 ? 2 : 1;
    mkdir("/tmp/frames", 0777);
    game_main();
    finish();
    return 0;
}
