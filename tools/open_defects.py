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

import datetime
import os
import sys

# **`owner` و`openedAt` إجباريين** (قرار الأب ٢٤/١٢ ٠٠:٢٧): «معروف» مش
# «مقبول». بند بلا مالك وبلا تاريخ = طريقة لقبول عطل للأبد.
FIELDS = ('test', 'severity', 'close', 'age', 'deferred-by', 'owner',
          'openedAt', 'deferredUntil')
# **ميعاد لكل بند، مش تاريخ واحد مشترك** (قرار الأب ٢٤/١٢ ٠٠:٢٨): الـ١٩
# كلهم `openedAt` واحد ⇒ بـ١٤ يوم كانوا هيبقوا STALE في **يوم واحد**، ودفعة
# تحذيرات مرة واحدة أسهل في التجاهل من تحذير بيظهر واحد واحد.
STALE_DAYS = 14
DUE_SOON_DAYS = 3
# **«مش في إيدنا» ≠ «في إيدنا ومستني قرار»** (قرار الأب ٢٤/١٢ ٠٠:٢٩):
# `plugin-mock` مستني حاجة برّه؛ `obsolete-tool` عارض ميت وقراره عندنا.
EXTERNAL_BLOCKERS = {'plugin-mock'}
# `OPEN_DEFECTS_TODAY=YYYY-MM-DD` للاختبار؛ وإلا تاريخ اليوم الحقيقي.
TODAY = os.environ.get('OPEN_DEFECTS_TODAY')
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
        # **العمر بيتحسب من `openedAt` مش من عدّاد مكتوب بإيد.** `age: 1`
        # المكتوب مش بيزيد لوحده — يعني بعد شهرين هيقول ١ برضه، و`STALE`
        # عمره ما هيظهر. العدّاد المكتوب بإيد بيكدب؛ التاريخ بيتقاس.
        o = (d.get('openedAt') or '').strip()
        try:
            opened = datetime.date.fromisoformat(o)
        except ValueError:
            if o:
                errors.append('العيب المفتوح «%s»: openedAt مش تاريخ ISO (%s)' % (key, o))
            continue
        today = (datetime.date.fromisoformat(TODAY) if TODAY
                 else datetime.date.today())
        real = (today - opened).days
        d['_age_days'] = real
        # **الحكم على الميعاد الفردي** (`deferredUntil`)، والتأخر بعده = STALE.
        du = (d.get('deferredUntil') or '').strip()
        try:
            due = datetime.date.fromisoformat(du)
        except ValueError:
            if du:
                errors.append('العيب المفتوح «%s»: deferredUntil مش تاريخ ISO (%s)' % (key, du))
            due = None
        # **`STALE` تقيس التأخير، و`BLOCKED` تقيس الانتظار** (قرار الأب
        # ٢٤/١٢ ٠٠:٢٨): بند مستني حاجة برّه (`blockedBy`) مش متأخر — خلطهم
        # بيخلّي التحذير يقول «حد اتأخر» وهو مستني، ويشوّش على اللي بيتحرك.
        d['_blocked'] = bool((d.get('blockedBy') or '').strip())
        if due is not None:
            d['_days_left'] = (due - today).days
        else:
            d['_days_left'] = None
        if d['_blocked']:
            d['_stale'] = False
            d['_due_soon'] = False
        elif d['_days_left'] is not None:
            d['_stale'] = d['_days_left'] < 0
            d['_due_soon'] = 0 <= d['_days_left'] <= DUE_SOON_DAYS
        else:
            d['_stale'] = real > STALE_DAYS
            d['_due_soon'] = False
        written = (d.get('age') or '').strip()
        if written.isdigit() and int(written) != real:
            # **تحذير مش خطأ**: العدّاد المكتوب بإيد بيكدب، والحقيقة هي
            # `openedAt`. لو خلّيناه خطأ، البوابة تحمرّ تاني يوم على ١٩ بند
            # من غير إن حد عمل حاجة — واللي بيحمرّ على طول بيتبطّل.
            stats.setdefault('age_lies', []).append(
                '%s (مكتوب %s · الحقيقي %d)' % (key, written, real))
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
        age_days = d.get('_age_days')
        left = d.get('_days_left')
        if d.get('_blocked'):
            kind = ('external' if d.get('blockedBy') in EXTERNAL_BLOCKERS
                    else 'ours')
            state = ' BLOCKED-%s (%dd waiting · %s)' % (
                kind.upper(), age_days or 0, d.get('blockedBy'))
        elif d.get('_stale'):
            state = ' STALE (%dd late)' % abs(left) if left is not None else ' STALE'
        elif d.get('_due_soon'):
            state = ' DUE in %dd' % left
        elif left is not None:
            state = ' due in %dd' % left
        else:
            state = ''
        print('     owner: %s · openedAt: %s · age: %s · deferredUntil: %s%s'
              % (d.get('owner', '?'), d.get('openedAt', '?'),
                 ('%dd' % age_days) if age_days is not None else '?',
                 d.get('deferredUntil', '?'), state))
        print('     deferred-by: %s' % d.get('deferred-by', '?'))
    for w in stats.get('age_lies', []):
        print('::warning::OPEN-DEFECTS-AGE-LIES %s — العدّاد المكتوب بإيد بيكدب؛ '
              'العمر الحقيقي من openedAt' % w)
    for e in errors:
        print('::error::OPEN-DEFECTS %s' % e)
    if stats['test_lines'] == 0:
        print('::error::OPEN-DEFECTS read 0 of %d lines · pattern %s · file %s '
              '— النمط ماطابقش ولا سطر (مش «الملف فاضي»)'
              % (stats['lines'], TEST_LINE, path))
        return 1
    stale_n = sum(1 for d in defects.values() if d.get('_stale'))
    soon_n = sum(1 for d in defects.values() if d.get('_due_soon'))
    blocked_n = sum(1 for d in defects.values() if d.get('_blocked'))
    ext_n = sum(1 for d in defects.values()
                if d.get('blockedBy') in EXTERNAL_BLOCKERS)
    ours_n = sum(1 for d in defects.values()
                 if d.get('_blocked') and d.get('blockedBy') not in EXTERNAL_BLOCKERS)
    from collections import Counter
    brk = ','.join('%s:%d' % kv for kv in
                   sorted(Counter(d.get('blockedBy') for d in defects.values()
                                  if d.get('_blocked')).items())) or '-'
    print('OPEN-DEFECTS-SUMMARY defects=%d stale=%d blocked_external=%d '
          'blocked_ours=%d blocked_breakdown=%s due_within_%dd=%d owners=%s'
          % (len(defects), stale_n, ext_n, ours_n, brk, DUE_SOON_DAYS, soon_n,
             ','.join(sorted({d.get('owner', '?') for d in defects.values()}))))
    if errors and '--check' in flags:
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
