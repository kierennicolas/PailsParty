# Pail's Party

A platform game in four acts, by **Judas Studios**.
(C) Jude Daniel Lovell McCabe 2026.

The characters are Jude's own drawings. The game was written for
**RISC OS 5** on an Acorn-style computer (an Elesar Titanium) and also runs
on **Android** tablets. Both versions are the same game, built from the same
C source file.

There are eighty long levels and a secret one. Part-way through Act 4 the
game steps out of the cartoon into a 3D house (in the style of the first
3D games of the 1990s), where the pieces of a machine have to be found
room by room before the story carries on through a cartoon Estonia.

## Get the game

The newest build of both versions is always on the
[latest release page](../../releases/latest).

| File | For | What to do with it |
| --- | --- | --- |
| `PailsParty.apk` | Android tablet | Open it on the tablet and allow the install |
| `PailsParty-RISCOS.zip` | RISC OS 5 | Unzip on the Acorn, run `Build` once, then play |

### Android

1. On the tablet, open the [latest release page](../../releases/latest) and
   tap `PailsParty.apk`.
2. Android asks whether the browser may install apps. Allow it, then tap
   **Install**. (Play Protect may ask to scan the app first, because it
   does not come from the Play Store.)
3. Later builds install over the top and keep saved games and home-made
   worlds, as long as the signing key described under "How a build happens"
   is set up. Without it, Android asks for the old app to be removed first.

### RISC OS

Use the zip, not a copy of this repository: the zip carries the RISC OS file
types. Unzip it with !SparkFS or !Infozip, then:

1. Make sure the Filer has seen the ROOL DDE (the Norcroft C compiler).
2. Hold Shift and double-click `!PailsParty` to open it.
3. Double-click `Build`.
4. Double-click `!PailsParty` to play.

`!Help` inside the application explains everything, including how to change
the pictures in !Paint and how to write levels and comics in a text editor.

## Playing on a tablet

The picture sits in the middle of the screen with the buttons over the
corners.

| Button | Does | Key on the Acorn |
| --- | --- | --- |
| Left and right arrows | Walk | Left, Right |
| Up and down arrows | Move through menus (up also jumps) | Up, Down |
| **JUMP** | Jump; choose in menus; next page of the story | Space |
| **FIRE** | Use the character's power | X or Return |
| **MICK** | Change to The Mick at a jet-pack sign, and back again | Tab |
| **MAP** | In the 3D house of Act 4: show the map of the floor | Tab |
| **x2** | Switch on double force | Alt |
| **BOMB** | Throw a Dank Bomb (secret level) | B |
| **II** (top right) | Pause menu; also goes back | Escape |

The small word on each button is the key that the game's own messages talk
about, so "SPACE to choose" means the JUMP button.

**MICK** appears in Act 3 once The Mick has been found, and at any jet-pack
sign (in home-made worlds too); it lights up when you are standing at one.
**x2** only appears when you have bought double force in the shop, and
**BOMB** only while you are carrying Dank Bombs.

In the **3D house** of Act 4 the up and down arrows walk forwards and
backwards (they grow to full size there), left and right turn, **FIRE**
opens or looks at whatever is in front of you and throws snowballs in the
garden, and the MICK button becomes **MAP**.

The version number is shown, small, in the bottom left corner of the
screen, so you can always tell which build is installed.

Tapping the middle of the picture does the same as **JUMP**, so you can tap
to carry on through the comics.

In the **level maker** your finger is the mouse: touch a piece in the row
along the bottom, then touch or drag on the level to draw with it. The
first piece is the Rubber, which rubs things out, and the yellow arrow at
the end of the row turns to the next page of pieces (one page for each
act). PLAY, SAVE, SKY, MUSIC, CLEAR and EXIT are buttons you touch. Small
arrows at the edges of the screen scroll along the level.

A Bluetooth keyboard or game controller works too (arrows or d-pad, Space
or A to jump, X to fire, Tab or L1 for The Mick, Alt or R1 for double
force, Escape or Start to pause).

## What is in this repository

| Folder | What it holds |
| --- | --- |
| `riscos/!PailsParty` | The whole RISC OS application: the game source (`c/main`), levels, comics, pictures, `!Help` |
| `android` | The Android app: a small layer that stands in for RISC OS, the touch buttons, and the build files |
| `tools` | The programs that made the levels, the sprite file and the pictures of the 3D house, and a test stand-in for RISC OS |
| `art/characters` | Jude's drawings, cut out, as the sprite builder uses them |
| `.github/workflows` | Instructions for GitHub to build the app and publish each release |

### One game, two machines

There is no second copy of the game for Android. The file
`android/app/src/main/jni/platform.c` answers the handful of RISC OS calls
the game makes (drawing, sprites, keys, mouse, time, sound, files) and then
includes `riscos/!PailsParty/c/main` exactly as the Acorn compiles it. The
levels and pictures are copied out of `riscos/!PailsParty` when the app is
built. So a change to the game, a level or a drawing reaches both versions.

### How a build happens

Every change pushed to the `main` branch makes GitHub:

1. run the Android layer as an ordinary Linux program that plays the start
   of the game by itself, to check that it draws and makes sound, and then
   lets a test robot walk right through the 3D house (every piece, both
   chests, and the fight in the garden);
2. build `PailsParty.apk`;
3. zip `riscos/!PailsParty` with its RISC OS file types;
4. publish both as a new release.

The app is signed with a key held in this repository's *secrets* (Settings,
Secrets and variables, Actions): `SIGNING_KEYSTORE_B64` and
`SIGNING_PASSWORD`. The key itself is not in the repository. If the secrets
are missing the build still works, but uses a throw-away key, and Android
will then ask for the old app to be removed before the new one installs.

### Building the Android app yourself

Open the `android` folder in Android Studio (with the NDK installed), or
run `./gradlew assembleRelease` inside it. The APK appears in
`android/app/build/outputs/apk/release`.

### Rebuilding levels and sprites

```
python3 tools/make_assets2.py 'riscos/!PailsParty' art/characters /tmp/preview
```

rebuilds the sprite file, all eighty levels, the secret level, the 3D house
and the comics (needs Python with Pillow). The walls, floors and furniture
of the house are drawn by `tools/house_assets.py`; its rooms are the text
maps in `riscos/!PailsParty/Levels/House`. There are no photographs in the
game. `tools/seeds.json` chooses which generated level is used for
each level number.
