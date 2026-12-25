# -*- coding: utf-8 -*-
"""
🤖 KORA LIVE AUTO BOT
---------------------
المصدر: https://livekooray.net
الهدف:
  1) سحب مباريات الأمس + اليوم + الغد (الأسماء، الشعارات، التوقيت الحقيقي، الدوري)
     من موقع livekooray.net.
  2) إضافتها / تحديثها في موقع KORA LIVE بدون تكرار (حسب أسماء الفريقين + التاريخ).
  3) إرسال التوقيت الحقيقي 100% حتى يصنف الموقع المباريات بدقة:
       - مباريات الأمس والمنتهية = منتهية (وليس مباشر)
       - مباريات الغد = قادمة
       - المباريات الجارية = مباشر
  4) عندما تكون المباراة مباشرة، استخراج رابط المشغل الحقيقي القابل للتضمين (iframe)
     من سلسلة إعادة التوجيه: koraylive.kora-live.app -> n2.sirtv.info -> playerv5.php
     وإرساله لموقعك ليعمل البث داخل المشغل بدون رسالة "n'autorise pas la connexion".
  5) سحب النتائج (الأهداف) من بطاقات المصدر وإظهارها فـ الموقع (المنتهية والجارية).

المتطلبات (يثبتها GitHub Actions تلقائياً):
    pip install requests beautifulsoup4
"""

import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

try:
    from zoneinfo import ZoneInfo
    MOROCCO_TZ = ZoneInfo("Africa/Casablanca")
except Exception:
    # المغرب حالياً فـ توقيت غرينيتش (GMT / UTC+0)
    MOROCCO_TZ = timezone.utc

# ====================== الإعدادات ======================
BASE_URL = "BASE_URL = "https://kora-live-murex.vercel.app""   # رابط موقعك (بدله إذا غيرت الاستضافة)
SOURCE_URL = "https://livekooray.net"             # موقع المصدر
SOURCE_BASE = SOURCE_URL + "/"

DAY_FALLBACKS = {
    "yesterday": "https://livekooray.net/%d9%85%d8%a8%d8%a7%d8%b1%d9%8a%d8%a7%d8%aa-%d8%a7%d9%84%d8%a3%d9%85%d8%b3/",
    "today": "https://livekooray.net/today-matches/",
    "tomorrow": "https://livekooray.net/matches-tomorrow/",
}
DAY_LABELS = {"yesterday": "الأمس", "today": "اليوم", "tomorrow": "الغد"}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ar,fr;q=0.9,en;q=0.8",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


# ====================== أدوات مساعدة ======================
def log(msg):
    print(msg, flush=True)


def http_get(url, referer=None, tries=2, timeout=25):
    """جلب صفحة HTML كنص UTF-8 مع إعادة المحاولة عند الفشل."""
    if not url:
        return ""
    headers = {}
    if referer:
        headers["Referer"] = referer
    last_err = None
    for _ in range(tries):
        try:
            res = SESSION.get(url, headers=headers, timeout=timeout, allow_redirects=True)
            if res.status_code >= 400:
                last_err = f"HTTP {res.status_code}"
                continue
            return res.content.decode("utf-8", errors="replace")
        except Exception as exc:
            last_err = str(exc)
            time.sleep(1)
    log(f"   ⚠️ تعذّر جلب {url} ({last_err})")
    return ""


def http_json(method, url, payload=None, tries=2, timeout=30):
    """إرسال طلب JSON إلى API موقعك. يرجع (status_code, data)."""
    last_err = None
    for _ in range(tries):
        try:
            res = SESSION.request(method, url, json=payload, timeout=timeout)
            if res.status_code >= 400:
                last_err = f"HTTP {res.status_code}: {res.text[:200]}"
                continue
            try:
                return res.status_code, res.json()
            except Exception:
                return res.status_code, res.text
        except Exception as exc:
            last_err = str(exc)
            time.sleep(1)
    log(f"   ⚠️ فشل الاتصال بالـ API ({method} {url}): {last_err}")
    return None, None


def parse_kickoff(raw):
    """تحويل data-start مثل 2026-12-24 19:00:00+01:00 إلى datetime واعٍ بالمنطقة الزمنية."""
    if not raw:
        return None
    s = raw.strip().replace(" ", "T", 1)
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = None
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S"):
            try:
                dt = datetime.strptime(s, fmt)
                break
            except ValueError:
                dt = None
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=MOROCCO_TZ)
    return dt


def norm_name(name):
    """توحيد اسم الفريق للمقارنة ومنع التكرار."""
    name = (name or "").strip().lower()
    name = re.sub(r"[\u064B-\u0652\u0640]", "", name)   # إزالة التشكيل والتطويل
    name = re.sub(r"\s+", " ", name)
    return name


# ====================== سحب المصدر ======================
def get_day_urls():
    """استخراج روابط صفحات الأمس/اليوم/الغد من قائمة التبويبات في المصدر."""
    urls = {}
    html = http_get(SOURCE_URL + "/")
    if html:
        soup = BeautifulSoup(html, "html.parser")
        for key in ("yesterday", "today", "tomorrow"):
            a = soup.select_one(f".AY-Dtab li.{key} a[href]")
            if a and a.get("href"):
                urls[key] = urljoin(SOURCE_BASE, a.get("href"))
    for key, fallback in DAY_FALLBACKS.items():
        urls.setdefault(key, fallback)
    return urls


def scrape_cards(html):
    """استخراج المباريات من بطاقات div.AY_Match في صفحة مصدر."""
    soup = BeautifulSoup(html, "html.parser")
    results = []

    for card in soup.select("div.AY_Match"):
        classes = card.get("class") or []
        is_live = "live" in classes
        is_finished = "finished" in classes
        # البطاقات اللي فيها نتيجة ظاهرة (مباشر / منتهية / جارية)
        score_visible = (is_live or is_finished) and "not-started" not in classes

        # استخراج النتيجة (مثلاً 3 - 2) من بطاقة المصدر
        home_score = None
        away_score = None
        result_el = card.select_one(".MT_Result")
        if result_el:
            goals = result_el.select(".RS-goals")
            if len(goals) >= 2:
                try:
                    home_score = int(goals[0].get_text(strip=True))
                    away_score = int(goals[1].get_text(strip=True))
                except (TypeError, ValueError):
                    home_score = None
                    away_score = None

        home_block = card.select_one(".MT_Team.TM1") or card.select_one(".MT_Team:not(.TM2)")
        away_block = card.select_one(".MT_Team.TM2")

        def team_data(block):
            if not block:
                return "", ""
            name_el = block.select_one(".TM_Name")
            img_el = block.select_one(".TM_Logo img")
            name = name_el.get_text(" ", strip=True) if name_el else ""
            logo = ""
            if img_el:
                logo = (
                    img_el.get("src")
                    or img_el.get("data-src")
                    or img_el.get("data-lazy-src")
                    or ""
                ).strip()
                if logo:
                    logo = urljoin(SOURCE_BASE, logo)
            return name, logo

        home_name, home_logo = team_data(home_block)
        away_name, away_logo = team_data(away_block)
        if not home_name or not away_name:
            continue

        kickoff = parse_kickoff(card.get("data-start"))
        if kickoff is None:
            log(f"   ⚠️ تخطي مباراة بدون توقيت صحيح: {home_name} vs {away_name}")
            continue

        link_el = card.find("a", href=True)
        link = urljoin(SOURCE_BASE, link_el.get("href")) if link_el else ""

        tour_el = card.select_one(".TourName")
        league = tour_el.get_text(" ", strip=True) if tour_el else ""

        results.append({
            "home_name": home_name,
            "home_logo": home_logo,
            "away_name": away_name,
            "away_logo": away_logo,
            "league_name": league or "بطولة",
            "kickoff": kickoff,
            "match_time": kickoff.isoformat(),
            # تاريخ التبويب في موقعك يعتمد على التاريخ الميلادي UTC للانطلاق
            "match_date": kickoff.astimezone(timezone.utc).date().isoformat(),
            "is_live": is_live,
            "is_finished": is_finished,
            "score_visible": score_visible,
            "home_score": home_score,
            "away_score": away_score,
            "link": link,
            "card_id": card.get("id", ""),
        })

    return results


# ====================== استخراج رابط المشغل الحقيقي ======================
def parse_player_src(html, match_id):
    """استخراج رابط مشغل playerv5.php القابل للتضمين من صفحة المشغل."""
    if not html:
        return ""

    # 1) رابط كامل جاهز داخل الصفحة
    m = re.search(
        r"https?://[^\s'\"<>]+/playerv\d*\.php\?match=\d+[^\s'\"<>]*",
        html,
    )
    if m:
        return m.group(0).replace("&amp;", "&").rstrip(";,.")

    # 2) الصيغة المركبة: window.__playerSrc = 'https://.../playerv5.php?match=' + ... + '&key=...'
    base = re.search(
        r"__playerSrc\s*=\s*['\"](https?://[^'\"]+?\.php)\?match=",
        html,
    )
    key = re.search(
        r"__playerSrc[^;]*?[?&]key=([A-Za-z0-9]+)",
        html,
        re.S,
    )
    if base and key and match_id:
        return f"{base.group(1)}?match={match_id}&key={key.group(1)}"
    return ""


def resolve_from_redirector(url, referer=None):
    """
    تتبع سلسلة المشغل:
      https://koraylive.kora-live.app/?m=4804823
        -> JS redirect -> https://n2.sirtv.info/hard/...87351.html?match=4804823
        -> JS redirect -> https://n2.sirtv.info/hard/...87350.html?match=4804823
        -> window.__playerSrc = https://.../playerv5.php?match=...&key=...
    وإرجاع رابط playerv5.php فقط (لأنه الوحيد القابل للتضمين في iframe).
    """
    if not url:
        return ""
    html = http_get(url, referer=referer or SOURCE_BASE)
    if not html:
        return ""

    m = re.search(r"[?&](?:m|match)=(\d+)", url)
    match_id = m.group(1) if m else ""
    if not match_id:
        m2 = re.search(r"/(\d+)/?$", urlparse(url).path)
        match_id = m2.group(1) if m2 else ""

    direct = parse_player_src(html, match_id)
    if direct:
        return direct

    host_m = re.search(r"PLAYER_HOST\s*=\s*['\"]([^'\"]+)['\"]", html)
    if not host_m or not match_id:
        return ""

    host = host_m.group(1)

    pid = "87351"
    pid_m = re.search(r"var\s+pid\s*=\s*['\"]([A-Za-z0-9]+)['\"]", html)
    if pid_m:
        pid = pid_m.group(1)

    prefix_m = re.search(r"/hard/([A-Za-z0-9]+)['\"]\s*\+\s*pid", html)
    prefix = prefix_m.group(1) if prefix_m else "2908c7d4425d"

    current = f"https://{host}/hard/{prefix}{pid}.html?match={match_id}"

    for _ in range(4):
        page = http_get(current, referer=url)
        if not page:
            break

        found = parse_player_src(page, match_id)
        if found:
            return found

        nxt = None
        red = re.search(
            r"location\.replace\(\s*['\"]([^'\"]+?\.html)(?:\?[^'\"]*)?['\"]",
            page,
        )
        if red:
            nxt = urljoin(current, red.group(1))
        if not nxt:
            meta = re.search(
                r"http-equiv=['\"]refresh['\"][^>]*content=['\"][^'\"]*url=([^'\">\s]+)",
                page,
                re.I,
            )
            if meta:
                nxt = urljoin(current, meta.group(1))
        if not nxt:
            break
        if "?" not in nxt:
            nxt = f"{nxt}?match={match_id}"
        if nxt == current:
            break
        current = nxt

    return ""


def resolve_from_watch_page(url):
    """احتياط: إذا كانت بطاقة المباراة المباشرة تشير لصفحة مشاهدة داخلية، نجرب iframe أو AJAX load-match."""
    if not url:
        return ""
    html = http_get(url, referer=SOURCE_BASE)
    if not html:
        return ""

    soup = BeautifulSoup(html, "html.parser")
    for iframe in soup.find_all("iframe"):
        src = (iframe.get("src") or iframe.get("data-src") or "").strip()
        if not src:
            continue
        full = urljoin(url, src)
        if "/playerv" in full or "siiir" in full:
            return full
        resolved = resolve_from_redirector(full)
        if resolved:
            return resolved

    # البحث عن أزرار السيرفرات التي تستدعي YallaGetServer(id, live)
    calls = re.findall(r"YallaGetServer\(\s*(\d+)\s*,\s*(\d+)\s*\)", html)
    seen = set()
    for server_id, live_flag in calls:
        if (server_id, live_flag) in seen:
            continue
        seen.add((server_id, live_flag))
        try:
            res = SESSION.post(
                SOURCE_URL + "/wp-admin/admin-ajax.php",
                data={"id": server_id, "live": live_flag, "action": "load-match"},
                headers={"Referer": url, "X-Requested-With": "XMLHttpRequest"},
                timeout=25,
            )
            txt = res.content.decode("utf-8", errors="replace")
        except Exception as exc:
            log(f"   ⚠️ فشل طلب السيرفر من صفحة المشاهدة: {exc}")
            continue
        if not txt.strip():
            continue
        iframe_m = re.search(r"<iframe[^>]+src=['\"]([^'\"]+)['\"]", txt, re.I)
        if iframe_m:
            full = urljoin(url, iframe_m.group(1).replace("&amp;", "&"))
            if "/playerv" in full or "siiir" in full:
                return full
            resolved = resolve_from_redirector(full)
            if resolved:
                return resolved
            return full
        if txt.strip().startswith("http"):
            return txt.strip()
    return ""


def is_external_player_link(link):
    """هل الرابط يشير لصفحة مشغل خارجية (مثل koraylive.kora-live.app)؟"""
    if not link:
        return False
    host = urlparse(link).netloc.lower()
    if not host:
        return False
    return host != urlparse(SOURCE_URL).netloc.lower() and "livekooray" not in host


def is_embeddable(url):
    """التأكد أن رابط المشغل يفتح بشكل عادي وأنه لا يمنع التضمين في iframe."""
    if not url:
        return False
    try:
        res = SESSION.get(url, timeout=20, stream=True)
        ok_status = res.status_code == 200
        xfo = (res.headers.get("X-Frame-Options") or "").lower()
        csp = (res.headers.get("Content-Security-Policy") or "").lower()
        res.close()
    except Exception:
        return False
    if not ok_status:
        return False
    if "deny" in xfo or "sameorigin" in xfo:
        return False
    if "frame-ancestors" in csp and "frame-ancestors *" not in csp:
        return False
    return True


# ====================== نتائج المباريات (عرض النتيجة فـ الموقع) ======================
RESULTS_SLOT = "footer"
RESULTS_MARKER_START = "<!--KORA_SCORES_START-->"
RESULTS_MARKER_END = "<!--KORA_SCORES_END-->"

RESULTS_SCRIPT_TEMPLATE = r"""<script>
(function () {
  var RESULTS = __KORA_RESULTS__;
  if (!RESULTS || typeof RESULTS !== "object") return;
  function clean(s) {
    return (s || "").replace(/\s+/g, " ").trim();
  }
  var STATE = window.__koraScorePatcher || (window.__koraScorePatcher = { results: null, started: false });
  STATE.results = RESULTS;
  function patch() {
    var map = STATE.results || {};
    var rows = document.querySelectorAll("div.grid.grid-cols-3.items-center.gap-2");
    for (var i = 0; i < rows.length; i++) {
      var cols = rows[i].children;
      if (!cols || cols.length !== 3) continue;
      var homeEl = cols[0].querySelector("span");
      var awayEl = cols[2].querySelector("span");
      if (!homeEl || !awayEl) continue;
      var key = clean(homeEl.textContent) + "|" + clean(awayEl.textContent);
      if (!Object.prototype.hasOwnProperty.call(map, key)) continue;
      var score = map[key];
      var mid = cols[1];
      var box = null;
      for (var j = 0; j < mid.children.length; j++) {
        var ch = mid.children[j];
        if (ch.tagName !== "DIV") continue;
        var sp = ch.children;
        if (sp.length === 3 && sp[0].tagName === "SPAN" && sp[1].tagName === "SPAN" && sp[2].tagName === "SPAN" && clean(sp[1].textContent) === "-") {
          box = sp;
          break;
        }
      }
      if (!box) continue;
      var h = String(score[0]);
      var a = String(score[1]);
      if (clean(box[0].textContent) !== h) box[0].textContent = h;
      if (clean(box[2].textContent) !== a) box[2].textContent = a;
    }
  }
  if (STATE.started) {
    patch();
    return;
  }
  STATE.started = true;
  var timer = null;
  function schedule() {
    if (timer) return;
    timer = setTimeout(function () { timer = null; patch(); }, 60);
  }
  patch();
  if (window.MutationObserver) {
    new MutationObserver(schedule).observe(document.body, { childList: true, subtree: true, characterData: true });
  }
  setInterval(patch, 3000);
})();
</script>"""


def build_results_map(cards):
    """بناء خريطة النتائج: 'الفريق المستضيف|الفريق الضيف' -> [أهداف المستضيف، أهداف الضيف]."""
    results = {}
    for c in cards:
        if not c.get("score_visible"):
            continue
        hg, ag = c.get("home_score"), c.get("away_score")
        if hg is None or ag is None:
            continue
        key = f"{c['home_name'].strip()}|{c['away_name'].strip()}"
        results[key] = [int(hg), int(ag)]
    return results


def build_results_script(results_map):
    data = json.dumps(results_map, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return RESULTS_SCRIPT_TEMPLATE.replace("__KORA_RESULTS__", data)


def update_site_results(results_map):
    """
    الموقع ما كيقبلش النتائج ضمن /api/manual-matches (الحقول الزائدة كيتجاهلها)
    وكيعرض دائماً 0-0 للمباريات اليدوية. لهذا كنحقنو script صغير داخل خانة
    الإعلان footer (بلا ما نمسحو كود الإعلان الأصلي) كيصصح النتيجة فـ البطاقات.
    """
    if not results_map:
        log("ℹ️ ما كاين حتى نتيجة لتحيينها دابا")
        return False

    code, rows = http_json("GET", f"{BASE_URL}/api/ad-codes")
    if code != 200 or not isinstance(rows, list):
        log(f"   ⚠️ تعذّر جلب أكواد الإعلانات لتحيين النتائج (رد: {code})")
        return False

    row = next((r for r in rows if r.get("slot") == RESULTS_SLOT), None)
    if row is None:
        row = next(
            (r for r in rows if r.get("slot") in ("footer", "header", "below_days", "in_grid")),
            None,
        )
    if row is None:
        log("   ⚠️ ما لقيتش خانة مناسبة باش نحط فيها عرض النتائج")
        return False

    original = row.get("code") or ""
    marker_re = re.compile(
        r"\n?\s*" + re.escape(RESULTS_MARKER_START) + r".*?" + re.escape(RESULTS_MARKER_END) + r"\s*",
        re.S,
    )
    base_code = marker_re.sub("\n", original).rstrip()
    block = RESULTS_MARKER_START + "\n" + build_results_script(results_map) + "\n" + RESULTS_MARKER_END
    new_code = (base_code + "\n" + block + "\n") if base_code else (block + "\n")

    payload = {
        "slot": row.get("slot") or RESULTS_SLOT,
        "code": new_code,
        "active": True if row.get("active") is None else bool(row.get("active")),
    }
    code2, _ = http_json("POST", f"{BASE_URL}/api/ad-codes", payload)
    if code2 not in (200, 201):
        log(f"   ⚠️ فشل تحيين عرض النتائج فـ الموقع (رد: {code2})")
        return False
    log(f"   📊 تحيّن عرض النتائج فـ الموقع: {len(results_map)} مباراة")
    return True


# ====================== التزامن مع موقعك ======================
def main():
    log("=" * 62)
    log("🤖 بوت KORA LIVE — المصدر: livekooray.net")
    now_utc = datetime.now(timezone.utc)
    log(f"🕒 UTC: {now_utc.strftime('%Y-%m-%d %H:%M')} | المغرب: {now_utc.astimezone(MOROCCO_TZ).strftime('%Y-%m-%d %H:%M')}")
    log("=" * 62)

    # 1) جلب المباريات الموجودة حالياً في الموقع لمنع التكرار
    code, existing = http_json("GET", f"{BASE_URL}/api/manual-matches")
    if code is None or not isinstance(existing, list):
        log("❌ تعذّر جلب قائمة المباريات الحالية من الموقع. توقف البوت مؤقتاً لتجنب التكرار.")
        return
    log(f"📥 المباريات الموجودة في الموقع: {len(existing)}")

    existing_by_key = {}
    for m in existing:
        key = (norm_name(m.get("home_name")), norm_name(m.get("away_name")), m.get("match_date"))
        if key not in existing_by_key:
            existing_by_key[key] = m

    # 2) معرفة روابط صفحات الأيام من المصدر
    day_urls = get_day_urls()
    log("🔗 صفحات المصدر:")
    for key in ("yesterday", "today", "tomorrow"):
        log(f"   • {DAY_LABELS[key]}: {day_urls[key]}")

    # 3) سحب كل المباريات من الصفحات الثلاث
    scraped = []
    seen_keys = set()
    for key in ("yesterday", "today", "tomorrow"):
        html = http_get(day_urls[key], referer=SOURCE_BASE)
        if not html:
            continue
        cards = scrape_cards(html)
        log(f"📄 {DAY_LABELS[key]}: {len(cards)} مباريات")
        for card in cards:
            k = (norm_name(card["home_name"]), norm_name(card["away_name"]), card["match_date"])
            if k in seen_keys:
                continue
            seen_keys.add(k)
            scraped.append(card)

    log(f"📌 إجمالي المباريات الفريدة من المصدر: {len(scraped)}")
    log("-" * 62)

    added = updated = with_stream = failed = 0

    for card in scraped:
        home = card["home_name"]
        away = card["away_name"]
        label = f"{home} vs {away}"
        key = (norm_name(home), norm_name(away), card["match_date"])
        existing_match = existing_by_key.get(key)

        stream_url = ""

        if card["is_live"]:
            link = card["link"]
            if link and is_external_player_link(link):
                stream_url = resolve_from_redirector(link, referer=SOURCE_BASE)
            if not stream_url and link:
                stream_url = resolve_from_watch_page(link)
            if stream_url and not is_embeddable(stream_url):
                log(f"   ⚠️ رابط مشغل غير قابل للتضمين، تم تجاهله: {stream_url}")
                stream_url = ""
            if not stream_url and existing_match and existing_match.get("direct_url"):
                # لا تمسح رابطاً شغالاً بسبب خطأ مؤقت في السحب
                stream_url = existing_match.get("direct_url")
                log(f"   ♻️ الاحتفاظ برابط البث السابق لـ {label}")
        else:
            # احتياط: إذا ظهر رابط مشغل خارجي لمباراة قادمة جداً (ليست منتهية)
            link = card["link"]
            if link and is_external_player_link(link) and not card["is_finished"]:
                stream_url = resolve_from_redirector(link, referer=SOURCE_BASE)
                if stream_url and not is_embeddable(stream_url):
                    stream_url = ""

        status_str = "LIVE" if card["is_live"] else ("FT" if card["is_finished"] else "NS")
        payload = {
            "home_name": home,
            "home_logo": card["home_logo"],
            "away_name": away,
            "away_logo": card["away_logo"],
            "league_name": card["league_name"],
            "league_logo": "",
            "match_time": card["match_time"],
            "match_date": card["match_date"],
            "status": status_str,
            "channel_ids": [],
            "direct_url": stream_url,
        }

        if existing_match:
            payload["id"] = existing_match["id"]
            code, _ = http_json("POST", f"{BASE_URL}/api/manual-matches", payload)
            if code not in (200, 201):
                failed += 1
                log(f"   ❌ فشل تحديث: {label} (رد: {code})")
                continue
            match_id = existing_match["id"]
            updated += 1
            action = "تحديث"
        else:
            code, resp = http_json("POST", f"{BASE_URL}/api/manual-matches", payload)
            if code not in (200, 201) or not isinstance(resp, dict) or not resp.get("id"):
                failed += 1
                log(f"   ❌ فشل إضافة: {label} (رد: {code})")
                continue
            match_id = resp["id"]
            existing_by_key[key] = resp
            added += 1
            action = "إضافة"

        # مزامنة جدول الروابط (match-links) لنفس المباراة (يحدّث الرابط أو يمسحه عند الانتهاء)
        lc, _ = http_json("POST", f"{BASE_URL}/api/match-links", {
            "fixture_id": f"manual-{match_id}",
            "channel_ids": [],
            "direct_url": stream_url,
            "hidden": False,
        })
        if lc not in (200, 201):
            log(f"   ⚠️ تعذّر تحديث جدول الروابط لـ {label} (رد: {lc})")

        if stream_url:
            with_stream += 1

        ts = card["kickoff"].astimezone(MOROCCO_TZ).strftime("%Y-%m-%d %H:%M")
        state = "🔴 مباشر" if card["is_live"] else ("⚪ منتهية" if card["is_finished"] else "⏳ قادمة")
        score_txt = ""
        if card.get("score_visible") and card.get("home_score") is not None and card.get("away_score") is not None:
            score_txt = f" | النتيجة: {card['home_score']}-{card['away_score']}"
        icon = "🔄" if action == "تحديث" else "➕"
        log(f"   {icon} {action}: {label} | {ts} (المغرب) | {card['league_name']} | {state}{score_txt}")
        if stream_url:
            log(f"      📡 رابط البث: {stream_url}")

    # 4) إرسال النتائج لموقعك باش تبان فـ البطاقات (المنتهية والجارية)
    log("-" * 62)
    results_map = build_results_map(scraped)
    update_site_results(results_map)

    log("-" * 62)
    log(f"✅ انتهى البوت: أُضيف {added} | حُدّث {updated} | فيهم بث مباشر {with_stream} | فشل {failed}")
    log("=" * 62)


if __name__ == "__main__":
    main()
