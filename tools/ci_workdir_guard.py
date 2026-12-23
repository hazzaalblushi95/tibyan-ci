#!/usr/bin/env python3
"""حارس مجلد العمل — يمنع الغلطة الخامسة بدل ما نعتمد على الذاكرة.

`device-gate` (و`build-apk`) بيشتغلوا من جذر ريبو الـCI، والتطبيق في `src/`.
كل خطوة بتستدعي `flutter`/`dart`/`pub` لازم يكون عندها
`working-directory: src`، وإلا بتقع بـ`No pubspec.yaml file found`
(حصلت في رنات 50858066537 و51129955178 وأخواتهم).

الفحص على **ملف الـworkflow نفسه**، مش على الذاكرة: أي خطوة `run` فيها
`flutter`/`dart`/`pub` ومفيهاش `working-directory` ⇒ فشل باسمها ورقمها.

`working-directory: src/android` مسموح (خطوة Gradle مثلًا) لأنه جوّه `src`.
"""
import os
import re
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKFLOW = os.path.join(ROOT, '.github', 'workflows', 'build.yml')
JOBS = ('device-gate', 'build-apk')
NEEDS_SRC = re.compile(r'(^|[\s|&;(])(flutter|dart|pub)[ \t]', re.M)


def main() -> int:
    with open(WORKFLOW, encoding='utf-8') as f:
        doc = yaml.safe_load(f)
    bad = []
    checked = 0
    for job in JOBS:
        steps = (doc.get('jobs') or {}).get(job, {}).get('steps') or []
        for i, step in enumerate(steps):
            body = step.get('run')
            if not body:
                continue
            if not NEEDS_SRC.search(body):
                continue
            checked += 1
            wd = step.get('working-directory')
            if wd is None or not (wd == 'src' or wd.startswith('src/')):
                bad.append((job, i, (step.get('name') or '')[:80], wd))
    print('WORKDIR-GUARD: checked=%d jobs=%s' % (checked, ','.join(JOBS)))
    for job, i, name, wd in bad:
        print('::error::WORKDIR-GUARD %s step#%d «%s» بتستدعي flutter/dart/pub '
              'ومن غير working-directory: src (عندها %r) — هتقع بـ'
              'No pubspec.yaml file found' % (job, i, name, wd))
    if bad:
        return 1
    print('WORKDIR-GUARD ok — كل خطوة بتستدعي flutter/dart/pub جوّه src')
    return 0


if __name__ == '__main__':
    sys.exit(main())
