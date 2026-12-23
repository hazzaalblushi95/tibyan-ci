#!/usr/bin/env python3
"""بوابة أوضاع القراءة — **بقراءة الحالة من الشجرة، مش بمقارنة صور**.

السبب: مقارنة بايتات لقطتين بوابة عشوائية. رن 51289897920: `reader_jump.png`
و`reader_zoom.png` طلعوا نفس الـmd5 (342528 بايت للاتنين) لأن الـharness
بيستنى سطر في logcat والتست بيكمّل قبله — فالبوابة فشلت على عيب في الأداة،
وعيب الأداة ده حجب إثبات إعدادات القراءة.

القيمة اللي هنا **مقروءة من الشجرة** (`Scaffold.backgroundColor` جوه
`integration_test/mushaf_theme_test.dart`) ومطبوعة في اللوج، فالفحص حتمي:
مفيش سباق، ومفيش `pump()`، ومفيش صورة.

الاستخدام:  python3 mujaf_state_gate.py mujaf_state.log
"""

import re
import sys

# من `lib/theme_palettes.dart` عبر `_paperOf`: p.dark ? p.bg : p.warmSurface.
WANT = {'nahari': 'F8EEDA', 'layli': '0B1512', 'anabi': '2B0D14'}

LINE = re.compile(r'MUJAF_THEME_BG mode=(\w+) px=#?([0-9A-Fa-f]{6})')


def main(argv):
    if len(argv) < 2:
        print('::error::MUJAF-STATE محتاج مسار اللوج')
        return 1
    path = argv[1]
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            text = f.read()
    except OSError as e:
        print('::error::MUJAF-STATE مش قادر يقرا اللوج %s: %s' % (path, e))
        return 1

    got = {}
    for m in LINE.finditer(text):
        got[m.group(1)] = m.group(2).upper()

    bad = 0
    for mode, want in WANT.items():
        have = got.get(mode)
        if have is None:
            # **NOT-MEASURED مش نجاح**: وضع ماطبعش قيمته يعني القياس مالوش وجود.
            print('::error::MUJAF-STATE %s NOT-MEASURED (مفيش سطر MUJAF_THEME_BG)'
                  % mode)
            bad += 1
        elif have != want:
            print('::error::MUJAF-STATE %s WRONG got=#%s want=#%s'
                  % (mode, have, want))
            bad += 1
        else:
            print('MUJAF-STATE %s ok px=#%s' % (mode, have))

    distinct = {v for v in got.values() if v}
    if len(distinct) < 3:
        print('::error::MUJAF-STATE SAME الأوضاع مش متمايزة: %s' % sorted(got.items()))
        bad += 1

    print('MUJAF-STATE %s (%d/%d)' % ('ok' if bad == 0 else 'FAILED', 3 - bad, 3))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
