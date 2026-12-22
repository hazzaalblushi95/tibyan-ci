#!/usr/bin/env python3
"""بوابة أوضاع المصحف — تقرا لون الخلفية **من البكسل** مش من الانطباع.

الفكرة: عبدالله شاف نهاري وليلي بيطلعوا نفس الشاشة الغامقة. فالمطلوب رقم
يقول إن التلاتة **مختلفين فعلًا** على الشاشة، مش في الكود بس.

بتاخد ملفات `mujaf_<mode>.png`، وبتقرا أكتر لون متكرر في شريط فوق الصفحة
(حوالي ٥٫٥٪–٨٫٥٪ من الطول — تحت شريط الحالة وفوق الورقة)، وبتطبعه، وبعدين
بتقارن التلاتة **زوج زوج**: أي زوجين فرقهم ≤ ١٠ في أي قناة ⇒ فشل.

مفيش مكتبة خارجية: نفس قارئ PNG اللي في `reader_shot_gate.py`.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reader_shot_gate import read_png  # noqa: E402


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


def main(argv):
    if len(argv) < 3 or len(argv) % 2 != 1:
        print('::error::MUJAF-GATE usage: mujaf_mode_gate.py <mode> <png> ...')
        return 2
    pairs = [(argv[i], argv[i + 1]) for i in range(1, len(argv), 2)]
    colours = {}
    for mode, path in pairs:
        if not os.path.exists(path):
            print('::error::MUJAF-SHOT %s مفقودة (%s)' % (mode, path))
            return 1
        c = bg_colour(path)
        if c is None:
            print('::error::MUJAF-BG %s مقدرتش أقرا لون' % mode)
            return 1
        colours[mode] = c
        print('MUJAF_BG mode=%s px=#%02X%02X%02X' % (mode, c[0], c[1], c[2]))

    modes = [m for m, _ in pairs]
    bad = []
    for i in range(len(modes)):
        for j in range(i + 1, len(modes)):
            a, b = modes[i], modes[j]
            d = dist(colours[a], colours[b])
            print('MUJAF_PAIR %s/%s diff=%d' % (a, b, d))
            if d <= 10:
                bad.append((a, b, d))
    if bad:
        for a, b, d in bad:
            print('::error::MUJAF-SAME %s و%s نفس لون الخلفية (فرق=%d) — '
                  'الاختيار مش باين على الشاشة' % (a, b, d))
        return 1
    print('MUJAF_OK %s — التلاتة مختلفين على البكسل' % ' · '.join(
        '%s=#%02X%02X%02X' % (m, colours[m][0], colours[m][1], colours[m][2])
        for m in modes))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
