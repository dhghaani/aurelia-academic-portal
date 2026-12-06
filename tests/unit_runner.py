"""
AURELIA Academe — Automated Unit Test Runner (with Visual HTML Report)
======================================================================
Runs all 13 JavaScript unit tests (UT-01 .. UT-13) directly against the
core application code in index.html using headless Chrome (no Node.js
required), prints a clear terminal report, and generates an interactive
Persian HTML report (tests/unit_test_report.html).

Usage:
    python tests/unit_runner.py              # Run tests & open HTML report
    python tests/unit_runner.py --no-report  # Terminal output only
"""

import argparse
import html as html_lib
import http.server
import json
import socketserver
import sys
import threading
import time
import webbrowser
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = Path(__file__).resolve().parent.parent
REPORT_PATH = BASE_DIR / "tests" / "unit_test_report.html"
JSON_PATH = BASE_DIR / "tests" / "unit_test_results.json"


class PortalHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(BASE_DIR), **kwargs)

    def log_message(self, format, *args):
        pass


def start_local_server():
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", 0), PortalHandler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


UNIT_TESTS_JS = r"""
const results = [];

function eq(actual, expected, msg) {
  if (actual !== expected) {
    throw new Error((msg ? msg + ': ' : '') + `Expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`);
  }
}

function deepEq(actual, expected, msg) {
  const a = JSON.stringify(actual);
  const b = JSON.stringify(expected);
  if (a !== b) {
    throw new Error((msg ? msg + ': ' : '') + `Expected ${b}, got ${a}`);
  }
}

function ok(cond, msg) {
  if (!cond) throw new Error(msg || 'Assertion failed');
}

function resetState() {
  localStorage.clear();
  appState.data = getDefaultData();
  appState.currentAccountKey = null;
  appState.currentUserRole = null;
  appState.selectedProjectId = null;
}

function runTest(id, category, title, fn) {
  resetState();
  const t0 = performance.now();
  try {
    fn();
    results.push({
      id,
      category,
      title,
      status: 'PASS',
      error: '',
      ms: Math.max(1, Math.round(performance.now() - t0))
    });
  } catch (err) {
    results.push({
      id,
      category,
      title,
      status: 'FAIL',
      error: String(err && err.message ? err.message : err),
      ms: Math.max(1, Math.round(performance.now() - t0))
    });
  }
}

runTest('UT-01', 'احراز هویت', 'تعریف صحیح حساب‌های پیش‌فرض ۳ استاد و ۱ دانشجو', () => {
  const acc = appState.data.accounts;
  eq(acc.prof1.username, 'admin'); eq(acc.prof1.password, '123'); eq(acc.prof1.role, 'professor');
  eq(acc.prof2.username, 'prof2'); eq(acc.prof2.password, '123'); eq(acc.prof2.role, 'professor');
  eq(acc.prof3.username, 'prof3'); eq(acc.prof3.password, '123'); eq(acc.prof3.role, 'professor');
  eq(acc.student.username, 'stu'); eq(acc.student.password, '321'); eq(acc.student.role, 'student');
});

runTest('UT-02', 'کاتالوگ دروس', 'اتصال دقیق هر ۶ درس به یکی از ۳ استاد معتبر', () => {
  const accounts = appState.data.accounts;
  eq(COURSE_CATALOG.length, 6);
  for (const item of COURSE_CATALOG) {
    ok(accounts[item.professorKey], `Missing account for ${item.professorKey}`);
    eq(accounts[item.professorKey].role, 'professor');
  }
  const dist = COURSE_CATALOG.find(c => c.course === 'سیستم‌های توزیع‌شده');
  eq(dist.professorKey, 'prof2');
  eq(accounts[dist.professorKey].displayName, 'دکتر ماندانا کاظمی');
});

runTest('UT-03', 'ایزوله‌سازی', 'جداسازی کامل پروژه‌های هر استاد در getScopedProjects', () => {
  appState.currentAccountKey = 'prof1'; appState.currentUserRole = 'professor';
  const p1 = getScopedProjects();
  eq(p1.length, 1); ok(p1.every(p => p.professorKey === 'prof1'));

  appState.currentAccountKey = 'prof2'; appState.currentUserRole = 'professor';
  const p2 = getScopedProjects();
  eq(p2.length, 1); ok(p2.every(p => p.professorKey === 'prof2'));

  appState.currentAccountKey = 'prof3'; appState.currentUserRole = 'professor';
  const p3 = getScopedProjects();
  eq(p3.length, 1); ok(p3.every(p => p.professorKey === 'prof3'));
});

runTest('UT-04', 'دسترسی دانشجو', 'مشاهده تمامی پروژه‌های ارسال‌شده برای تمام اساتید توسط دانشجو', () => {
  appState.currentAccountKey = 'student'; appState.currentUserRole = 'student';
  const stuProjects = getScopedProjects();
  eq(stuProjects.length, 3);
  const profKeys = [...new Set(stuProjects.map(p => p.professorKey))].sort();
  deepEq(profKeys, ['prof1', 'prof2', 'prof3']);
});

runTest('UT-05', 'ایزوله‌سازی', 'تفکیک کامل تاریخچه و اعلانات برای هر استاد', () => {
  appState.currentAccountKey = 'prof1'; appState.currentUserRole = 'professor';
  const h1 = getScopedHistory();
  const n1 = getAllNotifications();
  ok(h1.length > 0);
  ok(h1.every(h => h.professorKey === 'prof1'));
  ok(n1.every(n => n.projectId === 'PRJ-101'));

  appState.currentAccountKey = 'prof2';
  const n2 = getAllNotifications();
  ok(n2.every(n => n.projectId === 'PRJ-102'));
});

runTest('UT-06', 'وضعیت‌ها', 'تطابق دقیق برچسب و کلاس CSS برای هر ۳ وضعیت پروژه', () => {
  deepEq(getStatusInfo('approved'), { label: 'تایید نهایی', cls: 'badge-approved' });
  deepEq(getStatusInfo('revision'), { label: 'نیاز به اصلاح', cls: 'badge-revision' });
  deepEq(getStatusInfo('pending'), { label: 'در انتظار بررسی', cls: 'badge-pending' });
});

runTest('UT-07', 'ذخیره‌سازی', 'ذخیره و بازیابی پایدار نمرات و حساب‌ها در localStorage', () => {
  appState.data.projects[0].score = 20;
  appState.data.accounts.prof1.displayName = 'دکتر فرزانه (ویرایش‌شده)';
  persistData();
  const raw = localStorage.getItem(STORAGE_KEY);
  ok(raw, 'Expected serialized state in localStorage');
  const parsed = JSON.parse(raw);
  eq(parsed.projects[0].score, 20);
  eq(parsed.accounts.prof1.displayName, 'دکتر فرزانه (ویرایش‌شده)');
});

runTest('UT-08', 'بازنشانی داده', 'بازگردانی کامل داده‌های اولیه با getDefaultData', () => {
  appState.data.projects = [];
  eq(appState.data.projects.length, 0);
  appState.data = getDefaultData();
  eq(appState.data.projects.length, 3);
  eq(appState.data.accounts.student.username, 'stu');
});

runTest('UT-09', 'امنیت XSS', 'پاک‌سازی کامل تگ‌های مخرب HTML در تابع escapeHtml', () => {
  const payload = `<img src=x onerror="alert('xss')">&`;
  eq(escapeHtml(payload), '&lt;img src=x onerror=&quot;alert(&#39;xss&#39;)&quot;&gt;&amp;');
});

runTest('UT-10', 'یکپارچگی داده', 'جلوگیری از تولید شناسه تکراری پروژه پس از حذف با generateNextProjectId', () => {
  appState.data.projects = appState.data.projects.filter(p => p.id !== 'PRJ-102');
  eq(generateNextProjectId(), 'PRJ-104');
});

runTest('UT-11', 'ورژن‌بندی', 'پیشنهاد هوشمند شماره نسخه بعدی در suggestNextVersion', () => {
  eq(suggestNextVersion('v1.4'), 'v1.5');
  eq(suggestNextVersion('v2.9'), 'v2.10');
});

runTest('UT-12', 'اعلانات هوشمند', 'تفکیک وضعیت خوانده‌نشده اعلان بر اساس نقش فرستنده و گیرنده', () => {
  const profNotif = { sender: 'استاد', unread: true };
  const stuNotif = { sender: 'دانشجو', unread: true };
  appState.currentUserRole = 'professor';
  eq(isNotificationRelevantUnread(profNotif), false);
  eq(isNotificationRelevantUnread(stuNotif), true);
  appState.currentUserRole = 'student';
  eq(isNotificationRelevantUnread(profNotif), true);
  eq(isNotificationRelevantUnread(stuNotif), false);
});

runTest('UT-13', 'پیوست‌های استاد', 'تشخیص صحیح نوع فایل‌های پیوست (ویس، PDF، ZIP و تصویر)', () => {
  eq(getAttachmentCategory('feedback.mp3', 'audio/mpeg').kind, 'audio');
  eq(getAttachmentCategory('voice_note.webm', 'audio/webm').kind, 'audio');
  eq(getAttachmentCategory('rubric.pdf', 'application/pdf').kind, 'pdf');
  eq(getAttachmentCategory('corrections.zip', 'application/zip').kind, 'archive');
  eq(getAttachmentCategory('diagram.png', 'image/png').kind, 'image');
});

return results;
"""


def generate_html_report(results, total_ms):
    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = len(results) - passed
    rows = []
    for r in results:
        badge_cls = "pass" if r["status"] == "PASS" else "fail"
        err_html = f'<div class="err">{html_lib.escape(r["error"])}</div>' if r["error"] else ""
        rows.append(
            f"""
            <tr>
              <td class="mono gold">{html_lib.escape(r["id"])}</td>
              <td><span class="cat">{html_lib.escape(r["category"])}</span></td>
              <td>{html_lib.escape(r["title"])}{err_html}</td>
              <td class="mono muted">{r["ms"]} ms</td>
              <td><span class="badge {badge_cls}">{html_lib.escape(r["status"])}</span></td>
            </tr>
            """
        )

    status_pill_cls = "pass" if failed == 0 else "fail"
    doc = f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
  <meta charset="UTF-8" />
  <title>گزارش تست‌های واحد (Unit Tests) — AURELIA Academe</title>
  <style>
    body {{
      margin: 0; padding: 32px 20px; font-family: Vazirmatn, Tahoma, sans-serif;
      background: #08090C; color: #F5F2EB; line-height: 1.7;
    }}
    .wrap {{ max-width: 1000px; margin: 0 auto; }}
    header {{
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
      gap: 16px; padding: 24px 28px; border-radius: 20px; margin-bottom: 24px;
      background: #101218; border: 1px solid rgba(197, 160, 89, 0.35);
    }}
    h1 {{ margin: 0; font-size: 21px; color: #D4B475; }}
    .sub {{ font-size: 13px; color: #8B92A7; margin-top: 4px; }}
    .summary {{ display: flex; gap: 10px; font-family: monospace; font-size: 13px; }}
    .pill {{
      padding: 6px 14px; border-radius: 999px; font-weight: 700;
    }}
    .pill.pass {{ background: rgba(16, 185, 129, 0.16); color: #6EE7B7; border: 1px solid rgba(16, 185, 129, 0.4); }}
    .pill.fail {{ background: rgba(244, 63, 94, 0.16); color: #FDA4AF; border: 1px solid rgba(244, 63, 94, 0.4); }}
    .pill.time {{ background: rgba(197, 160, 89, 0.14); color: #E5CFA1; border: 1px solid rgba(197, 160, 89, 0.35); }}
    .card {{
      background: #101218; border: 1px solid rgba(197, 160, 89, 0.22);
      border-radius: 18px; overflow: hidden;
    }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th {{
      text-align: right; padding: 14px 16px; font-size: 12px; color: #8B92A7;
      border-bottom: 1px solid rgba(255,255,255,0.08); background: rgba(255,255,255,0.02);
    }}
    td {{ padding: 13px 16px; border-bottom: 1px solid rgba(255,255,255,0.06); vertical-align: middle; }}
    tr:last-child td {{ border-bottom: none; }}
    .mono {{ font-family: monospace; }}
    .gold {{ color: #D4B475; font-weight: 700; }}
    .muted {{ color: #8B92A7; font-size: 12px; }}
    .cat {{
      display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 11px;
      background: rgba(197, 160, 89, 0.12); color: #E5CFA1; border: 1px solid rgba(197, 160, 89, 0.3);
      white-space: nowrap;
    }}
    .badge {{
      display: inline-block; padding: 3px 10px; border-radius: 999px;
      font-family: monospace; font-size: 11px; font-weight: 700;
    }}
    .badge.pass {{ background: rgba(16, 185, 129, 0.16); color: #6EE7B7; border: 1px solid rgba(16, 185, 129, 0.35); }}
    .badge.fail {{ background: rgba(244, 63, 94, 0.16); color: #FDA4AF; border: 1px solid rgba(244, 63, 94, 0.35); }}
    .err {{ margin-top: 4px; font-family: monospace; font-size: 11px; color: #FDA4AF; direction: ltr; text-align: left; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1>AURELIA Academe — گزارش تست‌های واحد (Unit Tests)</h1>
        <div class="sub">بررسی خودکار منطق، امنیت XSS، ایزوله‌سازی، ذخیره‌سازی و پیوست‌ها روی کد واقعی سامانه</div>
      </div>
      <div class="summary">
        <span class="pill {status_pill_cls}">{passed} / {len(results)} PASSED</span>
        <span class="pill time">{total_ms} ms</span>
      </div>
    </header>
    <div class="card">
      <table>
        <thead>
          <tr>
            <th>شناسه</th>
            <th>دسته‌بندی</th>
            <th>شرح تست واحد</th>
            <th>زمان</th>
            <th>وضعیت</th>
          </tr>
        </thead>
        <tbody>
          {''.join(rows)}
        </tbody>
      </table>
    </div>
  </div>
</body>
</html>
"""
    REPORT_PATH.write_text(doc, encoding="utf-8")
    return REPORT_PATH


def run_unit_tests(open_report=True):
    httpd, port = start_local_server()
    url = f"http://127.0.0.1:{port}/index.html"

    opts = Options()
    opts.page_load_strategy = "eager"
    opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")

    print("\n============================================================")
    print("  AURELIA Academe — Automated Unit Test Suite (UT-01..UT-13)")
    print("============================================================\n")

    t_suite = time.time()
    driver = webdriver.Chrome(options=opts)
    try:
        driver.get(url)
        results = driver.execute_script(UNIT_TESTS_JS)
    finally:
        driver.quit()
        httpd.shutdown()

    total_ms = int((time.time() - t_suite) * 1000)
    passed = 0
    for r in results:
        tag = "[PASS]" if r["status"] == "PASS" else "[FAIL]"
        if r["status"] == "PASS":
            passed += 1
        print(f"  {tag} {r['id']} ({r['ms']}ms) — {r['title']}")
        if r["error"]:
            print(f"         ERROR: {r['error']}")

    JSON_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    report_path = generate_html_report(results, total_ms)

    print("\n============================================================")
    print(f"  UNIT TESTS COMPLETED: {passed}/{len(results)} PASSED ({total_ms} ms)")
    print(f"  Visual Report: {report_path}")
    print("============================================================\n")

    if open_report:
        webbrowser.open(report_path.as_uri())

    if passed != len(results):
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="AURELIA Academe Unit Test Runner")
    parser.add_argument("--no-report", action="store_true", help="Do not auto-open HTML report")
    args = parser.parse_args()
    run_unit_tests(open_report=not args.no_report)


if __name__ == "__main__":
    main()
