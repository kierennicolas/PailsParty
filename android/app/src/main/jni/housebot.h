/* A robot that plays the real house of Pail's Party 4.  It is only used
   by the test programs (never on a tablet or a RISC OS machine): it
   finds its way to each piece of the machine, reads the notes, works
   the lock on the chest, goes down the stairs and throws snowballs at
   Pail.  Each picture it says which keys it wants held down. */
#include <math.h>

static int hb_left, hb_right, hb_up, hb_fire, hb_frames, hb_idle, hb_said;
static int hb_esc;                      /* it wants ESCAPE pressed */
static int hb_test;                     /* extra things to try: 1 = a wrong number on
                                           each chest first, then walk away and come
                                           back; 2 = lose to Pail once before winning */
static int hb_wrong[8], hb_wrong_t, hb_lost, hb_wrongs, hb_losses;
static int hb_from[HM][HM];             /* steps from where the robot stands, -1 = no way */

static int hb_free(int x, int y)
{
    int i;
    if (x < 0 || y < 0 || x >= hmw || y >= hmh || hkind[y][x] != HK_FLOOR) return 0;
    for (i = 0; i < hobjs; i++)
        if (hobj[i].alive && hobj[i].solid > 0
            && hdist((x << 16) + 32768, (y << 16) + 32768, hobj[i].x, hobj[i].y) < hobj[i].solid + 70)
            return 0;
    return 1;
}

static void hb_flood(void)
{
    static short qx[HM * HM], qy[HM * HM];
    static const int nx[4] = { -1, 1, 0, 0 }, ny[4] = { 0, 0, -1, 1 };
    int head = 0, tail = 0, x, y, i;

    for (y = 0; y < HM; y++) for (x = 0; x < HM; x++) hb_from[y][x] = -1;
    x = hpx >> 16; y = hpy >> 16;
    hb_from[y][x] = 0; qx[tail] = (short) x; qy[tail] = (short) y; tail++;
    while (head < tail) {
        x = qx[head]; y = qy[head]; head++;
        for (i = 0; i < 4; i++) {
            int ax = x + nx[i], ay = y + ny[i];
            if (!hb_free(ax, ay) || hb_from[ay][ax] >= 0) continue;
            hb_from[ay][ax] = hb_from[y][x] + 1;
            qx[tail] = (short) ax; qy[tail] = (short) ay; tail++;
        }
    }
}

/* Turn towards a place (in squares), and walk if it is roughly ahead */
static int hb_face(double tx, double ty, int walk)
{
    double want = atan2(ty - hpy / 65536.0, tx - hpx / 65536.0) * 4096.0 / 6.283185307;
    int diff = ((int) want - hang) & 4095;
    if (diff > 2048) diff -= 4096;
    if (diff > 36) hb_right = 1; else if (diff < -36) hb_left = 1;
    if (walk && diff > -260 && diff < 260) hb_up = 1;
    return diff > -60 && diff < 60;
}

/* Head for a square: one square at a time along the shortest way */
static void hb_walk(int gx, int gy)
{
    static const int nx[4] = { -1, 1, 0, 0 }, ny[4] = { 0, 0, -1, 1 };
    int x = gx, y = gy, i, guard = 0;

    while (hb_from[y][x] > 1 && guard++ < HM * HM)
        for (i = 0; i < 4; i++) {
            int ax = x + nx[i], ay = y + ny[i];
            if (ax >= 0 && ay >= 0 && ax < HM && ay < HM
                && hb_from[ay][ax] == hb_from[y][x] - 1) { x = ax; y = ay; break; }
        }
    hb_face(x + 0.5, y + 0.5, 1);
}

static void housebot(void)
{
    static const int nx[5] = { 0, -1, 1, 0, 0 }, ny[5] = { 0, 0, 0, -1, 1 };
    int i, k, x, y, best = 1 << 30, gx = -1, gy = -1, tx = 0, ty = 0, kind = 0;
    int pulse = (hb_frames++ / 5) & 1;

    hb_left = hb_right = hb_up = hb_fire = hb_esc = 0;
    if (hpad_open && (hb_test & 1) && !hb_wrong[hfloor_no & 7]) {
        /* try the lock before the numbers are set, then give up for now */
        hb_wrong_t++;
        if (hb_wrong_t < 40) hb_fire = pulse;
        else if (hb_wrong_t < 90) ;     /* (read "NOT THAT ONE!") */
        else hb_esc = pulse;
        return;
    }
    if (!hpad_open && hb_wrong_t > 0) { /* the lock has gone away again */
        hb_wrong[hfloor_no & 7] = 1;
        hb_wrong_t = 0;
        hb_wrongs++;
    }
    if ((hb_test & 2) && !hb_lost) {    /* stand there and be hit, once */
        if (hboss == 6) { hb_lost = 1; hb_losses++; }
        if (hboss == 4) return;
    }
    if (hpad_open) {                    /* the lock: set each number, then try it */
        for (i = 0; i < 3; i++)
            if (hpad_digit[i] != hcode[i]) {
                if (hpad_at != i) hb_right = pulse; else hb_up = pulse;
                return;
            }
        hb_fire = pulse;
        return;
    }
    if (hboss == 4) {                   /* snowballs at Pail */
        if (hb_face(hpail_x / 65536.0, hpail_y / 65536.0, 0)) hb_fire = 1;
        return;
    }
    if (hboss == 2 || hboss == 3 || hboss == 6) return;
    hb_flood();
    if (hboss == 1 || hboss == 5) {     /* to the machine (and through the portal) */
        for (y = 0; y < hmh; y++)
            for (x = 0; x < hmw; x++)
                if (hb_from[y][x] >= 0 && hb_from[y][x] < 9000) {
                    k = hdist((x << 16) + 32768, (y << 16) + 32768, hmach_x, hmach_y);
                    if (k < best) { best = k; gx = x; gy = y; }
                }
        if (gx >= 0 && best < 700) {
            if (gx == (hpx >> 16) && gy == (hpy >> 16)) hb_face(hmach_x / 65536.0, hmach_y / 65536.0, 1);
            else hb_walk(gx, gy);
            return;
        }
        best = 1 << 30; gx = -1;
    }
    for (i = 0; i < hobjs; i++) {       /* the nearest piece that can be reached */
        if (!hobj[i].alive || hobj[i].kind != HO_PIECE) continue;
        for (k = 0; k < 5; k++) {
            x = (hobj[i].x >> 16) + nx[k]; y = (hobj[i].y >> 16) + ny[k];
            if (x < 0 || y < 0 || x >= HM || y >= HM || hb_from[y][x] < 0) continue;
            if (hb_from[y][x] < best) {
                best = hb_from[y][x]; gx = x; gy = y; kind = 1;
                tx = hobj[i].x; ty = hobj[i].y;
            }
        }
    }
    if (gx < 0)                         /* then the chest, then the stairs */
        for (y = 0; y < hmh; y++)
            for (x = 0; x < hmw; x++) {
                int want = (hmap[y][x] == 'x' && !hchest_open && hchest_room != 0) ? 2
                         : (hkind[y][x] == HK_STAIRS && hdoor_of[y][x] >= 0
                            && hdoors[hdoor_of[y][x]].open) ? 3 : 0;
                if (want == 0 || (kind == 2 && want == 3)) continue;
                for (k = 1; k < 5; k++) {
                    int ax = x + nx[k], ay = y + ny[k];
                    if (ax < 0 || ay < 0 || ax >= HM || ay >= HM || hb_from[ay][ax] < 0) continue;
                    if (hb_from[ay][ax] < best || want < kind) {
                        best = hb_from[ay][ax]; gx = ax; gy = ay; kind = want;
                        tx = (x << 16) + 32768; ty = (y << 16) + 32768;
                    }
                }
            }
    if (gx < 0) {
        if (++hb_idle > 900 && !hb_said) {
            hb_said = 1;
            printf("HOUSEBOT: nothing it can reach on floor %d (pieces %d of %d)\n",
                   hfloor_no, hall_found, hall_total);
        }
        return;
    }
    hb_idle = 0;
    if (gx != (hpx >> 16) || gy != (hpy >> 16)) { hb_walk(gx, gy); return; }
    if (kind == 1) { hb_face(tx / 65536.0, ty / 65536.0, 1); return; }
    /* next to the chest or the stairs: stand in the middle, turn to it */
    if (hdist(hpx, hpy, (gx << 16) + 32768, (gy << 16) + 32768) > 50) {
        hb_face(gx + 0.5, gy + 0.5, 1);
        return;
    }
    if (hb_face(tx / 65536.0, ty / 65536.0, 0)) {
        if (kind == 2) hb_fire = pulse; else hb_up = 1;
    }
}
