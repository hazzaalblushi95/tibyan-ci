#!/usr/bin/env python3
"""**القارئ الوحيد** لـ`test/open-defects.txt`.

السبب: أربع كسور في يوم واحد لنفس السبب — الملف كان له أربع مالكين، وكل
مستهلك عنده نسخته من الـ`awk`. تغيير صيغة واحد كسر تلاتة.

الاستخدام:
  python3 tools/open_defects.py test/open-defects.txt            # ملخص
  python3 tools/open_defects.py test/open-defects.txt --files    # مسار لكل سطر
  python3 tools/open_defects.py test/open-defects.txt --keys     # مفتاح كامل لكل سطر
  python3 tools/open_defects.py test/open-defects.txt --check    # يفشل لو بند ناقصه حقل

**والرسالة بتسمّي اللي فشل**: `read 0 of N lines · pattern /^test: / · file …`
— مش «الملف فاضي» لما السبب يكون إن النمط ماطابقش.
"""

import sys

FIELDS = ('test', 'severity', 'close', 'age', 'deferred-by')
TEST_LINE = '^test: '


def read_open_defects(path):
    """-> (defects dict key->fields, errors list, stats dict)."""
    defects, errors, stats = {}, [], {'lines': 0, 'test_lines': 0}
    try:
        with open(path, encoding='utf-8') as f:
            raw = f.read().splitlines()
    except OSError as e:
        return {}, ['مش قادر أقرا %s: %s' % (path, e)], {'lines': 0, 'test_lines': 0}

    cur = None
    for line in raw:
        s = line.strip()
        if not s:
            continue
        stats['lines'] += 1
        if s.startswith('#'):
            continue
        if s == '[defect]':
            cur = {}
            continue
        if ':' not in s:
            errors.append('سطر مش مفهوم: %s' % s)
            continue
        k, v = s.split(':', 1)
        k, v = k.strip(), v.strip()
        if k == 'test':
            if not v:
                errors.append('بند بلا اسم تست')
                continue
            stats['test_lines'] += 1
            cur = {'test': v}
            defects[v] = cur
        elif cur is None:
            errors.append('حقل %s قبل أي بند' % k)
        else:
            cur[k] = v

    for key, d in defects.items():
        for f in FIELDS:
            if not d.get(f):
                errors.append('العيب المفتوح «%s» ناقصه %s' % (key, f))
    return defects, errors, stats


def main(argv):
    if len(argv) < 2:
        print('::error::open_defects محتاج مسار الملف')
        return 1
    path = argv[1]
    flags = set(argv[2:])
    defects, errors, stats = read_open_defects(path)

    if '--files' in flags:
        for key in sorted(defects):
            print(key.split(' :: ')[0])
        return 0
    if '--keys' in flags:
        for key in sorted(defects):
            print(key)
        return 0

    print('OPEN-DEFECTS read %d of %d lines · pattern %s · file %s'
          % (stats['test_lines'], stats['lines'], TEST_LINE, path))
    for key in sorted(defects):
        d = defects[key]
        print('  [%s] %s' % (d.get('severity', '?'), key))
        print('     close: %s' % d.get('close', '?'))
        print('     age: %s runs · deferred-by: %s'
              % (d.get('age', '?'), d.get('deferred-by', '?')))
    for e in errors:
        print('::error::OPEN-DEFECTS %s' % e)
    if stats['test_lines'] == 0:
        print('::error::OPEN-DEFECTS read 0 of %d lines · pattern %s · file %s '
              '— النمط ماطابقش ولا سطر (مش «الملف فاضي»)'
              % (stats['lines'], TEST_LINE, path))
        return 1
    if errors and '--check' in flags:
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
