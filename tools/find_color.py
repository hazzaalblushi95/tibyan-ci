#!/usr/bin/env python3
"""يلاقي بلاطة/زرار في لقطة بلونه من الكود ويطبع مركزه بالبكسل.

**ليه:** مدخل «الورد» بلاطة في `_QuickDoorsRow` (`lib/screens/home_screen.dart:2439-2445`)
خلفيتها `Color(0xFFE4F1EA)`. الإحداثي اللي بيتحسب بالتخمين داس في الفراغ
(رن ٥١٥٦٩٦٩٢١٨٤: `WIRD FLAKY-PASS` على دوسة في مسافة بين صفين). فبدل ما
نخمّن، بنقرا اللون اللي في الكود من الصورة نفسها.

الاستخدام:
    find_color.py shot.png E4F1EA [--tol 6] [--min-px 400]
المخرج (آخر سطر): `X Y` — أو سطر `::error::` وrc=1 لو اللون مش موجود.
مفيش مكتبة خارجية: نفس قارئ PNG اللي في `reader_shot_gate.py`.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reader_shot_gate import read_png  # noqa: E402


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    tol = 6
    min_px = 400
    i = 1
    while i < len(argv):
        if argv[i] == '--tol':
            tol = int(argv[i + 1]); args = [a for a in args if a != argv[i + 1]]; i += 2; continue
        if argv[i] == '--min-px':
            min_px = int(argv[i + 1]); args = [a for a in args if a != argv[i + 1]]; i += 2; continue
        i += 1
    if len(args) != 2:
        print('::error::FIND-COLOR usage: find_color.py shot.png RRGGBB [--tol 6] [--min-px 400]')
        return 2
    path, hexs = args
    if not os.path.exists(path):
        print('::error::FIND-COLOR الصورة مش موجودة: %s' % path)
        return 1
    hexs = hexs.strip().lstrip('#')
    tr, tg, tb = int(hexs[0:2], 16), int(hexs[2:4], 16), int(hexs[4:6], 16)

    w, h, ch, px = read_png(path)
    xs = []
    ys = []
    step = 2
    for y in range(0, h, step):
        row = y * w * ch
        for x in range(0, w, step):
            i2 = row + x * ch
            if (abs(px[i2] - tr) <= tol and abs(px[i2 + 1] - tg) <= tol
                    and abs(px[i2 + 2] - tb) <= tol):
                xs.append(x)
                ys.append(y)
    n = len(xs)
    print('FIND-COLOR #%s in %s hits=%d size=%dx%d tol=%d'
          % (hexs.upper(), os.path.basename(path), n, w, h, tol))
    if n < min_px:
        print('::error::FIND-COLOR اللون #%s مش موجود بما يكفي (%d < %d بكسل) — '
              'البلاطة مش ظاهرة في اللقطة' % (hexs.upper(), n, min_px))
        return 1
    xs.sort()
    ys.sort()
    cx = xs[n // 2]
    cy = ys[n // 2]
    print('FIND-COLOR bbox x=%d..%d y=%d..%d' % (xs[0], xs[-1], ys[0], ys[-1]))
    print('%d %d' % (cx, cy))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
