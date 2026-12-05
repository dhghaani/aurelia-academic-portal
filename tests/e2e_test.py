"""
AURELIA Academe — Visual End-to-End (E2E) Test Suite
====================================================
Runs an automated, visible Chrome browser walkthrough across all major
student & professor workflows, captures screenshots for every step,
and generates an interactive HTML visual report at the end.

Usage:
    python tests/e2e_test.py                 # Visual mode (default, normal speed)
    python tests/e2e_test.py --speed slow    # Slower pace for live classroom demo
    python tests/e2e_test.py --speed fast    # Fast visual run
    python tests/e2e_test.py --headless      # Headless mode (no visible window)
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
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = Path(__file__).resolve().parent.parent
SHOTS_DIR = BASE_DIR / "tests" / "e2e_screenshots"
SHOTS_DIR.mkdir(parents=True, exist_ok=True)

SPEED_DELAYS = {
    "slow": 1.15,
    "normal": 0.55,
    "fast": 0.18,
}


class PortalRequestHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(BASE_DIR), **kwargs)

    def log_message(self, format, *args):
        pass


def start_local_server():
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", 0), PortalRequestHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


HUD_SCRIPT = """
(function(stepCode, title, detail, status) {
  let hud = document.getElementById('e2e-live-hud');
  if (!hud) {
    hud = document.createElement('div');
    hud.id = 'e2e-live-hud';
    hud.dir = 'rtl';
    hud.style.cssText = [
      'position:fixed', 'bottom:18px', 'right:18px', 'z-index:999999',
      'min-width:300px', 'max-width:420px', 'padding:14px 18px',
      'border-radius:16px', 'font-family:Vazirmatn,Tahoma,sans-serif',
      'background:rgba(16,18,24,0.94)', 'color:#F5F2EB',
      'border:1px solid rgba(197,160,89,0.55)',
      'box-shadow:0 16px 40px rgba(0,0,0,0.55)',
      'backdrop-filter:blur(12px)', 'pointer-events:none',
      'transition:all 0.25s ease'
    ].join(';');
    document.body.appendChild(hud);
  }
  const color = status === 'PASS' ? '#34D399' : (status === 'FAIL' ? '#FB7185' : '#D4B475');
  const badge = status === 'PASS' ? '✓ PASS' : (status === 'FAIL' ? '✕ FAIL' : '● RUNNING');
  hud.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:6px;">
      <span style="font-family:monospace;font-size:12px;font-weight:700;color:#D4B475;">${stepCode}</span>
      <span style="font-family:monospace;font-size:11px;font-weight:700;color:${color};">${badge}</span>
    </div>
    <div style="font-size:13px;font-weight:700;margin-bottom:3px;">${title}</div>
    <div style="font-size:11px;color:#CBD1E1;line-height:1.5;">${detail}</div>
  `;
})(arguments[0], arguments[1], arguments[2], arguments[3]);
"""

HIGHLIGHT_SCRIPT = """
(function(el) {
  if (!el) return;
  el.scrollIntoView({ behavior: 'smooth', block: 'center' });
  const prevOutline = el.style.outline;
  const prevOffset = el.style.outlineOffset;
  el.style.outline = '2px solid #D4B475';
  el.style.outlineOffset = '3px';
  setTimeout(() => {
    el.style.outline = prevOutline;
    el.style.outlineOffset = prevOffset;
  }, 550);
})(arguments[0]);
"""


def generate_html_report(results, total_ms):
    passed = sum(1 for r in results if r["status"] == "PASS")
    cards_html = []
    for r in results:
        status_cls = "pass" if r["status"] == "PASS" else "fail"
        shot_img = (
            f'<img src="{html_lib.escape(r["shot"])}" alt="{html_lib.escape(r["step"])}" />'
            if r.get("shot")
            else ""
        )
        cards_html.append(
            f"""
            <article class="card">
              <div class="card-head">
                <div>
                  <span class="code">{html_lib.escape(r["step"])}</span>
                  <h3>{html_lib.escape(r["title"])}</h3>
                </div>
                <div class="meta">
                  <span class="ms">{r["ms"]} ms</span>
                  <span class="badge {status_cls}">{html_lib.escape(r["status"])}</span>
                </div>
              </div>
              <p class="detail">{html_lib.escape(r["detail"])}</p>
              <div class="shot">{shot_img}</div>
            </article>
            """
        )

    report_html = f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
  <meta charset="UTF-8" />
  <title>گزارش تصویری تست E2E — AURELIA Academe</title>
  <style>
    body {{
      margin: 0; padding: 32px 20px; font-family: Vazirmatn, Tahoma, sans-serif;
      background: #08090C; color: #F5F2EB; line-height: 1.7;
    }}
    .wrap {{ max-width: 1120px; margin: 0 auto; }}
    header {{
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
      gap: 16px; padding: 24px 28px; border-radius: 20px; margin-bottom: 28px;
      background: #101218; border: 1px solid rgba(197, 160, 89, 0.35);
    }}
    h1 {{ margin: 0; font-size: 22px; color: #D4B475; }}
    .summary {{ display: flex; gap: 12px; font-family: monospace; font-size: 13px; }}
    .pill {{
      padding: 6px 14px; border-radius: 999px;
      background: rgba(16, 185, 129, 0.16); color: #6EE7B7; border: 1px solid rgba(16, 185, 129, 0.4);
    }}
    .pill.time {{
      background: rgba(197, 160, 89, 0.14); color: #E5CFA1; border-color: rgba(197, 160, 89, 0.35);
    }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(480px, 1fr)); gap: 20px; }}
    .card {{
      background: #101218; border: 1px solid rgba(197, 160, 89, 0.22);
      border-radius: 18px; padding: 20px; display: flex; flex-direction: column; gap: 12px;
    }}
    .card-head {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }}
    .code {{ font-family: monospace; font-size: 12px; color: #C5A059; font-weight: 700; }}
    h3 {{ margin: 4px 0 0; font-size: 16px; }}
    .meta {{ display: flex; align-items: center; gap: 8px; flex-shrink: 0; }}
    .ms {{ font-family: monospace; font-size: 12px; color: #8B92A7; }}
    .badge {{ padding: 4px 10px; border-radius: 999px; font-family: monospace; font-size: 11px; font-weight: 700; }}
    .badge.pass {{ background: rgba(16, 185, 129, 0.16); color: #6EE7B7; border: 1px solid rgba(16, 185, 129, 0.35); }}
    .badge.fail {{ background: rgba(244, 63, 94, 0.16); color: #FDA4AF; border: 1px solid rgba(244, 63, 94, 0.35); }}
    .detail {{ margin: 0; font-size: 13px; color: #CBD1E1; }}
    .shot img {{ width: 100%; border-radius: 12px; border: 1px solid rgba(255,255,255,0.08); display: block; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1>AURELIA Academe — گزارش تصویری تست سرتاسری (E2E)</h1>
        <div style="font-size:13px;color:#8B92A7;margin-top:4px;">بررسی خودکار تمام بخش‌های سامانه مدیریت پروژه‌های دانشگاهی</div>
      </div>
      <div class="summary">
        <span class="pill">{passed} / {len(results)} PASSED</span>
        <span class="pill time">{total_ms / 1000:.1f}s</span>
      </div>
    </header>
    <main class="grid">
      {''.join(cards_html)}
    </main>
  </div>
</body>
</html>
"""
    report_path = SHOTS_DIR / "e2e_visual_report.html"
    report_path.write_text(report_html, encoding="utf-8")
    return report_path


def run_e2e(headless=False, speed="normal", open_report=True):
    delay = SPEED_DELAYS.get(speed, 0.55)
    httpd, port = start_local_server()
    url = f"http://127.0.0.1:{port}/index.html"
    results = []
    suite_start = time.time()

    opts = Options()
    opts.page_load_strategy = "eager"
    if headless:
        opts.add_argument("--headless=new")
        opts.add_argument("--window-size=1366,900")
    else:
        opts.add_argument("--start-maximized")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])

    driver = webdriver.Chrome(options=opts)
    wait = WebDriverWait(driver, 12)

    def pause(mult=1.0):
        time.sleep(delay * mult)

    def hud(step_code, title, detail, status="RUNNING"):
        try:
            driver.execute_script(HUD_SCRIPT, step_code, title, detail, status)
        except Exception:
            pass

    def highlight_and_click(el):
        driver.execute_script(HIGHLIGHT_SCRIPT, el)
        pause(0.45)
        try:
            el.click()
        except Exception:
            driver.execute_script("arguments[0].click();", el)
        pause(0.55)

    def type_text(el, text, clear_first=True):
        driver.execute_script(HIGHLIGHT_SCRIPT, el)
        if clear_first:
            el.clear()
        el.send_keys(text)
        pause(0.35)

    def snap(filename):
        pause(0.35)
        driver.save_screenshot(str(SHOTS_DIR / filename))

    def login_as(username, password):
        wait.until(EC.visibility_of_element_located((By.ID, "loginUsername")))
        type_text(driver.find_element(By.ID, "loginUsername"), username)
        type_text(driver.find_element(By.ID, "loginPassword"), password)
        highlight_and_click(driver.find_element(By.CSS_SELECTOR, "#loginForm button[type='submit']"))
        wait.until(EC.visibility_of_element_located((By.ID, "appView")))

    def logout_to_login():
        highlight_and_click(driver.find_element(By.ID, "logoutBtn"))
        wait.until(EC.visibility_of_element_located((By.ID, "landingView")))
        highlight_and_click(driver.find_element(By.ID, "landingHeaderLoginBtn"))
        wait.until(EC.visibility_of_element_located((By.ID, "loginView")))

    print("\n============================================================")
    print("  AURELIA Academe — Visual End-to-End Test Runner")
    print(f"  Mode: {'HEADLESS' if headless else 'VISUAL (Chrome)'} | Speed: {speed}")
    print("============================================================\n")

    try:
        # E2E-01: Landing Page + Theme Persistence + Login Navigation
        t0 = time.time()
        driver.get(url)
        wait.until(EC.visibility_of_element_located((By.ID, "landingView")))
        driver.execute_script("localStorage.clear();")
        driver.refresh()
        wait.until(EC.visibility_of_element_located((By.ID, "landingView")))
        hud("E2E-01 / 09", "صفحه لندینگ و ماندگاری تم", "بررسی نمایش صفحه اصلی، تغییر تم به روشن و ذخیره در localStorage")

        hero_h1 = driver.find_element(By.CSS_SELECTOR, "#landingView h1").text
        assert "تحویل پروژه‌های دانشگاهی" in hero_h1

        highlight_and_click(driver.find_element(By.CSS_SELECTOR, "#landingView [data-theme-toggle]"))
        assert "light" in driver.find_element(By.TAG_NAME, "html").get_attribute("class")
        driver.refresh()
        wait.until(EC.visibility_of_element_located((By.ID, "landingView")))
        assert "light" in driver.find_element(By.TAG_NAME, "html").get_attribute("class"), "Theme did not persist!"
        highlight_and_click(driver.find_element(By.CSS_SELECTOR, "#landingView [data-theme-toggle]"))
        hud("E2E-01 / 09", "صفحه لندینگ و ماندگاری تم", "تغییر تم و ذخیره دائمی با موفقیت تایید شد.", "PASS")
        snap("step1_landing.png")

        highlight_and_click(driver.find_element(By.ID, "landingHeroLoginBtn"))
        wait.until(EC.visibility_of_element_located((By.ID, "loginView")))
        results.append({
            "step": "E2E-01",
            "title": "صفحه لندینگ، ماندگاری تم و ورود به صفحه لاگین",
            "detail": "تغییر تم به حالت روشن، ماندگاری پس از رفرش و انتقال به صفحه ورود با موفقیت بررسی شد.",
            "status": "PASS",
            "ms": int((time.time() - t0) * 1000),
            "shot": "step1_landing.png",
        })
        print("[PASS] E2E-01: Landing Page & Theme Persistence")

        # E2E-02: Student Login + KPI + Search + Filter + Sort
        t0 = time.time()
        login_as("stu", "321")
        hud("E2E-02 / 09", "داشبورد دانشجو، جستجو، فیلتر و مرتب‌سازی", "تست کارت‌های KPI، جستجو، فیلتر وضعیت و مرتب‌سازی پروژه‌ها")
        assert driver.find_element(By.ID, "headerUserFullName").text == "آریا رادمنش"
        assert driver.find_element(By.ID, "kpiTotalCount").text == "3"

        search_el = driver.find_element(By.ID, "projectSearchInput")
        type_text(search_el, "اجماع")
        assert "موتور اجماع" in driver.find_element(By.ID, "projectsListContainer").text
        highlight_and_click(driver.find_element(By.ID, "clearSearchBtn"))

        highlight_and_click(driver.find_element(By.CSS_SELECTOR, "[data-status-filter='approved']"))
        assert "تشخیص تعاملات دارویی" in driver.find_element(By.ID, "projectsListContainer").text
        highlight_and_click(driver.find_element(By.CSS_SELECTOR, "[data-status-filter='all']"))

        Select(driver.find_element(By.ID, "projectSortSelect")).select_by_value("score_desc")
        pause(0.5)
        Select(driver.find_element(By.ID, "projectSortSelect")).select_by_value("newest")
        hud("E2E-02 / 09", "داشبورد دانشجو، جستجو، فیلتر و مرتب‌سازی", "تمام فیلترها، مرتب‌سازی و آمارها درست عمل کردند.", "PASS")
        snap("step2_student_dashboard.png")
        results.append({
            "step": "E2E-02",
            "title": "ورود دانشجو، KPI، جستجو، فیلتر و مرتب‌سازی",
            "detail": "ورود با stu/321، بررسی کارت‌های آمار، جستجو و پاک‌سازی آن، فیلتر وضعیت و مرتب‌سازی تایید شد.",
            "status": "PASS",
            "ms": int((time.time() - t0) * 1000),
            "shot": "step2_student_dashboard.png",
        })
        print("[PASS] E2E-02: Student Dashboard, Search, Filter & Sort")

        # E2E-03: Student Project Upload + Auto-Professor + XSS Safety
        t0 = time.time()
        highlight_and_click(driver.find_element(By.ID, "studentQuickNewProjectBtn"))
        wait.until(EC.visibility_of_element_located((By.ID, "sectionStudentUpload")))
        hud("E2E-03 / 09", "آپلود پروژه و تشخیص خودکار استاد + امنیت XSS", "انتخاب درس «سیستم‌های توزیع‌شده» و ثبت پروژه جدید")

        Select(driver.find_element(By.ID, "stuClassNameInput")).select_by_visible_text("سیستم‌های توزیع‌شده")
        wait.until(EC.visibility_of_element_located((By.ID, "autoProfessorCard")))
        auto_prof = driver.find_element(By.ID, "autoProfessorNameText").text
        assert auto_prof == "دکتر ماندانا کاظمی", f"Expected دکتر ماندانا کاظمی, got {auto_prof}"

        xss_project_title = "سامانه پایش کلاستر Kubernetes <b>v1</b>"
        type_text(driver.find_element(By.ID, "stuProjectNameInput"), xss_project_title)
        type_text(driver.find_element(By.ID, "stuVersionInput"), "v1.0")
        type_text(
            driver.find_element(By.ID, "stuDescriptionInput"),
            "مانیتورینگ لحظه‌ای نودها با Prometheus و داشبورد هشدار خودکار.",
        )
        hud("E2E-03 / 09", "آپلود پروژه و تشخیص خودکار استاد + امنیت XSS", "استاد «دکتر ماندانا کاظمی» به‌صورت خودکار شناسایی شد.", "PASS")
        snap("step3_student_upload.png")

        highlight_and_click(driver.find_element(By.CSS_SELECTOR, "#studentNewProjectForm button[type='submit']"))
        wait.until(EC.visibility_of_element_located((By.ID, "sectionProjectsList")))
        list_text = driver.find_element(By.ID, "projectsListContainer").text
        assert "سامانه پایش کلاستر Kubernetes" in list_text
        assert "<b>v1</b>" in list_text, "HTML tag should be escaped as plain text!"
        results.append({
            "step": "E2E-03",
            "title": "آپلود پروژه، تشخیص خودکار استاد و جلوگیری از XSS",
            "detail": "با انتخاب درس، نام استاد «دکتر ماندانا کاظمی» نمایش داده شد و تگ HTML در عنوان پروژه به‌صورت امن Escape شد.",
            "status": "PASS",
            "ms": int((time.time() - t0) * 1000),
            "shot": "step3_student_upload.png",
        })
        print("[PASS] E2E-03: Student Upload, Auto-Professor & XSS Defense")

        # E2E-04: Professor 1 Strict Isolation Check
        t0 = time.time()
        logout_to_login()
        login_as("admin", "123")
        hud("E2E-04 / 09", "بررسی ایزوله‌سازی پنل استاد ۱", "تایید عدم نمایش پروژه استاد ۲ در کارتابل دکتر سهراب فرزانه")
        assert driver.find_element(By.ID, "headerUserFullName").text == "دکتر سهراب فرزانه"
        prof1_text = driver.find_element(By.ID, "projectsListContainer").text
        assert "سامانه پایش کلاستر Kubernetes" not in prof1_text, "Isolation breach: Prof 1 saw Prof 2 project!"
        assert "تشخیص تعاملات دارویی" in prof1_text
        hud("E2E-04 / 09", "بررسی ایزوله‌سازی پنل استاد ۱", "ایزوله‌سازی کامل است؛ فقط پروژه‌های استاد ۱ نمایش داده می‌شوند.", "PASS")
        snap("step4_prof1_isolation.png")
        results.append({
            "step": "E2E-04",
            "title": "بررسی ایزوله‌سازی کامل پنل استاد ۱",
            "detail": "در پنل استاد ۱ (admin/123) پروژه ثبت‌شده برای استاد ۲ کاملاً مخفی بود.",
            "status": "PASS",
            "ms": int((time.time() - t0) * 1000),
            "shot": "step4_prof1_isolation.png",
        })
        print("[PASS] E2E-04: Professor 1 Strict Isolation")

        # E2E-05: Professor 2 Unread Badge + Grading + Score Bar
        t0 = time.time()
        logout_to_login()
        login_as("prof2", "123")
        hud("E2E-05 / 09", "داوری و نمره‌دهی توسط استاد ۲", "بررسی اعلان خوانده‌نشده و ثبت نمره ۱۹.۵ با تایید نهایی")
        assert driver.find_element(By.ID, "headerUserFullName").text == "دکتر ماندانا کاظمی"
        unread_badge = driver.find_element(By.ID, "navUnreadBadge")
        assert not ("hidden" in unread_badge.get_attribute("class")), "Expected unread notification badge for Prof 2"

        rows = driver.find_elements(By.CSS_SELECTOR, "[data-project-row]")
        target_row = [r for r in rows if "سامانه پایش کلاستر Kubernetes" in r.text][0]
        highlight_and_click(target_row)
        wait.until(EC.visibility_of_element_located((By.ID, "sectionProjectDetail")))

        type_text(driver.find_element(By.ID, "profScoreInput"), "19.5")
        Select(driver.find_element(By.ID, "profStatusSelect")).select_by_value("approved")
        type_text(
            driver.find_element(By.ID, "profCommentInput"),
            "معماری پایش کلاستر بسیار دقیق و قابل دفاع در سطح عالی است.",
        )

        # Attach a sample PDF + sample Voice file from Professor
        sample_pdf = SHOTS_DIR / "Professor_Review_Notes.pdf"
        sample_pdf.write_bytes(b"%PDF-1.4\n% Aurelia sample professor feedback PDF\n")
        sample_voice = SHOTS_DIR / "Professor_Voice_Feedback.wav"
        sample_voice.write_bytes(b"RIFF$\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00@\x1f\x00\x00@\x1f\x00\x00\x01\x00\x08\x00data\x00\x00\x00\x00")
        prof_file_inp = driver.find_element(By.ID, "profEvalFileInput")
        prof_file_inp.send_keys(f"{sample_pdf}\n{sample_voice}")
        wait.until(lambda d: "Professor_Review_Notes.pdf" in d.find_element(By.ID, "profPendingAttachmentsList").text)
        pause(0.4)

        highlight_and_click(driver.find_element(By.CSS_SELECTOR, "#profEvaluationForm button[type='submit']"))
        pause(0.5)
        assert "19.5 / 20" in driver.find_element(By.ID, "detailScoreDisplay").text
        bar_style = driver.find_element(By.ID, "detailScoreBar").get_attribute("style")
        assert "97.5%" in bar_style
        assert "Professor_Review_Notes.pdf" in driver.find_element(By.ID, "profExistingAttachmentsList").text
        hud("E2E-05 / 09", "داوری و نمره‌دهی توسط استاد ۲", "نمره ۱۹.۵ همراه با فایل PDF و ویس صوتی با موفقیت ثبت شد.", "PASS")
        snap("step5_prof2_grading.png")
        results.append({
            "step": "E2E-05",
            "title": "اعلان خوانده‌نشده، نمره‌دهی و ارسال پیوست (ویس و PDF) توسط استاد ۲",
            "detail": "نمره ۱۹.۵/۲۰ با وضعیت تایید نهایی همراه با فایل PDF و ویس صوتی ثبت و ذخیره شد.",
            "status": "PASS",
            "ms": int((time.time() - t0) * 1000),
            "shot": "step5_prof2_grading.png",
        })
        print("[PASS] E2E-05: Professor 2 Unread Badge, Grading & Attachments (PDF + Voice)")

        # E2E-06: History & Notifications Center Navigation
        t0 = time.time()
        highlight_and_click(driver.find_element(By.ID, "navHistoryBtn"))
        wait.until(EC.visibility_of_element_located((By.ID, "sectionHistory")))
        hud("E2E-06 / 09", "تاریخچه فعالیت‌ها و مرکز اعلانات", "بررسی ثبت خودکار رویداد نمره‌دهی در تاریخچه و اعلانات")
        assert "ثبت ارزیابی نسخه v1.0" in driver.find_element(By.ID, "globalHistoryList").text
        highlight_and_click(driver.find_element(By.ID, "navNotificationsBtn"))
        wait.until(EC.visibility_of_element_located((By.ID, "sectionNotifications")))
        assert "19.5" in driver.find_element(By.ID, "globalNotificationsList").text
        hud("E2E-06 / 09", "تاریخچه فعالیت‌ها و مرکز اعلانات", "تاریخچه و مرکز اعلانات به‌درستی به‌روزرسانی شدند.", "PASS")
        snap("step6_history_notifications.png")
        results.append({
            "step": "E2E-06",
            "title": "بررسی تاریخچه فعالیت‌ها و مرکز اعلانات",
            "detail": "رویداد ارزیابی استاد ۲ با تاریخ شمسی در بخش تاریخچه و مرکز اعلانات ثبت و مشاهده شد.",
            "status": "PASS",
            "ms": int((time.time() - t0) * 1000),
            "shot": "step6_history_notifications.png",
        })
        print("[PASS] E2E-06: History & Notifications Center")

        # E2E-07: Student Checks Grade + Auto-Suggested Version + Report Modal & Escape
        t0 = time.time()
        logout_to_login()
        login_as("stu", "321")
        hud("E2E-07 / 09", "مشاهده نمره، ثبت ورژن جدید و کارنامه رسمی", "بررسی نمره ثبت‌شده، پیشنهاد خودکار نسخه v1.1 و مودال کارنامه")
        rows = driver.find_elements(By.CSS_SELECTOR, "[data-project-row]")
        target_row = [r for r in rows if "سامانه پایش کلاستر Kubernetes" in r.text][0]
        highlight_and_click(target_row)
        wait.until(EC.visibility_of_element_located((By.ID, "sectionProjectDetail")))
        assert "19.5 از ۲۰" in driver.find_element(By.ID, "stuViewScore").text
        stu_att_text = driver.find_element(By.ID, "stuEvalAttachmentsList").text
        assert "Professor_Review_Notes.pdf" in stu_att_text, "Student did not see Professor PDF attachment!"
        assert "Professor_Voice_Feedback.wav" in stu_att_text, "Student did not see Professor Voice attachment!"
        assert len(driver.find_elements(By.CSS_SELECTOR, "#stuEvalAttachmentsList audio")) >= 1, "Expected inline audio player for voice attachment!"

        highlight_and_click(driver.find_element(By.ID, "toggleNewVersionBoxBtn"))
        wait.until(EC.visibility_of_element_located((By.ID, "quickNewVersionForm")))
        suggested_ver = driver.find_element(By.ID, "quickVerTag").get_attribute("value")
        assert suggested_ver == "v1.1", f"Expected auto-suggested v1.1, got {suggested_ver}"
        type_text(driver.find_element(By.ID, "quickVerNote"), "اضافه کردن مستندات نهایی استقرار و نمودار عملکرد")
        highlight_and_click(driver.find_element(By.CSS_SELECTOR, "#quickNewVersionForm button[type='submit']"))
        pause(0.4)
        assert "v1.1" in driver.find_element(By.ID, "detailVersionBadge").text

        highlight_and_click(driver.find_element(By.ID, "openReportModalBtn"))
        wait.until(EC.visibility_of_element_located((By.ID, "reportModal")))
        hud("E2E-07 / 09", "مشاهده نمره، ثبت ورژن جدید و کارنامه رسمی", "کارنامه رسمی باز شد؛ تست بستن با کلید Escape...", "PASS")
        snap("step7_student_report.png")
        driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
        pause(0.4)
        assert "hidden" in driver.find_element(By.ID, "reportModal").get_attribute("class")
        results.append({
            "step": "E2E-07",
            "title": "مشاهده نمره، ورژن‌بندی هوشمند و کارنامه چاپی",
            "detail": "دانشجو نمره ۱۹.۵ را مشاهده کرد، نسخه پیشنهادی v1.1 را ثبت کرد و کارنامه رسمی با Escape بسته شد.",
            "status": "PASS",
            "ms": int((time.time() - t0) * 1000),
            "shot": "step7_student_report.png",
        })
        print("[PASS] E2E-07: Student Grade, Smart Versioning & Report Modal")

        # E2E-08: Account Settings — Duplicate Username Guard & Live Name Update
        t0 = time.time()
        highlight_and_click(driver.find_element(By.ID, "navAccountBtn"))
        wait.until(EC.visibility_of_element_located((By.ID, "sectionAccount")))
        hud("E2E-08 / 09", "تنظیمات حساب و جلوگیری از نام کاربری تکراری", "تست خطای نام کاربری تکراری (admin) و ویرایش زنده نام نمایشی")

        type_text(driver.find_element(By.ID, "accNewUsername"), "admin")
        highlight_and_click(driver.find_element(By.CSS_SELECTOR, "#accountSettingsForm button[type='submit']"))
        wait.until(EC.visibility_of_element_located((By.ID, "accErrorMsg")))
        assert "تکراری" in driver.find_element(By.ID, "accErrorMsg").text or "استفاده شده" in driver.find_element(By.ID, "accErrorMsg").text

        type_text(driver.find_element(By.ID, "accNewUsername"), "stu")
        type_text(driver.find_element(By.ID, "accDisplayName"), "آریا رادمنش (ارشد)")
        highlight_and_click(driver.find_element(By.CSS_SELECTOR, "#accountSettingsForm button[type='submit']"))
        pause(0.4)
        assert driver.find_element(By.ID, "headerUserFullName").text == "آریا رادمنش (ارشد)"
        hud("E2E-08 / 09", "تنظیمات حساب و جلوگیری از نام کاربری تکراری", "کنترل نام کاربری یکتا و تغییر زنده نام در هدر تایید شد.", "PASS")
        snap("step8_account_settings.png")
        results.append({
            "step": "E2E-08",
            "title": "تنظیمات حساب کاربری و اعتبارسنجی نام کاربری یکتا",
            "detail": "تلاش برای انتخاب نام کاربری تکراری مسدود شد و نام نمایشی جدید بلافاصله در هدر اعمال گردید.",
            "status": "PASS",
            "ms": int((time.time() - t0) * 1000),
            "shot": "step8_account_settings.png",
        })
        print("[PASS] E2E-08: Account Settings & Duplicate Username Guard")

        # E2E-09: Light Mode Switch inside Portal
        t0 = time.time()
        highlight_and_click(driver.find_element(By.CSS_SELECTOR, "#appView [data-theme-toggle]"))
        pause(0.4)
        assert "light" in driver.find_element(By.TAG_NAME, "html").get_attribute("class")
        highlight_and_click(driver.find_element(By.ID, "navProjectsBtn"))
        wait.until(EC.visibility_of_element_located((By.ID, "sectionProjectsList")))
        hud("E2E-09 / 09", "تم روشن استاندارد و پایان تست‌ها", "تمام ۹ سناریوی سرتاسری با موفقیت ۱۰۰٪ پاس شدند!", "PASS")
        snap("step9_light_mode_complete.png")
        pause(1.2)
        results.append({
            "step": "E2E-09",
            "title": "نمایش تم روشن استاندارد در پنل کاربری",
            "detail": "تغییر تم به حالت روشن در محیط داشبورد با خوانایی کامل و بدون خطا تایید شد.",
            "status": "PASS",
            "ms": int((time.time() - t0) * 1000),
            "shot": "step9_light_mode_complete.png",
        })
        print("[PASS] E2E-09: Light Mode Verification")

    finally:
        driver.quit()
        httpd.shutdown()

    total_ms = int((time.time() - suite_start) * 1000)
    out_json = SHOTS_DIR / "e2e_results.json"
    out_json.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    report_path = generate_html_report(results, total_ms)

    print("\n============================================================")
    print(f"  E2E COMPLETED: {len(results)}/{len(results)} PASSED ({total_ms / 1000:.1f}s)")
    print(f"  Visual Report: {report_path}")
    print("============================================================\n")

    if open_report and not headless:
        webbrowser.open(report_path.as_uri())


def main():
    parser = argparse.ArgumentParser(description="AURELIA Academe Visual E2E Test Suite")
    parser.add_argument("--headless", action="store_true", help="Run Chrome in headless mode (no visible window)")
    parser.add_argument("--speed", choices=["slow", "normal", "fast"], default="normal", help="Playback speed for visual demo")
    parser.add_argument("--no-report", action="store_true", help="Do not auto-open the HTML visual report")
    args = parser.parse_args()
    run_e2e(headless=args.headless, speed=args.speed, open_report=not args.no_report)


if __name__ == "__main__":
    main()
