#!/usr/bin/env python3
"""بوابة أوضاع المصحف — تقرا لون الخلفية **من البكسل** وتقارنه باللون المقصود.

«مختلفين عن بعض» مش كفاية: `cmp` بيقول إن حاجة اتغيرت، مش إن الثيم صح.
فالفحص هنا تلات حاجات:

  ١) **اللون المقصود**: خلفية القراءة المفروض تكون `warmSurface` في النهاري
     و`bg` في الليلي/العنابي، والقيم من `lib/theme_palettes.dart`:
        نهاري (teal-light)  ⇒ #F8EEDA
        ليلي  (teal-dark)   ⇒ #0B1512
        عنابي (maroon-dark) ⇒ #2B0D14
     أي وضع بعيد عن المقصود أكتر من TOL ⇒ فشل باسمه.
  ٢) **التلاتة مختلفين** زوج زوج — لو وضعين متطابقين الاختيار مش باين.
  ٣) **قياس حقيقي**: لقطة ناقصة أو لون مش مقروء ⇒ NOT-MEASURED، مش صفر.

مفيش مكتبة خارجية: نفس قارئ PNG اللي في `reader_shot_gate.py`.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reader_shot_gate import read_png  # noqa: E402

# **سماحية الرندر**: لون الشاشة بعد التصوير ممكن يختلف درجة أو اتنين عن قيمة
# الثيم (بروفايل المحاكي). ١٨ بتغطي ده وبتفضل تفصل بين التلاتة (أقل فرق
# بينهم أكبر من ١٠٠ في قناة واحدة على الأقل).
TOL = 18


def bg_colour(path):
    """أكتر لون متكرر في الشريط اللي فوق الورقة (خلفية الشاشة)."""
    w, h, ch, px = read_png(path)
    y0, y1 = int(h * 0.055), int(h * 0.085)
    counts = {}
    for y in range(y0, y1, 2):
        row = y * w * ch
        for x in range(0, w, 4):
            i = row + x * ch
            c = (px[i], px[i + 1], px[i + 2])
            counts[c] = counts.get(c, 0) + 1
    if not counts:
        return None
    return max(counts.items(), key=lambda kv: kv[1])[0]


def dist(a, b):
    return max(abs(a[i] - b[i]) for i in range(3))


def hex2rgb(s):
    s = s.strip().lstrip('#')
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def main(argv):
    # nahari x.png F8EEDA layli y.png 0B1512 anabi z.png 2B0D14
    if len(argv) < 7 or (len(argv) - 1) % 3 != 0:
        print('::error::MUJAF-GATE usage: <mode> <png> <RRGGBB> ...')
        return 2
    triples = [(argv[i], argv[i + 1], argv[i + 2])
               for i in range(1, len(argv), 3)]

    got = {}
    bad = []
    for mode, path, want_hex in triples:
        want = hex2rgb(want_hex)
        if not os.path.exists(path):
            print('::error::NOT-MEASURED MUJAF-SHOT %s مفقودة (%s)' % (mode, path))
            return 1
        c = bg_colour(path)
        if c is None:
            print('::error::NOT-MEASURED MUJAF-BG %s — مقدرتش أقرا لون' % mode)
            return 1
        got[mode] = c
        d = dist(c, want)
        print('MUJAF_BG mode=%s px=#%02X%02X%02X want=#%02X%02X%02X diff=%d'
              % (mode, c[0], c[1], c[2], want[0], want[1], want[2], d))
        if d > TOL:
            bad.append((mode, c, want, d))

    modes = [t[0] for t in triples]
    same = []
    for i in range(len(modes)):
        for j in range(i + 1, len(modes)):
            a, b = modes[i], modes[j]
            d = dist(got[a], got[b])
            print('MUJAF_PAIR %s/%s diff=%d' % (a, b, d))
            if d <= 10:
                same.append((a, b, d))

    for mode, c, want, d in bad:
        print('::error::MUJAF-WRONG %s طلع #%02X%02X%02X والمقصود #%02X%02X%02X '
              '(فرق %d > %d) — الثيم مش بيتنفّذ صح'
              % (mode, c[0], c[1], c[2], want[0], want[1], want[2], d, TOL))
    for a, b, d in same:
        print('::error::MUJAF-SAME %s و%s نفس لون الخلفية (فرق=%d) — '
              'الاختيار مش باين على الشاشة' % (a, b, d))
    if bad or same:
        return 1

    print('MUJAF_OK %s — كل وضع بلونه المقصود والتلاتة مختلفين'
          % ' · '.join('%s=#%02X%02X%02X' % (m, got[m][0], got[m][1], got[m][2])
                       for m in modes))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
