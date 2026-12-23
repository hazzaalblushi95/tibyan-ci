#!/usr/bin/env python3
"""دمج مفاتيح أوضاع القراءة في ملف prefs الموجود — **مش استبداله**.

السبب المقاس (رن 51398432108): خطوة «٢١أ» كانت بتكتب ملف
`shared_prefs/FlutterSharedPreferences.xml` كامل من الأول بـ`cat >`. الملف ده
فيه `flutter.guestMode` اللي بوابة الإقلاع بتقراه (`main.dart:120`:
`guestMode || userNameSource != ''`)، فمسحه معناه إن التطبيق بيقلع على شاشة
الدخول. النتيجة اللي اتقاست: `MUJAF-WRONG layli طلع #F8EEDA` و`anabi` كمان،
ولقطتين بنفس البايتات (1089795) — يعني قِسنا شاشة **مش** المصحف.

الاستخدام:
  python3 tools/mujaf_prefs_merge.py --in /tmp/prefs-in.xml --out /tmp/prefs.xml \
      --theme 2 --accent 0
"""

import argparse
import re
import sys

HEADER = "<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n"


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='src', default='-')
    ap.add_argument('--out', dest='dst', required=True)
    ap.add_argument('--theme', required=True)
    ap.add_argument('--accent', required=True)
    a = ap.parse_args(argv[1:])

    if a.src == '-':
        raw = sys.stdin.read()
    else:
        try:
            raw = open(a.src, encoding='utf-8').read()
        except FileNotFoundError:
            raw = ''
    raw = raw.replace('\r', '')

    added_guest = False
    if '<map>' not in raw:
        raw = HEADER + '<map>\n</map>\n'

    def put_long(text, name, value):
        pat = r'<long name="flutter\.%s" value="[^"]*" />' % name
        line = '    <long name="flutter.%s" value="%s" />' % (name, value)
        if re.search(pat, text):
            return re.sub(pat, line.strip(), text)
        return text.replace('</map>', line + '\n</map>')

    raw = put_long(raw, 'themeMode', a.theme)
    raw = put_long(raw, 'accent', a.accent)
    if 'name="flutter.guestMode"' not in raw:
        raw = raw.replace(
            '</map>', '    <boolean name="flutter.guestMode" value="true" />\n</map>')
        added_guest = True

    with open(a.dst, 'w', encoding='utf-8') as f:
        f.write(raw)
    print('MUJAF-PREFS-MERGE keys=%d theme=%s accent=%s guest=%s'
          % (raw.count('<long '), a.theme, a.accent,
             'added' if added_guest else 'kept'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
