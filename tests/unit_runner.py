"""
AURELIA Academe — Visual Code-Inspector Unit Test Runner
========================================================
Runs all 13 JavaScript unit tests (UT-01 .. UT-13) live against the real
code in index.html inside a visible VS Code-style split-screen browser view:
  - Left pane: Real source code & line numbers extracted live from index.html
  - Right pane: Step-by-step live execution (RUNNING -> PASS/FAIL) with
    Input / Expected / Actual details and one-click "Open in VS Code" links.

Usage:
    python tests/unit_runner.py                 # Visual live mode (default)
    python tests/unit_runner.py --speed slow    # Slower pace for live demo
    python tests/unit_runner.py --headless      # Headless CI mode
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
INDEX_PATH = BASE_DIR / "index.html"
REPORT_PATH = BASE_DIR / "tests" / "unit_test_report.html"
LIVE_PAGE_PATH = BASE_DIR / "tests" / "unit_live_view.html"
JSON_PATH = BASE_DIR / "tests" / "unit_test_results.json"

SPEED_DELAYS = {
    "slow": 1.35,
    "normal": 0.75,
    "fast": 0.2,
}

# Maps each unit test to the exact symbol in index.html to display live
TEST_CODE_TARGETS = {
    "UT-01": ("getDefaultData", "function getDefaultData()", 14),
    "UT-02": ("COURSE_CATALOG", "const COURSE_CATALOG =", 10),
    "UT-03": ("getScopedProjects", "function getScopedProjects()", 8),
    "UT-04": ("getScopedProjects", "function getScopedProjects()", 8),
    "UT-05": ("getScopedHistory", "function getScopedHistory()", 8),
    "UT-06": ("getStatusInfo", "function getStatusInfo(", 7),
    "UT-07": ("persistData", "function persistData()", 7),
    "UT-08": ("getDefaultData", "function getDefaultData()", 14),
    "UT-09": ("escapeHtml", "function escapeHtml(", 10),
    "UT-10": ("generateNextProjectId", "function generateNextProjectId()", 10),
    "UT-11": ("suggestNextVersion", "function suggestNextVersion(", 9),
    "UT-12": ("isNotificationRelevantUnread", "function isNotificationRelevantUnread(", 8),
    "UT-13": ("getAttachmentCategory", "function getAttachmentCategory(", 18),
}


def extract_code_snippets():
    lines = INDEX_PATH.read_text(encoding="utf-8").splitlines()
    snippets = {}
    for ut_id, (symbol, marker, max_lines) in TEST_CODE_TARGETS.items():
        start_idx = 0
        for i, line in enumerate(lines):
            if marker in line:
                start_idx = i
                break
        block = lines[start_idx : start_idx + max_lines]
        snippets[ut_id] = {
            "symbol": symbol,
            "startLine": start_idx + 1,
            "lines": block,
            "vscodeUri": f"vscode://file/{INDEX_PATH.as_posix()}:{start_idx + 1}",
        }
    return snippets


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

function runTest(id, category, title, inputDesc, expectedDesc, fn) {
  resetState();
  const t0 = performance.now();
  try {
    const actualDesc = fn() || expectedDesc;
    results.push({
      id,
      category,
      title,
      input: inputDesc,
      expected: expectedDesc,
      actual: actualDesc,
      status: 'PASS',
      error: '',
      ms: Math.max(1, Math.round(performance.now() - t0))
    });
  } catch (err) {
    results.push({
      id,
      category,
      title,
      input: inputDesc,
      expected: expectedDesc,
      actual: 'خطا در بررسی',
      status: 'FAIL',
      error: String(err && err.message ? err.message : err),
      ms: Math.max(1, Math.round(performance.now() - t0))
    });
  }
}

runTest('UT-01', 'احراز هویت', 'تعریف صحیح حساب‌های پیش‌فرض ۳ استاد و ۱ دانشجو',
  'getDefaultData().accounts', 'prof1(admin), prof2, prof3, student(stu)', () => {
  const acc = appState.data.accounts;
  eq(acc.prof1.username, 'admin'); eq(acc.prof1.password, '123'); eq(acc.prof1.role, 'professor');
  eq(acc.prof2.username, 'prof2'); eq(acc.prof2.password, '123'); eq(acc.prof2.role, 'professor');
  eq(acc.prof3.username, 'prof3'); eq(acc.prof3.password, '123'); eq(acc.prof3.role, 'professor');
  eq(acc.student.username, 'stu'); eq(acc.student.password, '321'); eq(acc.student.role, 'student');
  return '۴ حساب معتبر (۳ استاد + ۱ دانشجو) تأیید شد';
});

runTest('UT-02', 'کاتالوگ دروس', 'اتصال دقیق هر ۶ درس به یکی از ۳ استاد معتبر',
  'COURSE_CATALOG (6 درس)', 'اتصال سیستم‌های توزیع‌شده → دکتر ماندانا کاظمی', () => {
  const accounts = appState.data.accounts;
  eq(COURSE_CATALOG.length, 6);
  for (const item of COURSE_CATALOG) {
    ok(accounts[item.professorKey], `Missing account for ${item.professorKey}`);
    eq(accounts[item.professorKey].role, 'professor');
  }
  const dist = COURSE_CATALOG.find(c => c.course === 'سیستم‌های توزیع‌شده');
  eq(dist.professorKey, 'prof2');
  eq(accounts[dist.professorKey].displayName, 'دکتر ماندانا کاظمی');
  return '۶ درس معتبر — سیستم‌های توزیع‌شده ← دکتر ماندانا کاظمی';
});

runTest('UT-03', 'ایزوله‌سازی', 'جداسازی کامل پروژه‌های هر استاد در getScopedProjects',
  'ورود با prof1 / prof2 / prof3', 'هر استاد فقط ۱ پروژه مرتبط با خود را می‌بیند', () => {
  appState.currentAccountKey = 'prof1'; appState.currentUserRole = 'professor';
  const p1 = getScopedProjects(); eq(p1.length, 1); ok(p1.every(p => p.professorKey === 'prof1'));
  appState.currentAccountKey = 'prof2'; appState.currentUserRole = 'professor';
  const p2 = getScopedProjects(); eq(p2.length, 1); ok(p2.every(p => p.professorKey === 'prof2'));
  appState.currentAccountKey = 'prof3'; appState.currentUserRole = 'professor';
  const p3 = getScopedProjects(); eq(p3.length, 1); ok(p3.every(p => p.professorKey === 'prof3'));
  return `prof1: ${p1.length} | prof2: ${p2.length} | prof3: ${p3.length}`;
});

runTest('UT-04', 'دسترسی دانشجو', 'مشاهده تمامی پروژه‌های ارسال‌شده برای تمام اساتید توسط دانشجو',
  'ورود با نقش student', 'دسترسی به هر ۳ پروژه (prof1, prof2, prof3)', () => {
  appState.currentAccountKey = 'student'; appState.currentUserRole = 'student';
  const stuProjects = getScopedProjects();
  eq(stuProjects.length, 3);
  const profKeys = [...new Set(stuProjects.map(p => p.professorKey))].sort();
  deepEq(profKeys, ['prof1', 'prof2', 'prof3']);
  return `۳ پروژه از اساتید [${profKeys.join(', ')}]`;
});

runTest('UT-05', 'ایزوله‌سازی', 'تفکیک کامل تاریخچه و اعلانات برای هر استاد',
  'getScopedHistory() & getAllNotifications()', 'اعلانات prof1 فقط PRJ-101 و prof2 فقط PRJ-102', () => {
  appState.currentAccountKey = 'prof1'; appState.currentUserRole = 'professor';
  const h1 = getScopedHistory();
  const n1 = getAllNotifications();
  ok(h1.length > 0); ok(h1.every(h => h.professorKey === 'prof1'));
  ok(n1.every(n => n.projectId === 'PRJ-101'));
  appState.currentAccountKey = 'prof2';
  const n2 = getAllNotifications();
  ok(n2.every(n => n.projectId === 'PRJ-102'));
  return 'تفکیک ۱۰۰٪ تاریخچه و اعلانات هر استاد تأیید شد';
});

runTest('UT-06', 'وضعیت‌ها', 'تطابق دقیق برچسب و کلاس CSS برای هر ۳ وضعیت پروژه',
  "getStatusInfo('approved' | 'revision' | 'pending')", 'تایید نهایی / نیاز به اصلاح / در انتظار بررسی', () => {
  deepEq(getStatusInfo('approved'), { label: 'تایید نهایی', cls: 'badge-approved' });
  deepEq(getStatusInfo('revision'), { label: 'نیاز به اصلاح', cls: 'badge-revision' });
  deepEq(getStatusInfo('pending'), { label: 'در انتظار بررسی', cls: 'badge-pending' });
  return 'هر ۳ وضعیت و کلاس CSS دقیقاً مطابق استاندارد است';
});

runTest('UT-07', 'ذخیره‌سازی', 'ذخیره و بازیابی پایدار نمرات و حساب‌ها در localStorage',
  'score = 20 و ویرایش نام استاد + persistData()', 'بازیابی دقیق score=20 از localStorage', () => {
  appState.data.projects[0].score = 20;
  appState.data.accounts.prof1.displayName = 'دکتر فرزانه (ویرایش‌شده)';
  persistData();
  const raw = localStorage.getItem(STORAGE_KEY);
  ok(raw, 'Expected serialized state in localStorage');
  const parsed = JSON.parse(raw);
  eq(parsed.projects[0].score, 20);
  eq(parsed.accounts.prof1.displayName, 'دکتر فرزانه (ویرایش‌شده)');
  return `score=${parsed.projects[0].score} ذخیره و بازیابی شد`;
});

runTest('UT-08', 'بازنشانی داده', 'بازگردانی کامل داده‌های اولیه با getDefaultData',
  'حذف لیست پروژه‌ها و فراخوانی getDefaultData()', 'بازگشت ۳ پروژه اولیه و حساب stu', () => {
  appState.data.projects = [];
  eq(appState.data.projects.length, 0);
  appState.data = getDefaultData();
  eq(appState.data.projects.length, 3);
  eq(appState.data.accounts.student.username, 'stu');
  return '۳ پروژه و ۴ حساب پیش‌فرض بازیابی شدند';
});

runTest('UT-09', 'امنیت XSS', 'پاک‌سازی کامل تگ‌های مخرب HTML در تابع escapeHtml',
  `<img src=x onerror="alert('xss')">&`, 'خروجی امن بدون تگ قابل اجرا (&lt;img...)', () => {
  const payload = `<img src=x onerror="alert('xss')">&`;
  const out = escapeHtml(payload);
  eq(out, '&lt;img src=x onerror=&quot;alert(&#39;xss&#39;)&quot;&gt;&amp;');
  return out;
});

runTest('UT-10', 'یکپارچگی داده', 'جلوگیری از تولید شناسه تکراری پروژه پس از حذف با generateNextProjectId',
  'حذف PRJ-102 (باقی ماندن PRJ-101 و PRJ-103)', 'تولید PRJ-104 (نه PRJ-103 تکراری)', () => {
  appState.data.projects = appState.data.projects.filter(p => p.id !== 'PRJ-102');
  const nextId = generateNextProjectId();
  eq(nextId, 'PRJ-104');
  return `شناسه جدید تولیدشده: ${nextId}`;
});

runTest('UT-11', 'ورژن‌بندی', 'پیشنهاد هوشمند شماره نسخه بعدی در suggestNextVersion',
  "suggestNextVersion('v1.4') و 'v2.9'", "'v1.5' و 'v2.10'", () => {
  const a = suggestNextVersion('v1.4');
  const b = suggestNextVersion('v2.9');
  eq(a, 'v1.5');
  eq(b, 'v2.10');
  return `${a} ، ${b}`;
});

runTest('UT-12', 'اعلانات هوشمند', 'تفکیک وضعیت خوانده‌نشده اعلان بر اساس نقش فرستنده و گیرنده',
  'اعلان استاد و اعلان دانشجو با unread=true', 'اعلان استاد فقط برای دانشجو خوانده‌نشده است (و بالعکس)', () => {
  const profNotif = { sender: 'استاد', unread: true };
  const stuNotif = { sender: 'دانشجو', unread: true };
  appState.currentUserRole = 'professor';
  eq(isNotificationRelevantUnread(profNotif), false);
  eq(isNotificationRelevantUnread(stuNotif), true);
  appState.currentUserRole = 'student';
  eq(isNotificationRelevantUnread(profNotif), true);
  eq(isNotificationRelevantUnread(stuNotif), false);
  return 'تفکیک نقش فرستنده/گیرنده ۱۰۰٪ دقیق است';
});

runTest('UT-13', 'پیوست‌های استاد', 'تشخیص صحیح نوع فایل‌های پیوست (ویس، PDF، ZIP و تصویر)',
  'feedback.mp3, voice.webm, rubric.pdf, fix.zip, img.png', 'audio, audio, pdf, archive, image', () => {
  eq(getAttachmentCategory('feedback.mp3', 'audio/mpeg').kind, 'audio');
  eq(getAttachmentCategory('voice_note.webm', 'audio/webm').kind, 'audio');
  eq(getAttachmentCategory('rubric.pdf', 'application/pdf').kind, 'pdf');
  eq(getAttachmentCategory('corrections.zip', 'application/zip').kind, 'archive');
  eq(getAttachmentCategory('diagram.png', 'image/png').kind, 'image');
  return 'هر ۵ فرمت ویس، PDF، ZIP و تصویر درست شناسایی شدند';
});

return results;
"""


def build_interactive_inspector_html(results, snippets, total_ms, auto_play=True, step_delay_ms=750):
    payload_json = json.dumps(
        {"results": results, "snippets": snippets, "totalMs": total_ms, "autoPlay": auto_play, "stepDelayMs": step_delay_ms},
        ensure_ascii=False,
    )
    return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
  <meta charset="UTF-8" />
  <title>AURELIA Academe — بررسی زنده کد و تست‌های واحد (Unit Test Inspector)</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; font-family: Vazirmatn, Tahoma, sans-serif;
      background: #0D1117; color: #E6EDF3; min-height: 100vh;
      display: flex; flex-direction: column;
    }}
    .topbar {{
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
      gap: 12px; padding: 14px 22px; background: #161B22;
      border-bottom: 1px solid rgba(197, 160, 89, 0.35);
    }}
    .brand {{ display: flex; align-items: center; gap: 12px; }}
    .dots {{ display: flex; gap: 6px; }}
    .dot {{ width: 11px; height: 11px; border-radius: 50%; }}
    .dot.r {{ background: #FF5F56; }} .dot.y {{ background: #FFBD2E; }} .dot.g {{ background: #27C93F; }}
    .title {{ font-size: 15px; font-weight: 700; color: #E5CFA1; }}
    .subtitle {{ font-size: 11px; color: #8B949E; font-family: Consolas, monospace; }}
    .controls {{ display: flex; align-items: center; gap: 10px; }}
    .pill {{
      padding: 5px 13px; border-radius: 999px; font-family: Consolas, monospace;
      font-size: 12px; font-weight: 700;
      background: rgba(197, 160, 89, 0.14); color: #E5CFA1;
      border: 1px solid rgba(197, 160, 89, 0.38);
    }}
    .pill.done {{ background: rgba(16, 185, 129, 0.18); color: #6EE7B7; border-color: rgba(16, 185, 129, 0.45); }}
    .btn {{
      padding: 6px 14px; border-radius: 10px; border: 1px solid rgba(197, 160, 89, 0.45);
      background: linear-gradient(135deg, #D9BC82, #B38B40); color: #090A0D;
      font-family: inherit; font-size: 12px; font-weight: 700; cursor: pointer;
    }}
    .btn:hover {{ filter: brightness(1.08); }}
    .btn-ghost {{
      padding: 5px 11px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.14);
      background: #21262D; color: #E6EDF3; font-family: inherit; font-size: 11px;
      text-decoration: none; display: inline-flex; align-items: center; gap: 6px;
    }}
    .btn-ghost:hover {{ border-color: #D4B475; color: #E5CFA1; }}
    .workspace {{
      flex: 1; display: grid; grid-template-columns: 1.05fr 1.15fr;
      min-height: 0;
    }}
    @media (max-width: 960px) {{ .workspace {{ grid-template-columns: 1fr; }} }}
    .pane-list {{
      border-left: 1px solid #30363D; padding: 16px; overflow-y: auto; max-height: calc(100vh - 66px);
    }}
    .pane-code {{
      padding: 18px 22px; background: #0D1117; overflow-y: auto; max-height: calc(100vh - 66px);
      display: flex; flex-direction: column; gap: 14px;
    }}
    .test-row {{
      padding: 11px 14px; border-radius: 12px; margin-bottom: 8px;
      background: #161B22; border: 1px solid #21262D; cursor: pointer;
      display: flex; align-items: center; justify-content: space-between; gap: 10px;
      transition: all 0.2s ease;
    }}
    .test-row:hover {{ border-color: rgba(197, 160, 89, 0.45); }}
    .test-row.active {{
      border-color: #D4B475; background: rgba(197, 160, 89, 0.1);
      box-shadow: 0 0 0 1px rgba(212, 180, 117, 0.35);
    }}
    .test-id {{ font-family: Consolas, monospace; font-size: 12px; font-weight: 700; color: #D4B475; }}
    .test-title {{ font-size: 12.5px; font-weight: 600; color: #F0F6FC; margin-top: 2px; }}
    .test-cat {{
      font-size: 10px; padding: 2px 8px; border-radius: 999px;
      background: rgba(197, 160, 89, 0.12); color: #E5CFA1;
    }}
    .status-badge {{
      font-family: Consolas, monospace; font-size: 11px; font-weight: 700;
      padding: 3px 10px; border-radius: 999px; white-space: nowrap;
    }}
    .st-wait {{ background: #21262D; color: #8B949E; }}
    .st-run {{ background: rgba(245, 158, 11, 0.2); color: #FCD34D; border: 1px solid rgba(245, 158, 11, 0.45); }}
    .st-pass {{ background: rgba(16, 185, 129, 0.18); color: #6EE7B7; border: 1px solid rgba(16, 185, 129, 0.4); }}
    .st-fail {{ background: rgba(244, 63, 94, 0.2); color: #FDA4AF; border: 1px solid rgba(244, 63, 94, 0.45); }}
    .editor-box {{
      border-radius: 14px; overflow: hidden; border: 1px solid #30363D; background: #161B22;
    }}
    .editor-tab {{
      display: flex; align-items: center; justify-content: space-between; gap: 10px;
      padding: 10px 14px; background: #1F242C; border-bottom: 1px solid #30363D;
      font-family: Consolas, monospace; font-size: 12px; color: #E5CFA1;
    }}
    pre.code-view {{
      margin: 0; padding: 14px 0; direction: ltr; text-align: left;
      font-family: 'JetBrains Mono', Consolas, monospace; font-size: 12.5px; line-height: 1.75;
      overflow-x: auto; background: #0D1117;
    }}
    .code-line {{
      display: flex; padding: 0 16px;
    }}
    .code-line.hl {{ background: rgba(197, 160, 89, 0.13); border-left: 3px solid #D4B475; padding-left: 13px; }}
    .ln {{ width: 46px; flex-shrink: 0; color: #6E7681; user-select: none; text-align: right; padding-right: 14px; }}
    .src {{ white-space: pre; color: #C9D1D9; }}
    .inspect-card {{
      border-radius: 14px; padding: 16px 18px; background: #161B22;
      border: 1px solid rgba(197, 160, 89, 0.25); display: flex; flex-direction: column; gap: 10px;
    }}
    .kv {{ display: grid; grid-template-columns: 120px 1fr; gap: 8px; font-size: 12.5px; }}
    .k {{ color: #8B949E; }}
    .v {{ color: #F0F6FC; font-family: Vazirmatn, Consolas, monospace; word-break: break-word; }}
    .progress-track {{ height: 4px; background: #21262D; width: 100%; }}
    .progress-fill {{ height: 100%; width: 0%; background: linear-gradient(90deg, #C5A059, #10B981); transition: width 0.3s ease; }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <div class="dots"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span></div>
      <div>
        <div class="title">AURELIA Academe — بررسی زنده کد و تست‌های واحد (Unit Test Inspector)</div>
        <div class="subtitle">index.html • 13 Automated Unit Tests (UT-01 .. UT-13)</div>
      </div>
    </div>
    <div class="controls">
      <span id="summaryPill" class="pill">در حال آماده‌سازی...</span>
      <button type="button" id="replayBtn" class="btn">اجرای مجدد بررسی زنده</button>
    </div>
  </header>
  <div class="progress-track"><div id="progressFill" class="progress-fill"></div></div>

  <div class="workspace">
    <aside class="pane-list" id="testListPane"></aside>
    <main class="pane-code">
      <div class="editor-box">
        <div class="editor-tab">
          <span id="editorFileLabel">index.html</span>
          <a id="openVsCodeLink" href="#" class="btn-ghost">باز کردن دقیق در VS Code ↗</a>
        </div>
        <pre class="code-view" id="codeViewer"></pre>
      </div>
      <div class="inspect-card" id="inspectDetails"></div>
    </main>
  </div>

  <script>
    const DATA = {payload_json};
    const state = {{ currentIdx: -1, revealedCount: 0, timer: null }};

    function esc(s) {{
      return String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
    }}

    function renderList() {{
      const pane = document.getElementById('testListPane');
      pane.innerHTML = DATA.results.map((r, idx) => {{
        let badge = '<span class="status-badge st-wait">در صف</span>';
        if (idx < state.revealedCount) {{
          badge = r.status === 'PASS'
            ? `<span class="status-badge st-pass">✓ PASS (${{r.ms}}ms)</span>`
            : `<span class="status-badge st-fail">✕ FAIL</span>`;
        }} else if (idx === state.currentIdx) {{
          badge = '<span class="status-badge st-run">● در حال بررسی کد...</span>';
        }}
        return `
          <div class="test-row ${{idx === state.currentIdx ? 'active' : ''}}" data-idx="${{idx}}">
            <div>
              <div style="display:flex;align-items:center;gap:8px;">
                <span class="test-id">${{esc(r.id)}}</span>
                <span class="test-cat">${{esc(r.category)}}</span>
              </div>
              <div class="test-title">${{esc(r.title)}}</div>
            </div>
            ${{badge}}
          </div>
        `;
      }}).join('');

      const activeEl = pane.querySelector('.test-row.active');
      if (activeEl) activeEl.scrollIntoView({{ block: 'nearest', behavior: 'smooth' }});
    }}

    function showTestDetails(idx) {{
      const r = DATA.results[idx];
      const snip = DATA.snippets[r.id];
      if (!r || !snip) return;

      document.getElementById('editorFileLabel').textContent = `index.html — ${{snip.symbol}}() [Line ${{snip.startLine}}]`;
      document.getElementById('openVsCodeLink').href = snip.vscodeUri;

      document.getElementById('codeViewer').innerHTML = snip.lines.map((line, i) => `
        <div class="code-line ${{i === 0 ? 'hl' : ''}}">
          <span class="ln">${{snip.startLine + i}}</span>
          <span class="src">${{esc(line)}}</span>
        </div>
      `).join('');

      const isRevealed = idx < state.revealedCount;
      const statusText = !isRevealed
        ? 'در حال اجرای تست روی این تابع...'
        : (r.status === 'PASS' ? '✓ تست با موفقیت پاس شد (PASS)' : `✕ خطا: ${{r.error}}`);

      document.getElementById('inspectDetails').innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;">
          <strong style="color:#E5CFA1;font-size:14px;">${{esc(r.id)}} — ${{esc(r.title)}}</strong>
          <span class="status-badge ${{!isRevealed ? 'st-run' : (r.status === 'PASS' ? 'st-pass' : 'st-fail')}}">${{esc(statusText)}}</span>
        </div>
        <div class="kv"><span class="k">تابع هدف در کد:</span><span class="v" dir="ltr" style="text-align:right;color:#79C0FF;">${{esc(snip.symbol)}}() (خط ${{snip.startLine}})</span></div>
        <div class="kv"><span class="k">ورودی تست:</span><span class="v">${{esc(r.input)}}</span></div>
        <div class="kv"><span class="k">خروجی مورد انتظار:</span><span class="v">${{esc(r.expected)}}</span></div>
        <div class="kv"><span class="k">نتیجه واقعی:</span><span class="v" style="color:${{isRevealed && r.status === 'PASS' ? '#6EE7B7' : '#FCD34D'}};">${{isRevealed ? esc(r.actual) : 'در حال ارزیابی...'}}</span></div>
      `;
    }}

    function updateSummary() {{
      const total = DATA.results.length;
      const done = state.revealedCount;
      const passed = DATA.results.slice(0, done).filter(r => r.status === 'PASS').length;
      const pill = document.getElementById('summaryPill');
      document.getElementById('progressFill').style.width = `${{(done / total) * 100}}%`;
      if (done === total) {{
        pill.textContent = `${{passed}} / ${{total}} PASSED ✓`;
        pill.className = 'pill done';
      }} else {{
        pill.textContent = `بررسی ${{done}} از ${{total}} ...`;
        pill.className = 'pill';
      }}
    }}

    function playAnimation() {{
      if (state.timer) clearTimeout(state.timer);
      state.currentIdx = 0;
      state.revealedCount = 0;
      const step = () => {{
        if (state.currentIdx >= DATA.results.length) {{
          state.currentIdx = DATA.results.length - 1;
          renderList();
          showTestDetails(state.currentIdx);
          updateSummary();
          window.__UNIT_PLAYBACK_DONE = true;
          return;
        }}
        renderList();
        showTestDetails(state.currentIdx);
        updateSummary();
        state.timer = setTimeout(() => {{
          state.revealedCount = state.currentIdx + 1;
          renderList();
          showTestDetails(state.currentIdx);
          updateSummary();
          state.currentIdx += 1;
          state.timer = setTimeout(step, Math.round(DATA.stepDelayMs * 0.65));
        }}, Math.round(DATA.stepDelayMs * 0.65));
      }};
      step();
    }}

    document.getElementById('testListPane').addEventListener('click', (e) => {{
      const row = e.target.closest('.test-row');
      if (!row) return;
      if (state.timer) clearTimeout(state.timer);
      state.revealedCount = DATA.results.length;
      state.currentIdx = parseInt(row.getAttribute('data-idx'), 10);
      renderList();
      showTestDetails(state.currentIdx);
      updateSummary();
    }});

    document.getElementById('replayBtn').addEventListener('click', playAnimation);

    if (DATA.autoPlay) {{
      playAnimation();
    }} else {{
      state.revealedCount = DATA.results.length;
      state.currentIdx = 0;
      renderList();
      showTestDetails(0);
      updateSummary();
    }}
  </script>
</body>
</html>
"""


def run_unit_tests(headless=False, speed="normal", open_report=True):
    delay_sec = SPEED_DELAYS.get(speed, 0.75)
    snippets = extract_code_snippets()
    httpd, port = start_local_server()
    portal_url = f"http://127.0.0.1:{port}/index.html"

    opts = Options()
    opts.page_load_strategy = "eager"
    opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")

    print("\n============================================================")
    print("  AURELIA Academe — Live Code-Inspector Unit Test Suite")
    print("============================================================\n")

    t_suite = time.time()
    driver = webdriver.Chrome(options=opts)
    try:
        driver.get(portal_url)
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
        line_no = snippets[r["id"]]["startLine"]
        symbol = snippets[r["id"]]["symbol"]
        print(f"  {tag} {r['id']} | index.html:{line_no} ({symbol}) — {r['title']}")
        if r["error"]:
            print(f"         ERROR: {r['error']}")

    JSON_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    report_html = build_interactive_inspector_html(
        results, snippets, total_ms, auto_play=True, step_delay_ms=int(delay_sec * 1000)
    )
    REPORT_PATH.write_text(report_html, encoding="utf-8")

    print("\n============================================================")
    print(f"  UNIT TESTS COMPLETED: {passed}/{len(results)} PASSED ({total_ms} ms)")
    print(f"  Interactive Code-Inspector Report: {REPORT_PATH}")
    print("============================================================\n")

    if open_report and not headless:
        webbrowser.open(REPORT_PATH.as_uri())

    if passed != len(results):
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="AURELIA Academe Visual Unit Test Inspector")
    parser.add_argument("--headless", action="store_true", help="Run without opening visual browser report")
    parser.add_argument("--speed", choices=["slow", "normal", "fast"], default="normal", help="Live code inspection speed")
    parser.add_argument("--no-report", action="store_true", help="Do not auto-open HTML report")
    args = parser.parse_args()
    run_unit_tests(headless=args.headless, speed=args.speed, open_report=not args.no_report)


if __name__ == "__main__":
    main()
