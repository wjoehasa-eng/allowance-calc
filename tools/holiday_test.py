#!/usr/bin/env python3
"""공휴일 목록 검증 — 5/1(근로자의 날)·7/17(제헌절) 제외 확인

확인하는 것
  · 2026년 5월 근무일 19일 (주말 10 + 공휴일 2)
  · 2026년 7월 근무일 23일 (제헌절이 근무일로 계산)
  · 5/1이 근무일로 표시
  · 콘솔 오류 0
"""
import functools, http.server, os, re, socketserver, threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8162
BASE = f"http://127.0.0.1:{PORT}/"
fails = []


def check(c, m):
    print(("  ok   " if c else "  FAIL ") + m)
    if not c:
        fails.append(m)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Quiet, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def idx(title):
    mm = re.match(r"(\d{4})년 (\d{1,2})월", title)
    return int(mm.group(1)) * 12 + int(mm.group(2)) if mm else None


def goto_month(pg, want):
    target = idx(want)
    for _ in range(40):
        cur = idx(pg.inner_text("#month-title").strip())
        if cur == target:
            return True
        pg.click("#next-month" if cur is not None and cur < target else "#prev-month")
        pg.wait_for_timeout(120)
    return False


def cell_label(pg, m, d):
    return pg.evaluate("([m, d]) => { const c = document.querySelector(`#grid [aria-label^=\"${m}월 ${d}일\"]`); return c ? c.getAttribute('aria-label') : null; }", [m, d])


def main():
    httpd = serve()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR",
                                timezone_id="Asia/Seoul", service_workers="block")
            pg = ctx.new_page()
            errs = []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(BASE, wait_until="networkidle")
            pg.wait_for_timeout(400)

            check(goto_month(pg, "2026년 5월"), "2026년 5월로 이동")
            work = pg.inner_text("#work-days").strip()
            hol = pg.inner_text("#bd-holiday").strip()
            we = pg.inner_text("#bd-weekend").strip()
            check(work == "19", f"2026년 5월 근무일 19일 (실제 {work})")
            check(hol == "2", f"2026년 5월 공휴일 2일 — 5/5·5/25 대체 (실제 {hol})")
            l1 = cell_label(pg, 5, 1) or ""
            check("근무일" in l1 and "비근무" not in l1, f"5/1 근무일 표시: {l1}")
            l5 = cell_label(pg, 5, 5) or ""
            check("어린이날" in l5, f"5/5 어린이날 유지: {l5}")

            check(goto_month(pg, "2026년 7월"), "2026년 7월로 이동")
            work7 = pg.inner_text("#work-days").strip()
            hol7 = pg.inner_text("#bd-holiday").strip()
            check(work7 == "23", f"2026년 7월 근무일 23일 (실제 {work7})")
            check(hol7 == "0", f"2026년 7월 공휴일 0일 (실제 {hol7})")
            l17 = cell_label(pg, 7, 17) or ""
            check("근무일" in l17 and "비근무" not in l17, f"7/17 근무일 표시: {l17}")

            # 참고 연도 확인
            pg.goto(BASE, wait_until="networkidle")
            pg.wait_for_timeout(300)
            check(goto_month(pg, "2025년 7월"), "2025년 7월로 이동")
            l = cell_label(pg, 7, 17) or ""
            check("근무일" in l and "비근무" not in l, f"2025년 7/17 근무일 표시: {l}")

            check(not errs, f"콘솔 오류 0 {errs}")
            b.close()
    finally:
        httpd.shutdown()

    print()
    print("실패:", fails if fails else "없음")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
