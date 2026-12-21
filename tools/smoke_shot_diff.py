#!/usr/bin/env python3
"""بوابة تكرار اللقطات: لقطتين المفروض تختلفوا وطلعوا نفس البايتات ⇒ فشل.

السبب: في رن 50734527428 ثلاث لقطات شاشات مختلفة طلعت **نفس الملف** بالظبط
(`shot-32-page42` = `shot-28-more` = `shot-29-about` = md5 3485d1c9…،
و`shot-40-home-grid` = `shot-41-wird` = md5 056eaf71…). ده معناه إن اللقطة
اتاخدت قبل ما الشاشة تتغيّر — الـtap مش واصل أو الانتظار مش كفاية — أو إن
التطبيق واقف على شاشة واحدة. البوابة القديمة (`GATE_UNIQUE` جوه خطوة الـsmoke)
عدّت لأنها كانت بتقارن ٨ لقطات بس مش الـ١٩.

الاستثناء الوحيد المسموح: `shot-qibla-1` و`shot-qibla-2` — الاتنين **مقصود**
إنهم نفس الشاشة (إثبات الثبات).
"""
import hashlib
import os
import sys

ALLOWED = {
    frozenset(('shot-qibla-1.png', 'shot-qibla-2.png')),
}


def md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    dirs = sys.argv[1:] or ['.']
    files = []
    for d in dirs:
        if os.path.isdir(d):
            for n in sorted(os.listdir(d)):
                if n.startswith('shot-') and n.endswith('.png'):
                    files.append(os.path.join(d, n))
        elif os.path.isfile(d):
            files.append(d)
    if not files:
        print('::error::مفيش لقطات للفحص (0 ملف) — البوابة ماتشغلتش')
        return 1
    empty = [f for f in files if os.path.getsize(f) == 0]
    if empty:
        for f in empty:
            print('::error::لقطة صفر بايت: %s' % os.path.basename(f))
        return 1
    groups = {}
    for f in files:
        groups.setdefault(md5(f), []).append(os.path.basename(f))
    bad = 0
    for h, names in sorted(groups.items()):
        if len(names) < 2:
            continue
        print('SMOKE-DUP-GROUP md5=%s %s' % (h[:12], ' '.join(sorted(names))))
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                pair = frozenset((names[i], names[j]))
                if pair in ALLOWED:
                    print('SMOKE-DUP-ALLOWED %s == %s (مقصود)' % tuple(sorted(pair)))
                    continue
                print('::error::لقطتين المفروض يختلفوا وطلعوا نفس البايتات: '
                      '%s == %s (md5=%s)' % (names[i], names[j], h[:12]))
                bad += 1
    uniq = len(groups)
    print('SMOKE-DUP files=%d unique=%d duplicates=%d'
          % (len(files), uniq, bad))
    if bad:
        return 1
    print('SMOKE-DUP OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
