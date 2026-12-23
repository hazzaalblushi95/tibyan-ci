#!/usr/bin/env python3
"""SHOT-DISTINCT: أي لقطتين المفروض يختلفوا ومعهوم نفس الـmd5 = فشل.

SHOT-PRECHECK بيسأل «الصورة موجودة وحجمها معقول؟». ده بيسأل «الصورة بتقول
حاجة؟». رن 51411428843 عدّى الـprecheck بـ present=12 bad=0 وفيه:
  · التلاتة بتوع appearance_mode نفس الـmd5 (57725b7d…) — شريط إشعارات.
  · الخمسة بتوع القارئ أربعة منهم نفس الـmd5 (ee18db2a…) — إطار واحد.

المجموعات هي **الادعاء**: جوانا المجموعة كل لقطة لازم تختلف عن كل لقطة تانية.
بين المجموعات مش ادعاء.
"""

import argparse
import itertools
import os
import sys


def load(path):
    out = {}
    with open(path, encoding='utf-8') as fh:
        for line in fh:
            parts = line.split(None, 1)
            if len(parts) != 2:
                continue
            h, p = parts[0].strip(), parts[1].strip()
            out[os.path.basename(p)] = h
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--md5', required=True)
    ap.add_argument('--group', action='append', default=[])
    a = ap.parse_args(argv[1:])

    table = load(a.md5)
    bad = 0
    for spec in a.group:
        if '=' not in spec:
            print('::error::SHOT-DISTINCT مجموعة غلط: %s' % spec)
            bad += 1
            continue
        name, files = spec.split('=', 1)
        files = [f.strip() for f in files.split(',') if f.strip()]
        missing = [f for f in files if f not in table]
        if missing:
            print('::error::SHOT-DISTINCT %s — لقطات مفقودة: %s'
                  % (name, ', '.join(missing)))
            bad += 1
            continue
        for x, y in itertools.combinations(files, 2):
            same = table[x] == table[y]
            print('SHOT-DISTINCT %s %s vs %s md5=%s %s'
                  % (name, x, y, table[x][:12], 'SAME' if same else 'ok'))
            if same:
                print('::error::SHOT-DISTINCT %s — %s و%s نفس الصورة (md5=%s): '
                      'اللقطة اتقبضت في وقت واحد أو من شاشة واحدة'
                      % (name, x, y, table[x]))
                bad += 1
    print('SHOT-DISTINCT groups=%d bad=%d' % (len(a.group), bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
