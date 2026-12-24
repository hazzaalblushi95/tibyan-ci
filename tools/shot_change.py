#!/usr/bin/env python3
"""بوابة «الشاشة اتغيّرت» — تقارن لقطتين بالبكسل وترفض لو الفرق ضئيل.

**السبب (رن ٥١٥٦٩٦٩٢١٨٤):** الـjob طلع أخضر وفيه `shot-01b-signin.png` و
`shot-01c-google.png` **الاتنين شاشة «نظام ألوان النصوص»** مش شاشة الدخول.
اللقطة اتعملت، والفحص ماحصلش. `md5` مش كفاية: الساعة في شريط الحالة بتغيّر
بايت واحد فبيبان «اتغيّرت».

فالمقياس هنا نسبة البكسلات المختلفة فعلًا. ساعة بتغيّر ~٠٫٠٥٪ من الصورة،
وشاشة جديدة بتغيّر أكتر من ١٪ بكتير. الافتراضي ٠٫٤٪.

الاستخدام:
    shot_change.py before.png after.png [--min 0.004]
المخرج: `SHOT-CHANGE <before> vs <after> diff=0.0123` وrc=1 لو الفرق أقل من الحد.
مفيش مكتبة خارجية: نفس قارئ PNG اللي في `reader_shot_gate.py`.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reader_shot_gate import read_png  # noqa: E402


def ratio(a_path, b_path):
    wa, ha, ca, pa = read_png(a_path)
    wb, hb, cb, pb = read_png(b_path)
    if (wa, ha) != (wb, hb):
        # مقاسين مختلفين = شاشتين مختلفتين قطعًا (مش قياس فرق).
        return 1.0, wa * ha
    step = 3  # كل تالت بكسل في العرض وكل تالت صف — كفاية ودقيق
    diff = 0
    total = 0
    for y in range(0, ha, step):
        rowa = y * wa * ca
        rowb = y * wb * cb
        for x in range(0, wa, step):
            ia = rowa + x * ca
            ib = rowb + x * cb
            total += 1
            if (abs(pa[ia] - pb[ib]) > 8
                    or abs(pa[ia + 1] - pb[ib + 1]) > 8
                    or abs(pa[ia + 2] - pb[ib + 2]) > 8):
                diff += 1
    if total == 0:
        return 0.0, 0
    return diff / float(total), total


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    mn = 0.004
    for a in argv[1:]:
        if a.startswith('--min='):
            mn = float(a.split('=', 1)[1])
        elif a == '--min':
            i = argv.index(a)
            mn = float(argv[i + 1])
            args = [x for x in args if x != argv[i + 1]]
    if len(args) != 2:
        print('::error::SHOT-CHANGE usage: shot_change.py before.png after.png [--min 0.004]')
        return 2
    a, b = args
    for p in (a, b):
        if not os.path.exists(p):
            print('::error::NOT-MEASURED SHOT-CHANGE %s مفقودة (%s)' % (os.path.basename(p), p))
            return 1
        if os.path.getsize(p) < 1000:
            print('::error::NOT-MEASURED SHOT-CHANGE %s صغيرة (%d بايت)'
                  % (os.path.basename(p), os.path.getsize(p)))
            return 1
    d, total = ratio(a, b)
    print('SHOT-CHANGE %s vs %s diff=%.4f samples=%d min=%.4f'
          % (os.path.basename(a), os.path.basename(b), d, total, mn))
    if d < mn:
        print('::error::SHOT-NOCHANGE %s — الشاشة ماغيّرتش عن %s (diff=%.4f < %.4f)'
              % (os.path.basename(b), os.path.basename(a), d, mn))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
