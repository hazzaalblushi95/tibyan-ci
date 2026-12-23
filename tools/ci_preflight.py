#!/usr/bin/env python3
"""Preflight: كل مسار الـCI بيقراه — موجود قبل ما الرن يبدأ.

السبب: النهاردة اتغيّر اسم `test/known-failures.txt` لـ`test/open-defects.txt`
ونُسيت خطوة في الـCI، فطاحت `exit 2` بعد ٤ دقايق وكل اللي بعدها بقى cascade.
`grep` قبل إعادة التسمية عادة وبتتنسى؛ الخطوة دي بتحوّلها بوابة.

الطريقة: بنقرا الـworkflows نفسها، وبنطلّع كل توكن شكله `test/...` أو
`tools/...` أو `docs/...` أو `assets/...`، وبنفشل لو واحد مش موجود.
القايمة بتتطبع كاملة — عشان تتشاف، مش تتخمّن.

الاستخدام:
  python3 tools/ci_preflight.py --workflows ../.github/workflows --root . --repo ..

`--root` = شجرة التطبيق (src)، `--repo` = ريبو الـCI.
"""

import argparse
import glob
import os
import re
import sys

# **نطاق مقصود**: test/ وtools/ بس. مسارات assets/ بتيجي من الطبقات (مش في
# الشجرة قبل setup-assets)، وتوكن زي test/qiraat_ بادئة نمط مش مسار —
# الاتنين كانوا بيطلّعوا 45 نتيجة كاذبة تغرق الحقيقي.
TOKEN = re.compile(r'(?<![\w/.-])((?:test|tools)/[A-Za-z0-9_./\u0600-\u06FF-]+)')
# مسارات assets/ بتتحقق بعد setup-assets (قبل كده مش موجودة اصلًا).
TOKEN_ASSETS = re.compile(r'(?<![\w/.-])(assets/[A-Za-z0-9_./-]+)')
# مسارات بنكتبها في الرسائل أو التعليقات ومش لازم توجد كملفات
SKIP_SUFFIX = ('.dart.bak',)
# **`flutter_assets/` مسار جوه الـAPK مش في الشجرة**: `assets/flutter_assets/
# assets/data/daily_content.json` بيتقرا بـ`unzip -p` من الـAPK بعد البناء،
# فوجوده في الشجرة مستحيل أصلًا. رن 51398432108 طلّع ٦ نتائج كاذبة منهن.
# **assets/fonts/hafs كمان**: بوابة HAFS-ROOT-REFS بتقرا نمط
# asset: assets/fonts/hafs.18.ttf عشان تمنع رجوع إعلانه — والملف نفسه
# **مش في الشجرة** بالتصميم (بييجي من الطبقة). الفاحص كان بيقرا النمط كمسار
# ويطلّع نتيجة كاذبة في رن 51420760777.
SKIP_CONTAINS = ('${', '$GITHUB', '*.', 'XXXX', 'flutter_assets/', 'assets/fonts/hafs')
# مخرجات تشغيل مش أصول: مجلد فشل الـgoldens بيتولد وقت flutter test.
SKIP_PREFIX = ('test/goldens/failures',)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--workflows', default='../.github/workflows')
    ap.add_argument('--root', default='.')
    ap.add_argument('--repo', default='..')
    ap.add_argument('--include-assets', action='store_true')
    ap.add_argument('--all-workflows', action='store_true')
    ap.add_argument('--warn-only', action='store_true')
    a = ap.parse_args(argv[1:])

    # **build.yml بس**: هو البوابة. باقي الـworkflows قديمة/بروبات ومش في مسار
    # التسليم، وأخطاؤها بتغرق الحقيقي (5 مسارات كاذبة مقابل 1 حقيقي).
    files = sorted(glob.glob(os.path.join(a.workflows, '*.yml')))
    if not a.all_workflows:
        files = [f for f in files if os.path.basename(f) == 'build.yml']
    if not files:
        print('::error::PREFLIGHT مفيش ملفات workflow في %s' % a.workflows)
        return 1

    refs = {}
    for f in files:
        written = set()
        with open(f, encoding='utf-8', errors='replace') as fh:
            for line in fh:
                # المسارات اللي الـworkflow بيكتبها بنفسه (cat > / > / tee):
                # مش مراجع ميتة — الملف بيتولد وقت التشغيل.
                for m in re.finditer(r'(?:cat\s*>|>|tee)\s*([^\s;|&\'"]*(?:test|tools)/[^\s;|&\'"]+)', line):
                    written.add(m.group(1).strip())
        with open(f, encoding='utf-8', errors='replace') as fh:
            for line in fh:
                # التعليقات مش مراجع: ذكر مسار في تعليق مش نداء عليه،
                # والفحص كان بيطلّع نتيجة كاذبة على تعليق في build.yml.
                if line.lstrip().startswith('#'):
                    continue
                # المسار اللي الـworkflow نفسه بيكتبه مش مرجع ميت:
                # probe-licenses-screen.yml وprobe-qcf-card.yml بيعملوا
                # `cat > test/zz_probe_*.dart` — الملف بيتولد وقت التشغيل.
                if ('cat >' in line) or ('tee ' in line):
                    continue
                pats = (TOKEN, TOKEN_ASSETS) if a.include_assets else (TOKEN,)
                for m in (mm for pat in pats for mm in pat.finditer(line)):
                    tok = m.group(1).rstrip('.,:;)')
                    # **نمط مش مسار**: `assets/share_themes/0*.jpg` بيتقري
                    # كـ`assets/share_themes/0` لأن الـregex بيقف عند `*`.
                    # المحرف اللي بعد المطابقة بيقول إنها glob مش ملف.
                    if line[m.end():m.end() + 1] == '*':
                        continue
                    if any(s in tok for s in SKIP_CONTAINS):
                        continue
                    if tok.endswith(SKIP_SUFFIX):
                        continue
                    if tok.endswith('_') or tok.endswith('/'):
                        continue  # بادئة نمط مش مسار
                    if any(tok.startswith(pp) for pp in SKIP_PREFIX):
                        continue  # مخرج تشغيل
                    if tok in written:
                        continue  # الـworkflow بيكتبه بنفسه
                    refs.setdefault(tok, set()).add(os.path.basename(f))

    checked, missing = 0, []
    for tok in sorted(refs):
        # test/ و assets/ و docs/ في شجرة التطبيق؛ tools/ في ريبو الـCI
        # (وبعض أدوات التطبيق في src/tools).
        cands = []
        if tok.startswith('tools/'):
            cands = [os.path.join(a.repo, tok), os.path.join(a.root, tok)]
        else:
            cands = [os.path.join(a.root, tok), os.path.join(a.repo, tok)]
        checked += 1
        if not any(os.path.exists(c) for c in cands):
            missing.append((tok, sorted(refs[tok])))

    print('PREFLIGHT checked=%d files=%d workflows=%d'
          % (checked, len(refs), len(files)))
    for tok in sorted(refs):
        where = ','.join(sorted(refs[tok]))
        state = 'missing' if any(t == tok for t, _ in missing) else 'ok'
        print('  PREFLIGHT %-58s %-8s %s' % (tok, state, where))
    for tok, where in missing:
        kind = 'warning' if a.warn_only else 'error'
        print('::%s::PREFLIGHT مسار مذكور في الـCI ومش موجود: %s (في %s)'
              % (kind, tok, ','.join(where)))
    # التحذير لازم يبان في ملخص الرن — تحذير مدفون في اللوج = ديكور.
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary and missing:
        try:
            with open(summary, 'a', encoding='utf-8') as fh:
                fh.write('\n### PREFLIGHT (%s)\n' % ('warn' if a.warn_only else 'gate'))
                fh.write('- checked: %d · missing: %d\n' % (checked, len(missing)))
                for tok, where in missing:
                    fh.write('- `%s` — مش موجود (في %s)\n' % (tok, ','.join(where)))
        except OSError:
            pass
    print('PREFLIGHT %s (%d/%d)' % ('ok' if not missing else 'FAILED',
                                    checked - len(missing), checked))
    return 0 if (not missing or a.warn_only) else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
