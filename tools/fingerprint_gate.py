#!/usr/bin/env python3
"""بوابة بصمة توقيع الـAPK مقابل Firebase — **فحص ثابت، صفر أجهزة**.

شكوى عبدالله: تسجيل جوجل مش شغّال. السبب اللي اتحدد: بصمة التوقيع مش مسجّلة
في Firebase لنفس الـpackage. البوابة دي بتقيس **السبب نفسه** مش عارَضه:

 1. SHA-1 وSHA-256 **من شهادة الـAPK النهائي** (`apksigner verify --print-certs`)
    — مش من الـkeystore، لأن اللي بيوصل للمستخدم هو الـAPK.
 2. مقارنة بالبصمات المسجّلة في Firebase، والمصدر الوحيد المتاح للـCI هو
    ملف `firebase-fingerprints.json` في ريبو الـCI (بيتكتب من الكونسول).
 3. تطابق `package_name` و`client_id` من `google-services.json`.

الاستخدام:
  python3 fingerprint_gate.py --apk PATH [--apk PATH] \
      --expected firebase-fingerprints.json --google-services android/app/google-services.json

قواعد الفشل:
  · البصمة مختلفة            ⇒ rc=1 (WRONG)
  · الملف المتوقع ناقص/فاضي  ⇒ rc=1 (NOT-MEASURED) — **مش نجاح**
  · مش لاقي شهادة في الـAPK  ⇒ rc=1 (NOT-MEASURED)
  · package أو client_id مختلف ⇒ rc=1
"""

import argparse
import glob
import json
import os
import re
import subprocess
import sys


def find_apksigner():
    cands = []
    for root in (os.environ.get('ANDROID_HOME'), os.environ.get('ANDROID_SDK_ROOT'),
                 '/usr/local/lib/android/sdk'):
        if not root:
            continue
        cands += sorted(glob.glob(os.path.join(root, 'build-tools', '*', 'apksigner')))
    cands = [c for c in cands if os.access(c, os.X_OK)]
    if cands:
        # أعلى نسخة build-tools
        return sorted(cands)[-1]
    from shutil import which
    return which('apksigner')


def certs(apksigner, apk):
    """(sha1, sha256, dn) من أول signer، أو (None, None, None)."""
    try:
        out = subprocess.run([apksigner, 'verify', '--print-certs', apk],
                             capture_output=True, text=True, timeout=180)
    except (OSError, subprocess.SubprocessError) as e:
        print('FINGERPRINT apksigner error on %s: %s' % (apk, e))
        return None, None, None
    text = (out.stdout or '') + (out.stderr or '')
    sha1 = re.search(r'certificate SHA-1 digest:\s*([0-9a-fA-F]{40})', text)
    sha256 = re.search(r'certificate SHA-256 digest:\s*([0-9a-fA-F]{64})', text)
    dn = re.search(r'certificate DN:\s*(.+)', text)
    return (sha1.group(1).lower() if sha1 else None,
            sha256.group(1).lower() if sha256 else None,
            dn.group(1).strip() if dn else None)


def norm(v):
    return re.sub(r'[^0-9a-f]', '', (v or '').lower())


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--apk', action='append', required=True)
    ap.add_argument('--expected', default='firebase-fingerprints.json')
    ap.add_argument('--google-services', default='src/android/app/google-services.json')
    args = ap.parse_args(argv[1:])

    bad = 0
    apksigner = find_apksigner()
    print('FINGERPRINT apksigner=%s' % (apksigner or 'none'))
    if not apksigner:
        print('::error::FINGERPRINT NOT-MEASURED — مفيش apksigner')
        return 1

    actual = []
    for apk in args.apk:
        if not os.path.exists(apk):
            print('::error::FINGERPRINT NOT-MEASURED — الـAPK مش موجود: %s' % apk)
            bad += 1
            continue
        sha1, sha256, dn = certs(apksigner, apk)
        print('FINGERPRINT apk=%s sha1=%s sha256=%s dn=%s'
              % (os.path.basename(apk), sha1 or 'none', sha256 or 'none', dn or 'none'))
        if not sha1 or not sha256:
            print('::error::FINGERPRINT NOT-MEASURED — مفيش شهادة في %s' % apk)
            bad += 1
            continue
        actual.append((os.path.basename(apk), sha1, sha256))

    if not actual:
        print('FINGERPRINT FAILED (0/%d)' % len(args.apk))
        return 1

    # **الـABIs لازم تكون بنفس المفتاح**: بصمة مختلفة بين APK وAPK = توقيع مختلط.
    if len({a[1] for a in actual}) > 1:
        print('::error::FINGERPRINT الـAPKs متوقّعين بمفاتيح مختلفة — توقيع مختلط')
        bad += 1

    # **وسم المصدر صريح**: البوابة بتقارن ملف في الريبو، مش الكونسول. فممنوع
    # تدّعي إن التسجيل متحقّق — دي بتثبت الاتساق مع نسخة، مش التسجيل نفسه.
    print('FINGERPRINT PROVENANCE mirror (ملف في الريبو — مش الكونسول؛ '
          'التسجيل في Firebase مش متحقّق بأي بوابة)')

    exp_path = args.expected
    if not os.path.exists(exp_path):
        print('::error::FINGERPRINT NOT-MEASURED — ملف البصمات المسجّلة مش موجود: %s'
              % exp_path)
        print('FINGERPRINT ACTION سجّل في Firebase: sha1=%s sha256=%s package=%s'
              % (actual[0][1], actual[0][2], package_of(args.google_services) or '?'))
        print('FINGERPRINT FAILED (0/%d)' % len(actual))
        return 1

    try:
        with open(exp_path, encoding='utf-8') as f:
            exp = json.load(f)
    except (OSError, ValueError) as e:
        print('::error::FINGERPRINT NOT-MEASURED — %s مش JSON مقروء: %s' % (exp_path, e))
        return 1

    want_sha1 = norm(exp.get('sha1'))
    want_sha256 = norm(exp.get('sha256'))
    if not want_sha1 or not want_sha256:
        print('::error::FINGERPRINT NOT-MEASURED — الملف موجود بس البصمات فاضية')
        print('FINGERPRINT ACTION سجّل في Firebase: sha1=%s sha256=%s'
              % (actual[0][1], actual[0][2]))
        return 1

    for name, sha1, sha256 in actual:
        if sha1 != want_sha1:
            print('::error::FINGERPRINT %s WRONG sha1 got=%s want=%s' % (name, sha1, want_sha1))
            bad += 1
        if sha256 != want_sha256:
            print('::error::FINGERPRINT %s WRONG sha256 got=%s want=%s' % (name, sha256, want_sha256))
            bad += 1
        if sha1 == want_sha1 and sha256 == want_sha256:
            print('FINGERPRINT %s ok (مطابق للملف — PROVENANCE mirror، مش تأكيد تسجيل)' % name)

    # --- google-services.json: نفس الـpackage ونفس الـclient_id
    gs = args.google_services
    pkg = package_of(gs)
    if not pkg:
        print('::error::FINGERPRINT NOT-MEASURED — مش لاقي google-services.json (%s)' % gs)
        bad += 1
    else:
        # **الأربعة اللي لازم يبانوا في اللوج**: من غيرهم مفيش دليل إن البناء
        # شاف إعداد جوجل أصلًا — وغيابهم ممكن يكون سبب فشل التسجيل مش البصمة.
        print('GOOGLE-CONFIG package_name=%s' % pkg)
        print('GOOGLE-CONFIG client_id_android=%s' % (android_client_of(gs) or 'none'))
        print('GOOGLE-CONFIG project_id=%s' % (project_of(gs) or 'none'))
        print('GOOGLE-CONFIG mobilesdk_app_id=%s' % (client_id_of(gs) or 'none'))
        if exp.get('package_name') and pkg != exp['package_name']:
            print('::error::FINGERPRINT package_name مختلف: %s != %s'
                  % (pkg, exp['package_name']))
            bad += 1
        if exp.get('client_id') and client_id_of(gs) != exp['client_id']:
            print('::error::FINGERPRINT client_id مختلف: %s != %s'
                  % (client_id_of(gs), exp['client_id']))
            bad += 1

    print('FINGERPRINT %s (%d/%d)' % ('ok' if bad == 0 else 'FAILED',
                                      len(actual) - bad, len(actual)))
    return 0 if bad == 0 else 1


def _load(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def package_of(path):
    d = _load(path)
    if not d:
        return None
    return ((d.get('client') or [{}])[0].get('client_info') or {}).get('android_client_info', {}).get('package_name')


def client_id_of(path):
    d = _load(path)
    if not d:
        return None
    return ((d.get('client') or [{}])[0].get('client_info') or {}).get('mobilesdk_app_id')


def android_client_of(path):
    """الـclient_id نوع ٣ (Android) — مش mobilesdk_app_id."""
    d = _load(path)
    if not d:
        return None
    for c in (d.get('client') or []):
        info = c.get('client_info') or {}
        if (info.get('android_client_info') or {}).get('package_name'):
            return info.get('mobilesdk_app_id')
    return None


def project_of(path):
    d = _load(path)
    if not d:
        return None
    return (d.get('project_info') or {}).get('project_id')


if __name__ == '__main__':
    sys.exit(main(sys.argv))
