import zipfile, struct, time, os, sys
root, out = sys.argv[1], sys.argv[2]
TYPES = {"!Run": 0xFEB, "!Boot": 0xFEB, "Build": 0xFEB, "Sprites": 0xFF9, "!Sprites": 0xFF9, "Makefile": 0xFE1, "LevelDone": 0xFB1}
now = time.time()
cs = int((now + 2208988800) * 100)                 # centiseconds since 1900
lt = time.localtime(now)[:6]
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for d, dirs, files in sorted(os.walk(root)):
        dirs.sort()
        for f in sorted(files):
            full = os.path.join(d, f)
            arc = os.path.relpath(full, os.path.dirname(root)).replace(os.sep, "/")
            ftype = TYPES.get(f, 0xFFF)
            load = 0xFFF00000 | (ftype << 8) | ((cs >> 32) & 0xFF)
            zi = zipfile.ZipInfo(arc, lt)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.create_system = 13                    # Acorn RISC OS
            zi.extra = struct.pack("<HH4sIIII", 0x4341, 20, b"ARC0", load, cs & 0xFFFFFFFF, 0x13, 0)
            z.writestr(zi, open(full, "rb").read())
            print("%-28s type &%03X" % (arc, ftype))
