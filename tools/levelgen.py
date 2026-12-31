"""Builds story levels for Pail's Party out of ready-made pieces.

Every piece is something the player is known to be able to get past (a jump is
3.5 blocks high and reaches across 4), and every level is afterwards played
through by the test bot before it is kept."""
import random

ROWS = 15


class Gen:
    def __init__(self, seed, d):
        self.r = random.Random(seed)
        self.d = d
        self.cols = []
        self.baddies = 0
        self.last = ""

    # -- columns
    @property
    def x(self):
        return len(self.cols)

    def col(self, ground=True):
        c = {13: "#", 14: "#"} if ground else {}
        self.cols.append(c)
        return c

    def flat(self, n, coins=False):
        first = self.x
        for _ in range(n):
            self.col()
        if coins and n >= 3:
            for i in range(first + 1, first + n - 1):
                self.cols[i][11] = "o"

    # -- pieces
    def gap(self):
        n = 3 if (self.d >= 4 and self.r.random() < 0.4) else 2
        self.col()[10] = "o"
        for i in range(n):
            self.col(False)[9 if 0 < i < n - 1 or n == 2 else 10] = "o"
        self.col()[10] = "o"
        self.flat(2)

    def stairs(self):
        h = self.r.randint(2, 3)
        self.flat(1)
        for i in range(1, h + 1):
            c = self.col()
            for r in range(13 - i, 13):
                c[r] = "#"
        for _ in range(2):
            c = self.col()
            for r in range(13 - h, 13):
                c[r] = "#"
            c[13 - h - 2] = "o"
        self.flat(3)

    def tower(self):
        self.flat(1)
        for i in range(1, 4):
            c = self.col()
            for r in range(13 - i, 13):
                c[r] = "#"
        for _ in range(3):
            c = self.col()
            for r in range(10, 13):
                c[r] = "#"
            c[8] = "o"
        for _ in range(2):
            self.col(False)[8] = "o"
        self.flat(3, coins=True)

    def islands(self):
        k = self.r.randint(2, 2 + min(self.d, 4) // 2)
        self.flat(1)
        row = 12
        for _ in range(k):
            self.col(False); self.col(False)
            for _ in range(3):
                c = self.col(False)
                c[row] = "="
                c[row - 2] = "o"
            row = max(9, min(12, row + self.r.choice((-1, -1, 0, 1, 2))))
        self.col(False); self.col(False)
        self.flat(3)

    def spikes(self):
        n = 2 if (self.d >= 3 and self.r.random() < 0.5) else 1
        self.flat(3)
        for _ in range(n):
            c = self.col()
            c[12] = "^"
            c[9] = "o"
        self.flat(3)

    def puzzle(self):
        """A plank with spikes underneath: go over the top."""
        self.flat(3)
        for i in range(4):
            c = self.col()
            c[10] = "="
            c[9] = "o"
            if i in (1, 2):
                c[12] = "^"
        self.flat(3)

    def enemy(self, kind):
        first = self.x
        self.flat(9)
        self.cols[first + 5][12] = kind
        self.cols[first + 1][11] = "o"
        self.cols[first + 2][11] = "o"
        self.baddies += 1

    def upper(self):
        """A high road of planks with coins, a low road with a spike."""
        n = self.r.randint(6, 8)
        first = self.x
        self.flat(n + 2)
        for i in range(first + 2, first + n):
            self.cols[i][9] = "="
            self.cols[i][8] = "o"
        self.cols[first + self.r.randint(4, n - 2)][12] = "^"
        self.flat(1)

    def tunnel(self):
        n = self.r.randint(5, 7)
        self.flat(2)
        for _ in range(n):
            c = self.col()
            c[10] = "R"
            c[12] = "o"
        self.flat(2)

    def bridge(self):
        n = self.r.randint(5, 7)
        self.flat(2)
        first = self.x
        for _ in range(n):
            self.col(False)[13] = "="
        if self.d >= 4:
            self.cols[first + n // 2][12] = "G"
            self.baddies += 1
        else:
            for i in range(first + 1, first + n - 1):
                self.cols[i][11] = "o"
        self.flat(3)

    def rest(self, heart):
        first = self.x
        self.flat(4)
        self.cols[first + 1][12] = "C"
        if heart:
            self.cols[first + 2][12] = "h"

    def power(self, ch):
        first = self.x
        self.flat(3)
        self.cols[first + 1][12] = ch

    # -- the whole level
    def body(self, length, powers):
        """Pieces one after another until the level is 'length' long, with a
        checkpoint about every 30 blocks and the power-ups spread evenly."""
        start = self.x
        powers = list(powers)
        power_at = [start + (length - start) * (i + 1) // (len(powers) + 1) for i in range(len(powers))]
        next_rest = self.x + 22
        hearts = 0
        picks = 0
        cap = (3 + self.d) * max(1, (length - start) // 100)
        while self.x < length:
            if self.x >= next_rest:
                hearts += 1
                self.rest(heart=(hearts % 2 == 1))
                next_rest = self.x + 28
                self.last = "rest"
                continue
            if powers and self.x >= power_at[0]:
                self.power(powers.pop(0))
                power_at.pop(0)
                continue
            d = self.d
            choices = [("flat", 2), ("gap", 3), ("stairs", 2), ("spikes", 2),
                       ("upper", 1), ("tunnel", 1), ("tower", 1)]
            if d >= 2: choices.append(("islands", 2))
            if d >= 3: choices.append(("puzzle", 1))
            if d >= 3: choices.append(("bridge", 1))
            if self.baddies < cap:
                choices.append(("boo", 3 + d // 2))
                if d >= 2: choices.append(("gray", 1 + d // 2))
            names = [n for n, w in choices for _ in range(w) if n != self.last]
            pick = self.r.choice(names)
            picks += 1
            if picks % 3 == 0 and self.baddies < cap and self.last not in ("boo", "gray"):
                pick = "gray" if (d >= 2 and self.r.random() < 0.2 + d * 0.06) else "boo"   # a baddie every third piece
            self.last = pick
            if pick == "flat": self.flat(self.r.randint(4, 6), coins=True)
            elif pick == "boo": self.enemy("B")
            elif pick == "gray": self.enemy("G")
            else: getattr(self, pick)()

    def build(self, length, powers):
        self.flat(6)
        self.cols[2][12] = "P"
        self.cols[4][11] = "o"
        self.cols[5][11] = "o"
        self.gap()
        self.body(length - 10, powers)
        first = self.x
        self.flat(8)
        self.cols[first + 5][12] = "F"
        return self

    def build_middle(self, length, powers):
        """A stretch to go between the start and the end of a hand-made level."""
        self.flat(3)
        self.rest(heart=True)
        self.body(length - 4, powers)
        self.rest(heart=True)
        return self

    def grid(self):
        g = [[" "] * self.x for _ in range(ROWS)]
        for x, c in enumerate(self.cols):
            for r, ch in c.items():
                g[r][x] = ch
        return g


def add_roof(g):
    w = len(g[0])
    for c in range(w):
        if g[0][c] == " ":
            g[0][c] = "R"
        clear = all(g[r][cc] == " " for r in range(1, 6)
                    for cc in range(max(0, c - 1), min(w, c + 2)))
        if clear and c % 9 in (3, 4, 5):
            g[1][c] = "R"
            if c % 9 == 4 and c % 2 == 0:
                g[2][c] = "R"
    return g


LONGER = 6          # every level is this many times its first length


def power_list(first):
    """Eight power-ups for a level, starting with the two it is known for."""
    order = first + "".join(ch for ch in "*>+-" if ch not in first)
    return (order * 2)[:8]


def rows_text(g):
    return "\n".join("".join(r).rstrip() for r in g) + "\n"


def level_text(seed, d, powers):
    g = add_roof(Gen(seed, d).build(LONGER * (96 + 6 * d), power_list(powers)).grid())
    return rows_text(g)


class Level:
    def __init__(self, width, story, sky="day", music=1):
        self.w = width
        self.story = story
        self.sky = sky
        self.music = music
        self.g = [[" "] * width for _ in range(15)]
    def ground(self, c0, c1, top=13):
        for c in range(c0, c1 + 1):
            for r in range(top, 15):
                self.g[r][c] = "#"
    def fill(self, ch, row, c0, c1=None):
        for c in range(c0, (c1 if c1 is not None else c0) + 1):
            self.g[row][c] = ch
    def roof(self):
        """A stone roof along the top, with bits hanging down where there is room."""
        for c in range(self.w):
            if self.g[0][c] == " ":
                self.g[0][c] = "R"
            clear = all(self.g[r][cc] == " " for r in range(1, 6)
                        for cc in range(max(0, c - 1), min(self.w, c + 2)))
            if clear and c % 9 in (3, 4, 5):
                self.g[1][c] = "R"
                if c % 9 == 4 and c % 2 == 0:
                    self.g[2][c] = "R"
        return self
    def text(self):
        return "\n".join("".join(r).rstrip() for r in self.g) + "\n"

def level1():
    L = Level(72, ["* LEVEL 1 - Get away from the party!"], "day", 1)
    L.ground(0, 17); L.fill("P", 12, 2)
    L.fill("o", 11, 6, 8)
    for c, r in ((17, 10), (18, 9), (19, 9), (20, 10)): L.fill("o", r, c)
    L.ground(20, 34)
    L.fill("h", 12, 23)
    L.fill("#", 12, 26, 28); L.fill("o", 10, 26, 28)
    L.fill("B", 12, 32)
    L.ground(38, 52)
    L.fill("C", 12, 39)
    L.fill("=", 10, 41, 44); L.fill("o", 9, 41, 44)
    L.fill("=", 7, 46, 49);  L.fill("o", 6, 46, 49)
    L.fill("^", 12, 50, 51)
    L.ground(55, 71)
    L.fill("o", 10, 53, 54)
    L.fill("B", 12, 62); L.fill("o", 11, 63, 65)
    L.fill("F", 12, 68)
    return L

def level2():
    L = Level(92, ["* LEVEL 2 - Pail's helpers are everywhere."], "sunset", 2)
    L.ground(0, 11); L.fill("P", 12, 2)
    L.fill("o", 11, 5, 6)
    L.fill("#", 12, 9, 11); L.fill("#", 11, 10, 11); L.fill("#", 10, 11)
    L.fill("=", 10, 14, 16); L.fill("o", 8, 14, 16)
    L.fill("=", 10, 19, 21); L.fill("o", 8, 19, 21)
    L.ground(24, 45)
    L.fill("h", 12, 25); L.fill("o", 11, 27, 28)
    L.fill("G", 12, 31)
    L.fill("^", 12, 33, 34); L.fill("o", 9, 33, 34)
    L.fill("B", 12, 40)
    L.fill("#", 12, 44, 45); L.fill("#", 11, 44, 45)
    L.fill("o", 9, 44, 45)
    L.ground(49, 62)
    L.fill("C", 12, 49); L.fill("h", 12, 50)
    L.fill("=", 10, 52, 55); L.fill("o", 9, 52, 55)
    L.fill("^", 12, 53, 54)
    L.fill("G", 12, 60)
    L.ground(66, 91)
    L.fill("o", 9, 63, 65)
    L.fill("#", 12, 70, 72); L.fill("#", 11, 71, 72); L.fill("#", 10, 72)
    L.fill("o", 8, 72); L.fill("o", 9, 74, 75)
    L.fill("B", 12, 80); L.fill("^", 12, 84)
    L.fill("o", 10, 83, 85)
    L.fill("F", 12, 88)
    return L

def level3():
    L = Level(126, ["* LEVEL 11 - A giant Crazy Boohaloo guards the way out."], "night", 3)
    L.ground(0, 8); L.fill("P", 12, 2)
    L.fill("o", 11, 5, 7)
    L.fill("=", 12, 11, 13); L.fill("o", 10, 11, 13)
    L.fill("=", 10, 16, 18); L.fill("o", 8, 16, 18)
    L.fill("=", 8, 21, 23);  L.fill("o", 6, 21, 23)
    L.fill("=", 11, 26, 28); L.fill("o", 9, 26, 28)
    L.ground(31, 50)
    L.fill("h", 12, 32); L.fill("C", 12, 33)
    L.fill("G", 12, 36); L.fill("^", 12, 38, 39); L.fill("B", 12, 43)
    L.fill("o", 9, 38, 39)
    L.fill("#", 12, 47, 50); L.fill("#", 11, 48, 50); L.fill("#", 10, 49, 50)
    L.fill("o", 8, 49, 50)
    L.fill("=", 9, 53, 55);  L.fill("o", 7, 53, 55)
    L.fill("=", 9, 58, 60);  L.fill("o", 7, 59)
    L.fill("=", 11, 63, 65); L.fill("o", 9, 63, 65)
    L.ground(68, 85)
    L.fill("C", 12, 68); L.fill("h", 12, 69)
    L.fill("^", 12, 71); L.fill("o", 10, 71)
    L.fill("B", 12, 75)
    L.fill("=", 10, 77, 80); L.fill("o", 9, 77, 80)
    L.fill("^", 12, 78, 79)
    L.fill("G", 12, 83)
    L.fill("=", 12, 88, 89); L.fill("o", 10, 88, 89)
    L.ground(92, 125)
    L.fill("C", 12, 93); L.fill("h", 12, 94); L.fill("+", 12, 95)
    L.fill("#", 12, 96)
    L.fill("=", 9, 100, 101); L.fill("h", 8, 100)
    L.fill("=", 9, 115, 116); L.fill("h", 8, 116)
    L.fill("o", 10, 105, 110)
    L.fill("T", 12, 109)
    L.fill("F", 12, 119)
    for r in range(5, 13):
        L.fill("#", r, 122, 125)
    return L

def level4():
    L = Level(64, ["* LEVEL 12 - Pail is waiting."], "cave", 4)
    L.ground(0, 9); L.fill("P", 12, 2)
    L.fill("h", 12, 5); L.fill("o", 11, 7, 8)
    L.fill("=", 11, 12, 14); L.fill("o", 9, 12, 14)
    L.fill("=", 9, 17, 19);  L.fill("o", 7, 17, 19)
    L.ground(22, 63)
    L.fill("B", 12, 26); L.fill("G", 12, 30)
    L.fill("o", 11, 23, 24)
    L.fill("C", 12, 32); L.fill("h", 12, 33)
    L.fill("#", 12, 34)
    L.fill("=", 9, 38, 39); L.fill("h", 8, 38)
    L.fill("=", 9, 53, 54); L.fill("h", 8, 54)
    L.fill("o", 10, 44, 48)
    L.fill("K", 12, 46)
    L.fill("F", 12, 57)
    for r in range(5, 13):
        L.fill("#", r, 60, 63)
    return L



def stretched(L, prefix_end, suffix_start, seed, d, powers):
    """A hand-made level made LONGER times as long: it starts and ends exactly as
    before, with a long made-up stretch put in between."""
    want = L.w * LONGER
    keep = (prefix_end + 1) + (L.w - suffix_start)
    mid = Gen(seed, d).build_middle(want - keep, power_list(powers)).grid()
    g = []
    for r in range(ROWS):
        g.append(L.g[r][:prefix_end + 1] + mid[r] + L.g[r][suffix_start:])
    return rows_text(add_roof(g))


# the hand-made levels: (number, maker, where its start stops, where its end
# begins, difficulty of the new middle, power-ups, comic line)
HAND = [
    (1, level1, 52, 55, 1, "*>", "* LEVEL 1 - Get away from the party!"),
    (2, level2, 62, 66, 2, "+-", "* LEVEL 2 - Pail's helpers are everywhere."),
    (19, level3, 85, 92, 5, "+*", "* LEVEL 19 - A giant Crazy Boohaloo guards the way out."),
    (20, level4, 9, 22, 5, "*+", "* LEVEL 20 - Pail is waiting."),
]

# the made-up levels: (number, difficulty, sky, music, power-ups, name)
PLAN = [
    (3, 2, "forest", 5, "*>", "The Whispering Forest"),
    (4, 2, "mountains", 13, "+-", "The High Mountains"),
    (5, 2, "snow", 6, ">*", "Snowy Peaks"),
    (6, 3, "desert", 7, "-+", "The Dusty Desert"),
    (7, 3, "sea", 8, "*+", "Seaside Dash"),
    (8, 3, "underwater", 14, ">-", "Deep Blue"),
    (9, 3, "jungle", 15, "+*", "The Tangled Jungle"),
    (10, 4, "city", 9, ">+", "City Lights"),
    (11, 4, "factory", 16, "*-", "The Clanking Factory"),
    (12, 4, "storm", 17, "+>", "The Thunderstorm"),
    (13, 4, "candy", 18, "-*", "Sweet Shop Hills"),
    (14, 4, "clouds", 19, ">*", "Above the Clouds"),
    (15, 5, "space", 10, "+-", "Up in Space"),
    (16, 5, "haunted", 20, "*>", "The Spooky Woods"),
    (17, 5, "volcano", 11, "-+", "The Volcano"),
    (18, 5, "party", 12, ">+", "The Party Hall"),
]
LAST = 20
HELLS = 4


def story_level(n, seed):
    """Everything about story level n: (sky, music, comic lines, map text)."""
    for num, maker, pe, ss, d, powers, line in HAND:
        if num == n:
            L = maker()
            return L.sky, L.music, [line], stretched(L, pe, ss, seed, d, powers)
    for num, d, sky, music, powers, name in PLAN:
        if num == n:
            return sky, music, ["* LEVEL %d - %s" % (n, name)], level_text(seed, d, powers)
    raise ValueError(n)


def hell_level(seed):
    """A secret level: fiery, crowded, and ending with Pail himself."""
    return "hell", 21, [], stretched(level4(), 9, 22, seed, 6, "*+")


# ====================================================================== Act 2
class Gen2(Gen):
    """Act 2 pieces: lava, fireballs, water, Colby, cages, wanted posters."""
    def __init__(self, seed, d, world):
        Gen.__init__(self, seed, d)
        self.world = world              # "hell" or "dark"

    def lava_pool(self):
        n = self.r.randint(2, 3)
        self.flat(2)
        hot = self.r.randrange(n) if self.r.random() < 0.6 else -1
        for i in range(n):
            c = self.col()
            c[13] = "f" if i == hot else "L"
            c[9] = "o"
        self.flat(2)

    def fire_lake(self):
        """A wide lake of lava, with a fire shield waiting just before it."""
        n = self.r.randint(8, 12)
        first = self.x
        self.flat(4)
        self.cols[first + 1][12] = "J"
        for i in range(n):
            c = self.col()
            c[13] = "f" if i % 4 == 2 else "L"
            if i % 2 == 0:
                c[11] = "o"
        self.flat(3)

    def water(self, n, roofed, shield):
        """A raised pool: three steps up, three blocks of water, three steps down."""
        first = self.x
        self.flat(3)
        if shield:
            self.cols[first + 1][12] = "A"
        for i in range(1, 4):
            c = self.col()
            for r in range(13 - i, 13):
                c[r] = "#"
        for i in range(n):
            c = self.col()
            for r in (10, 11, 12):
                c[r] = "W"
            if roofed and 3 <= i < n - 3:       # solid rock right up to the roof:
                for r in range(1, 10):          # the only way is under the water
                    c[r] = "R"
            if i % 7 == 4:
                c[12] = "b"
            elif i % 2 == 1:
                c[11] = "o"
        for i in range(3, 0, -1):
            c = self.col()
            for r in range(13 - i, 13):
                c[r] = "#"
        self.flat(2)

    def water_pool(self):
        self.water(self.r.randint(7, 11), False, False)

    def water_tunnel(self):
        self.water(self.r.randint(26, 36), True, self.r.random() < 0.4)

    def jet_section(self):
        """A part only The Mick can pass (press Tab at the sign): a wall far
        too tall to jump, then wide drops, each with a spiked pillar or a
        gate to fly through.  The flag at the far end changes you back."""
        self.rest(heart=True)
        first = self.x
        self.flat(8)
        self.cols[first + 1][12] = "j"
        for _ in range(3):                           # the wall: 7 blocks high
            c = self.col()
            for r in range(6, 13):
                c[r] = "#"
        self.flat(5, coins=True)                     # somewhere to land and fill up
        n = 2 + (self.d >= 4) + (self.d >= 6)
        wh = 4 if self.d < 5 else 3                  # how tall the way through is
        for k in range(n):
            w = self.r.randint(12, 14)
            at = self.r.randint(7, w - 4)
            gate = self.r.random() < 0.5
            top = self.r.randint(wh + 3, 10)         # a pillar: the row its spikes are on
            hs = self.r.randint(3, 9)                # a gate: the top row of its hole
            for i in range(w):
                c = self.col(False)
                if i in (at, at + 1):
                    if gate:
                        for r in range(1, 15):
                            if not hs <= r < hs + wh:
                                c[r] = "R" if r < hs else "#"
                    else:
                        c[top] = "^"
                        for r in range(top + 1, 15):
                            c[r] = "#"
                        for r in range(1, top - wh):
                            c[r] = "R"
                elif i == at - 2:
                    c[(hs + 1) if gate else (top - 2)] = "o"
            self.flat(5, coins=(k % 2 == 0))
        first = self.x
        self.flat(4)
        self.cols[first + 1][12] = "e"
        self.rest(heart=False)

    def poster(self):
        first = self.x
        self.flat(6, coins=True)
        self.cols[first + 3][12] = "w"

    def cage(self, ch):
        first = self.x
        self.flat(7)
        self.cols[first + 3][12] = ch
        self.cols[first + 1][11] = "o"
        self.cols[first + 5][11] = "o"

    def body(self, length, powers, specials=()):
        start = self.x
        powers = list(powers)
        power_at = [start + (length - start) * (i + 1) // (len(powers) + 1) for i in range(len(powers))]
        specials = sorted((start + int((length - start) * f), fn) for f, fn in specials)
        next_rest = self.x + 22
        hearts = 0
        picks = 0
        cap = (3 + self.d) * max(1, (length - start) // 100)
        hell = self.world == "hell"
        while self.x < length:
            if self.x >= next_rest:
                hearts += 1
                self.rest(heart=(hearts % 2 == 1))
                next_rest = self.x + 28
                self.last = "rest"
                continue
            if specials and self.x >= specials[0][0]:
                specials.pop(0)[1]()
                self.last = "special"
                continue
            if powers and self.x >= power_at[0]:
                self.power(powers.pop(0))
                power_at.pop(0)
                continue
            d = self.d
            choices = [("flat", 1), ("gap", 2), ("stairs", 2), ("spikes", 1),
                       ("upper", 1), ("tunnel", 1), ("tower", 1), ("islands", 2),
                       ("puzzle", 1), ("bridge", 1)]
            if hell:
                choices += [("lava_pool", 5), ("fire_lake", 2)]
            elif self.world == "dark":
                choices += [("water_pool", 3), ("water_tunnel", 2), ("poster", 3), ("lava_pool", 1)]
            elif self.world == "city":
                choices += [("water_pool", 2), ("water_tunnel", 1), ("lava_pool", 1)]
            elif self.world == "bog":           # Estonia's bogs: pools, and planks across them
                choices += [("water_pool", 4), ("water_tunnel", 1), ("bridge", 3), ("islands", 2)]
            elif self.world == "coast":         # the seaside
                choices += [("water_pool", 3), ("water_tunnel", 2), ("islands", 2)]
            if self.baddies < cap and self.world == "normal":
                choices += [("boo", 3), ("gray", 3)]
            elif self.baddies < cap and self.world == "danky":
                choices += [("boo", 2), ("gray", 2), ("colby", 2), ("superball", 3), ("minitak", 3)]
            elif self.baddies < cap:
                choices += [("boo", 2), ("gray", 2), ("colby", 3)]
            names = [n for n, w in choices for _ in range(w) if n != self.last]
            pick = self.r.choice(names)
            picks += 1
            if picks % 3 == 0 and self.baddies < cap and self.last not in ("boo", "gray", "colby", "superball", "minitak"):
                if self.world == "danky":
                    pick = self.r.choice(("superball", "minitak", "superball", "colby", "gray", "boo"))
                else:
                    pick = self.r.choice(("gray", "boo") if self.world == "normal" else ("colby", "colby", "gray", "boo"))
            self.last = pick
            if pick == "flat": self.flat(self.r.randint(4, 6), coins=True)
            elif pick == "boo": self.enemy("B")
            elif pick == "gray": self.enemy("G")
            elif pick == "colby": self.enemy("Y")
            elif pick == "superball": self.enemy("s")
            elif pick == "minitak": self.enemy("t")
            else: getattr(self, pick)()

    def bombs(self):
        """A Dank Bomb to pick up (another grows in its place later)."""
        first = self.x
        self.flat(5)
        self.cols[first + 2][12] = "q"

    def build2(self, length, powers, specials, ending):
        self.flat(6)
        self.cols[2][12] = "P"
        self.cols[4][11] = "o"
        self.cols[5][11] = "o"
        if self.world == "hell": self.lava_pool()
        elif self.world == "dark": self.poster()
        else: self.flat(5, coins=True)
        self.body(length - 10, powers, specials)
        ending(self)
        return self


def end_flag(g):
    first = g.x
    g.flat(8)
    g.cols[first + 5][12] = "F"

def end_taksee(g):
    """Taksee guards Gray's vortex."""
    g.rest(heart=True)
    first = g.x
    g.flat(34)
    for c in (first + 5, first + 6):
        g.cols[c][9] = "="
    g.cols[first + 5][8] = "h"
    g.cols[first + 16][12] = "X"
    for c in range(first + 10, first + 15):
        g.cols[c][10] = "o"
    g.cols[first + 30][12] = "V"

def end_mega(g):
    """Pail's machine, on a floor with two puddles of water."""
    g.rest(heart=True)
    first = g.x
    g.flat(38)
    for c in (first + 3, first + 4, first + 5, first + 30, first + 31, first + 32):
        g.cols[c][9] = "="
    g.cols[first + 4][8] = "h"
    g.cols[first + 31][8] = "h"
    for c in list(range(first + 10, first + 14)) + list(range(first + 21, first + 25)):
        g.cols[c][12] = "~"
    g.cols[first + 17][12] = "M"
    g.cols[first + 35][12] = "F"


# Act 2: (number, world, difficulty, sky, music, power-ups, name, extra comic lines)
PLAN2 = [
    (1, "hell", 3, "hell", 21, "*>", "The Gates of Fire", []),
    (2, "hell", 3, "hellcave", 23, "+-", "The Burning Cavern",
        ["* Somebody is shouting for help. One of Pail's prisoners?"]),
    (3, "hell", 4, "hellcastle", 11, ">*", "The Castle of Flames", []),
    (4, "hell", 4, "hell", 23, "-+", "Fireball Alley", []),
    (5, "hell", 5, "hellcave", 21, "*+", "Lava Lakes",
        ["* Another cage! Somebody in there is VERY hungry."]),
    (6, "hell", 5, "hellcastle", 20, ">-", "The Last Furnace", []),
    (7, "hell", 5, "hell", 23, "+*", "Taksee's Gate",
        ["gray: Pail went through my vortex. You will never get past Taksee!",
         "taksee: My punch reaches TEN blocks. Come and try it."]),
    (8, "dark", 4, "clocks", 25, "*>", "The Melting Clocks",
        ["* Where IS this? Everything here is wrong.",
         "* And there are posters everywhere... with YOUR face on them."]),
    (9, "dark", 4, "eyes", 26, "+-", "A Thousand Eyes",
        ["* One more friend is locked up in here somewhere."]),
    (10, "dark", 4, "stairs", 20, ">*", "Stairs to Nowhere", []),
    (11, "dark", 5, "upside", 25, "-+", "Upside-Down Town", []),
    (12, "dark", 5, "chess", 26, "*+", "The Giant's Chessboard", []),
    (13, "dark", 5, "clocks", 17, ">-", "Tick, Tock, Drip", []),
    (14, "dark", 5, "eyes", 25, "+*", "Who Is Watching?", []),
    (15, "dark", 5, "upside", 26, "*>", "The Wrong Way Up", []),
    (16, "dark", 6, "stairs", 10, "+-", "Doors in the Air", []),
    (17, "dark", 6, "chess", 25, ">*", "Checkmate", []),
    (18, "dark", 6, "eyes", 26, "-+", "The Last Eye", []),
    (19, "dark", 6, "stairs", 20, "*+", "The Last Door", []),
    (20, "dark", 6, "clocks", 26, ">+", "Pail's Machine",
        ["pail: You followed me all this way? Then meet my MACHINE!",
         "* It makes Pail bigger. Stronger. And full of lightning.",
         "* But lightning and water do not mix..."]),
]
LAST2 = 20
CAGES = {2: "1", 5: "2", 9: "3"}          # Carbs roller, Tony, Flapjack


def act2_level(n, seed):
    """Everything about Act 2 level n: (sky, music, comic lines, map text)."""
    num, world, d, sky, music, powers, name, extra = PLAN2[n - 1]
    g = Gen2(seed, d, world)
    specials = []
    if n in CAGES:
        specials.append((0.5, lambda: g.cage(CAGES[n])))
    if world == "dark":
        specials.append((0.25, g.water_pool))
        specials.append((0.7, g.water_tunnel))
    else:
        specials.append((0.3, g.fire_lake))
    ending = end_taksee if n == 7 else end_mega if n == 20 else end_flag
    g.build2(LONGER * (96 + 6 * d), power_list(powers), specials, ending)
    return sky, music, ["* ACT 2, LEVEL %d - %s" % (n, name)] + extra, rows_text(add_roof(g.grid()))


# ====================================================================== Act 3
def end_tony(g):
    """Level 10: another note on the floor, and Tony - as big as a house."""
    g.rest(heart=True)
    first = g.x
    g.flat(16)
    g.cols[first + 4][12] = "n"
    g.cols[first + 11][12] = "O"

def end_taksee2(g):
    g.rest(heart=True)
    first = g.x
    g.flat(36)
    for c in (first + 5, first + 6):
        g.cols[c][9] = "="
    g.cols[first + 5][8] = "h"
    g.cols[first + 3][12] = "?"
    g.cols[first + 17][12] = "Z"
    for c in range(first + 10, first + 15):
        g.cols[c][10] = "o"
    g.cols[first + 32][12] = "F"

def end_machine(g):
    """Pail's mass destruction machine.  Solid stairs on the left are a safe
    way up to its head; the planks on the right are not so safe."""
    g.rest(heart=True)
    first = g.x
    g.flat(46)
    for c, ch in ((first + 2, "?"), (first + 4, "?"), (first + 6, "h")):
        g.cols[c][12] = ch
    for step in range(4):                       # 1, 2, 3 and 4 blocks high
        for c in (first + 8 + step * 2, first + 9 + step * 2):
            for r in range(12 - step, 13):
                g.cols[c][r] = "#"
    g.cols[first + 18][12] = "D"
    for c in (first + 25, first + 26, first + 27):
        g.cols[c][7] = "="
    for c in (first + 29, first + 30, first + 31):
        g.cols[c][9] = "="
    for c in (first + 33, first + 34):
        g.cols[c][11] = "="
    g.cols[first + 30][8] = "?"
    g.cols[first + 26][6] = "h"
    g.cols[first + 37][12] = "6"
    g.cols[first + 39][12] = "7"
    g.cols[first + 43][12] = "F"


# Act 3: (number, world, difficulty, sky, power-ups, name, extra comic lines)
PLAN3 = [
    (1, "normal", 2, "day", "*>", "Home Sweet Home", []),
    (2, "normal", 2, "forest", "+-", "Through the Woods", []),
    (3, "normal", 3, "mountains", ">*", "The Mick's Hideout",
        ["* Somebody up here has a JET PACK. They call him The Mick."]),
    (4, "normal", 3, "sunset", "-+", "Sunset Road", []),
    (5, "normal", 3, "snow", "*+", "Snow Day", []),
    (6, "normal", 4, "desert", ">-", "The Dusty Trail", []),
    (7, "normal", 4, "sea", "+*", "By the Sea", []),
    (8, "normal", 4, "city", "*>", "Big City Lights", []),
    (9, "normal", 5, "night", "+-", "Night Watch", []),
    (10, "normal", 5, "storm", ">*", "Tony's Big Yawn",
        ["* Pail's trail ends here... next to a very, very big Tony.",
         "* (Tony can't come on this one. You'll see why.)"]),
    (11, "city", 4, "ruins", "-+", "Down the Hatch",
        ["* So this is the inside of Tony. It looks like a city - but nobody is home."]),
    (12, "city", 4, "subway", "*+", "Where Did They Go?",
        ["wand: Wait. Where are Mable and Carbs roller?",
         "* They were right behind you. Now they are gone!"]),
    (13, "city", 5, "neon", ">-", "Neon Nowhere", []),
    (14, "city", 5, "overgrown", "+*", "The Green City", []),
    (15, "city", 5, "ruins", "*>", "Taksee's Corner",
        ["taksee: You again! This time my punch will send you FLYING.",
         "* When his fist goes up, JUMP - or the shaking ground will hold you fast."]),
    (16, "city", 5, "subway", "+-", "The Last Train", []),
    (17, "city", 6, "neon", ">*", "Albert's Alley",
        ["* Albert lives down here. He knows the way - and for 100 coins he will come too."]),
    (18, "city", 6, "overgrown", "-+", "Vines and Wires", []),
    (19, "city", 6, "ruins", "*+", "The Way Out", []),
    (20, "normal", 6, "house", ">+", "The Machine",
        ["* Home at last. And there, in the middle of the room...",
         "pail: Meet my MASS DESTRUCTION MACHINE!",
         "mable: Help! He has us locked up!"]),
]
LAST3 = 20


def act3_level(n, seed):
    """Everything about Act 3 level n: (sky, music, comic lines, map text)."""
    num, world, d, sky, powers, name, extra = PLAN3[n - 1]
    g = Gen2(seed, d, world)
    specials = []
    if n == 3:
        specials.append((0.5, lambda: g.cage("4")))
    if n == 17:
        specials.append((0.5, lambda: g.cage("5")))
    if world == "city":
        specials.append((0.3, g.water_pool))
        specials.append((0.75, g.water_tunnel))
    if n >= 3:                                  # The Mick's jet-pack parts
        specials.append((0.78 if n == 3 else 0.42, g.jet_section))
        if n >= 10:
            specials.append((0.9, g.jet_section))
    ending = {10: end_tony, 15: end_taksee2, 20: end_machine}.get(n, end_flag)
    g.build2(LONGER * (96 + 6 * d), power_list(powers), specials, ending)
    grid = add_roof(g.grid())
    if n == 1:
        grid = secret_hole(grid)                # the way up to the secret level
    return sky, 27 + n, ["* ACT 3, LEVEL %d - %s" % (n, name)] + extra, rows_text(grid)


# ---------------------------------------------------------------- the secret level
def secret_hole(g):
    """Act 3 level 1 has a hole in its roof, about a third of the way along,
    over plain ground with nothing to climb on: only somebody who can fly
    (Mable) can reach it.  A few coins hang under it as a hint."""
    w = len(g[0])
    for c in range(w // 3, w - 60):
        cols = range(c - 3, c + 6)
        open_air = all(g[r][cc] == " " for cc in cols for r in range(3, 12)) \
            and all(g[r][cc] in " R" for cc in cols for r in (1, 2))
        if open_air and all(g[13][cc] == "#" for cc in cols):
            for cc in range(c - 1, c + 4):
                g[1][cc] = g[2][cc] = " "
            for cc in (c, c + 1, c + 2):
                g[0][cc] = "S"
            for r in (4, 6, 8):
                g[r][c + 1] = "o"
            return g
    raise ValueError("no room for the hole in the roof")


def end_danky(g):
    """Danky Boy's arena.  Dank Bombs grow on the ground at the way in and
    on the two little platforms; Derp 10.53 is locked up behind him."""
    g.rest(heart=True)
    first = g.x
    g.flat(46)
    for c in (first + 5, first + 6, first + 7, first + 26, first + 27, first + 28):
        g.cols[c][9] = "="
    g.cols[first + 6][8] = "q"
    g.cols[first + 27][8] = "q"
    g.cols[first + 2][12] = "q"
    g.cols[first + 3][12] = "h"
    g.cols[first + 17][12] = "N"
    g.cols[first + 36][12] = "8"
    g.cols[first + 42][12] = "F"


def secret_level(seed):
    """The secret level, in the Danky world: (sky, music, comic lines, map
    text).  It is twice as long as the longest ordinary level."""
    d = 6
    g = Gen2(seed, d, "danky")
    specials = [(f, g.bombs) for f in (0.1, 0.27, 0.44, 0.61, 0.78, 0.92)]
    g.build2(2 * LONGER * (96 + 6 * 5), (power_list("*>") + power_list("+-")), specials, end_danky)
    story = ["* THE SECRET LEVEL - The Danky World",
             "* Up through the hole in the sky... and everything is INSIDE OUT.",
             "mable: Orange sky? Purple grass? This must be the DANKY WORLD!",
             "--",
             "* SuperBalls bounce about in here, and mini Taksees throw them at you.",
             "* Pick up DANK BOMBS and throw them with B. They go off with a bang!",
             "danky: I am DANKY BOY. Nobody gets past my laser eyes. NOBODY!"]
    return "danky", 48, story, rows_text(add_roof(g.grid()))



# ====================================================================== Act 4
def end_portal(g):
    """Level 3: the portal to the real world, spinning at the end of the road."""
    g.rest(heart=True)
    first = g.x
    g.flat(16)
    for c in range(first + 3, first + 8):
        g.cols[c][10] = "o"
    g.cols[first + 11][12] = "U"


def end_taksee4(g):
    """Taksee, landed in Kaali crater; then the flag."""
    g.rest(heart=True)
    first = g.x
    g.flat(34)
    for c in (first + 5, first + 6):
        g.cols[c][9] = "="
    g.cols[first + 5][8] = "h"
    g.cols[first + 16][12] = "X"
    for c in range(first + 10, first + 15):
        g.cols[c][10] = "o"
    g.cols[first + 30][12] = "F"


# Act 4: (number, world, difficulty, sky, power-ups, name, extra comic lines)
PLAN4 = [
    (1, "normal", 3, "day", "*>", "Home at Last?",
        ["* The Machine is in bits and Pail has gone. But something, somewhere, is humming."]),
    (2, "normal", 3, "forest", "+-", "The Humming Wood", []),
    (3, "normal", 4, "storm", ">*", "The Portal",
        ["* The humming is just over the hill now. Something bright is spinning in the air..."]),
    (4, "estonia", 3, "birch", "*+", "Big Egg Hill",
        ["* Suur Munamagi - Big Egg Hill - is the highest place in Estonia: 318 metres up."]),
    (5, "estonia", 3, "forest", ">-", "Half of It Is Forest",
        ["* Half of Estonia is forest. Mind the Boohaloos behind the trees."]),
    (6, "bog", 4, "bog", "+*", "The Fifth Season",
        ["* Soomaa has FIVE seasons. In the fifth one the rivers flood and people go about by boat.",
         "* You have no boat. Take a deep breath!"]),
    (7, "bog", 4, "bog", "*>", "The Bog Walk",
        ["* About a fifth of Estonia is bog. Keep to the planks!"]),
    (8, "coast", 4, "baltic", "-+", "Parnu Beach",
        ["* Parnu is Estonia's summer capital. Today the beach belongs to Colby."]),
    (9, "estonia", 4, "snow", ">*", "The Ice Road",
        ["* In a cold winter you can DRIVE to the islands - over the frozen sea."]),
    (10, "estonia", 5, "windmill", "+-", "Kaali Crater",
        ["* A meteorite fell on the island of Saaremaa thousands of years ago, and left a round lake.",
         "taksee: Something else has just landed here. ME."]),
    (11, "estonia", 4, "windmill", "*+", "Windmill Island",
        ["* Estonia has more than two thousand islands. This one has windmills."]),
    (12, "coast", 5, "baltic", ">-", "The Old Lighthouse",
        ["* Kopu lighthouse has been shining for about five hundred years."]),
    (13, "estonia", 5, "aurora", "+*", "Northern Lights",
        ["* On a clear winter night the sky itself puts on a show."]),
    (14, "coast", 5, "baltic", "*>", "The Giant Stones",
        ["* The ice carried these giant stones here long, long ago, and left them on the shore."]),
    (15, "estonia", 5, "midsummer", "-+", "Midsummer Night",
        ["* Jaanipaev! The night hardly gets dark at all, and everybody lights a bonfire."]),
    (16, "estonia", 5, "midsummer", ">*", "The Giant Swing",
        ["* Kiiking is an Estonian sport: swing so high that you go right over the top!"]),
    (17, "bog", 6, "bog", "+-", "Mist on the Moor", []),
    (18, "estonia", 6, "tallinn", "*+", "Tallinn Old Town",
        ["* Tallinn's walls and towers have stood for hundreds of years.",
         "* One of the towers is called Fat Margaret. Do not tell her we said so."]),
    (19, "estonia", 6, "tallinn", ">-", "Up Toompea Hill",
        ["* At the top of the hill stands Tall Hermann, flying the blue, black and white flag."]),
    (20, "estonia", 6, "song", "+*", "The Song Festival",
        ["pail: You used MY machine. So I have built a BIGGER one!",
         "* Thousands of singers have stopped to watch.",
         "* Remember: lightning and water do not mix..."]),
]
LAST4 = 20


def act4_level(n, seed):
    """Everything about Act 4 level n: (sky, music, comic lines, map text)."""
    num, world, d, sky, powers, name, extra = PLAN4[n - 1]
    g = Gen2(seed, d, world)
    specials = []
    if world in ("bog", "coast"):
        specials.append((0.3, g.water_pool))
        specials.append((0.72, g.water_tunnel))
    ending = {3: end_portal, 10: end_taksee4, 20: end_mega}.get(n, end_flag)
    g.build2(LONGER * (96 + 6 * d), power_list(powers), specials, ending)
    return sky, 48 + n, ["* ACT 4, LEVEL %d - %s" % (n, name)] + extra, rows_text(add_roof(g.grid()))
