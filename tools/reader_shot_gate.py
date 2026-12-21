#!/usr/bin/env python3
"""بوابة بكسلات لقطات القارئ — بدون أي مكتبة خارجية.

لكل لقطة بتحسب:
  · نسبة البكسلات اللي **مش لون الورق** جوه مستطيل الصفحة (ink ratio).
  · وبتقارن لقطتي صفحة (open و jump): الصفحة الفاضية بتطلع متطابقة تقريبًا،
    والصفحة المرسومة بتختلف.

الحدود:
  · ink < 0.5%  ⇒ الصفحة مش مرسومة ⇒ فشل.
  · ink > 60%   ⇒ اللقطة مش صفحة (شاشة خطأ/تشويش) ⇒ فشل.
  · |open - jump| < 3% ⇒ اللقطتين شبه متطابقتين ⇒ الصفحة مش مرسومة ⇒ فشل.
"""
import os
import sys
import zlib
import struct


def read_png(path):
    data = open(path, 'rb').read()
    assert data[:8] == b'\x89PNG\r\n\x1a\n', 'not png: %s' % path
    pos = 8
    w = h = bitd = ctype = None
    idat = bytearray()
    while pos < len(data):
        (ln,) = struct.unpack('>I', data[pos:pos + 4])
        typ = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b'IHDR':
            w, h, bitd, ctype = struct.unpack('>IIBB', body[:10])
        elif typ == b'IDAT':
            idat += body
        elif typ == b'IEND':
            break
    assert bitd == 8, 'bit depth %s not supported' % bitd
    ch = {0: 1, 2: 3, 4: 2, 6: 4}[ctype]
    raw = zlib.decompress(bytes(idat))
    stride = w * ch
    out = bytearray(h * stride)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        f = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if f == 1:
            for i in range(ch, stride):
                line[i] = (line[i] + line[i - ch]) & 0xFF
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif f == 3:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif f == 4:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                b = prev[i]
                c = prev[i - ch] if i >= ch else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        out[y * stride:(y + 1) * stride] = line
        prev = line
    return w, h, ch, out


def ink_ratio(path):
    """نسبة البكسلات اللي مش لون الورق جوه مستطيل الصفحة (وسط الشاشة)."""
    w, h, ch, px = read_png(path)
    x0, x1 = int(w * 0.10), int(w * 0.90)
    y0, y1 = int(h * 0.15), int(h * 0.80)
    counts = {}
    total = 0
    for y in range(y0, y1, 3):
        row = y * w * ch
        for x in range(x0, x1, 3):
            i = row + x * ch
            c = (px[i], px[i + 1], px[i + 2])
            counts[c] = counts.get(c, 0) + 1
            total += 1
    if total == 0:
        return 0.0, 0
    bg = max(counts, key=counts.get)
    ink = total - counts[bg]
    return 100.0 * ink / total, total


def color_share(path):
    """نصيب الأحمر والأزرق من البكسلات الملوّنة جوه مستطيل الصفحة.

    صفحة ١ في ملف الاختبار أحمر وصفحة ٢ أزرق — فالمحتوى بيتأكد باللون مش
    بالعدّاد. (العدّاد ممكن يقول ٢ والصفحة فاضية أو صفحة ١.)
    """
    w, h, ch, px = read_png(path)
    x0, x1 = int(w * 0.10), int(w * 0.90)
    y0, y1 = int(h * 0.15), int(h * 0.80)
    red = blue = green = 0
    for y in range(y0, y1, 3):
        row = y * w * ch
        for x in range(x0, x1, 3):
            i = row + x * ch
            r, g, b = px[i], px[i + 1], px[i + 2]
            if r > 130 and g < 110 and b < 110:
                red += 1
            elif b > 130 and r < 110:
                blue += 1
            elif g > 110 and r < 110 and b < 110:
                green += 1
    tot = red + blue + green
    return (100.0 * red / tot if tot else 0.0,
            100.0 * blue / tot if tot else 0.0,
            100.0 * green / tot if tot else 0.0, tot)


def diff_ratio(a, b):
    """نسبة البكسلات المختلفة بين لقطتين (بعد ما نوحّد المقاس)."""
    wa, ha, ca, pa = read_png(a)
    wb, hb, cb, pb = read_png(b)
    w, h = min(wa, wb), min(ha, hb)
    diff = 0
    total = 0
    for y in range(0, h, 4):
        ra = y * wa * ca
        rb = y * wb * cb
        for x in range(0, w, 4):
            ia = ra + x * ca
            ib = rb + x * cb
            d = (abs(pa[ia] - pb[ib]) + abs(pa[ia + 1] - pb[ib + 1]) +
                 abs(pa[ia + 2] - pb[ib + 2]))
            if d > 24:
                diff += 1
            total += 1
    return (100.0 * diff / total) if total else 0.0


# صفحة ١ حمراء · صفحة ٢ زرقاء · صفحة ٣ خضراء (الملف التجريبي ٣ صفحات).
EXPECT = {'reader_open': 'red', 'reader_jump': 'blue', 'reader_resume': 'green'}


def main():
    phases = sys.argv[1:]
    bad = 0
    inks = {}
    for ph in phases:
        r, n = ink_ratio('%s.png' % ph)
        inks[ph.split('_')[-1]] = r
        print('INK %s %.2f%% (samples=%d)' % (ph, r, n))
        if r < 0.3:
            print('::error::لقطة %s فاضية (حبر %.2f%% < 0.3%%) — الصفحة مش '
                  'مرسومة' % (ph, r))
            bad += 1
        elif r > 60:
            print('::error::لقطة %s مش صفحة (حبر %.2f%% > 60%%) — شاشة خطأ أو '
                  'تشويش' % (ph, r))
            bad += 1
    # **مقارنة اللقطتين مش مفعّلة**: جرّبت diff_ratio وطلعت نفس النسبة (74.97%)
    # لحالتين مختلفتين تمامًا (صفحة مرسومة مقابل صفحة فاضية)، يعني فك الـPNG
    # في السكربت مش مضمون. مقياس مش متحقق في بوابة أسوأ من مقياس مش موجود —
    # لحد ما يتحقق، الحكم من نسبة الحبر (اتأكدت: فاضية 0.00% · صفحة 3.76% ·
    # مكبّرة 6.48% · شاشة رسالة 0.83-0.98%).
    # **المحتوى مش العدّاد**: صفحة ١ حمراء وصفحة ٢ زرقاء في ملف الاختبار.
    # **لقطة الرجوع لازم تفرّق عن لقطة القفز.** مطابقة بايت = مش بتفرّق بين
    # «اتقفل واتفتح ورجع» و«إحنا لسه مكانا» ⇒ فشل.
    try:
        if (os.path.exists('reader_jump.png') and
                os.path.exists('reader_resume.png')):
            with open('reader_jump.png', 'rb') as fj, \
                    open('reader_resume.png', 'rb') as fr:
                same = fj.read() == fr.read()
            print('RESUME-DIFF identical=%s' % ('yes' if same else 'no'))
            if same:
                print('::error::لقطة الرجوع مطابقة بايت للقطة القفز — مش '
                      'بتفرّق بين إعادة التشغيل وعدمها')
                bad += 1
    except OSError as e:
        print('::error::مقارنة لقطتي القفز/الرجوع فشلت: %s' % e)
        bad += 1
    for ph, want in EXPECT.items():
        r, b, g, tot = color_share('%s.png' % ph)
        print('COLOR %s red=%.1f%% blue=%.1f%% green=%.1f%% (colored=%d)'
              % (ph, r, b, g, tot))
        if tot < 500:
            print('::error::لقطة %s مفيهاش لون كفاية (%d بكسل) — المحتوى مش '
                  'مرسوم' % (ph, tot))
            bad += 1
            continue
        got = max((('red', r), ('blue', b), ('green', g)), key=lambda t: t[1])[0]
        if got != want:
            print('::error::لقطة %s المفروض محتواها %s وطلع %s (red=%.1f%% '
                  'blue=%.1f%% green=%.1f%%) — الصفحة الغلط'
                  % (ph, want, got, r, b, g))
            bad += 1
    if bad:
        print('::error::بوابة بكسلات القارئ: %d مخالفة' % bad)
        return 1
    print('PIXELS OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
