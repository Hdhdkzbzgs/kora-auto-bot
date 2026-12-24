import requests
from bs4 import BeautifulSoup
import datetime
import re

BASE_URL = "https://kora-live-rwzz.arcada.app"
SOURCE_SCHEDULE = "https://usirtv.com"
SOURCE_STREAMS = "https://kora2goal.com"

def extract_stream_from_kora2goal(match_link, headers):
    try:
        res = requests.get(match_link, headers=headers)
        if res.status_code != 200:
            return ""
        soup = BeautifulSoup(res.text, 'html.parser')
        
        # البحث عن iframe أو رابط m3u8
        iframe = soup.find('iframe')
        if iframe and iframe.get('src'):
            src = iframe.get('src')
            if src.startswith('//'): src = 'https:' + src
            elif src.startswith('/'): src = SOURCE_STREAMS + src
            if 'kora2goal.com' not in src:
                return src

        m3u8_matches = re.findall(r'https?://[^\s<>"]+?\.m3u8[^\s<>"]*', res.text)
        if m3u8_matches:
            return m3u8_matches[0]

        return ""
    except:
        return ""

def sync_dual_sources():
    print("--- بدأ التزامن المزدوج الخارق (الجدول واللوغوهات من usirtv + الروابط من kora2goal) ---")
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://usirtv.com/"
    }

    try:
        # --- الخطوة 1: سحب الروابط من kora2goal.com ---
        print("📥 جاري سحب روابط البث من kora2goal.com...")
        stream_sources = []
        try:
            k2g_res = requests.get(SOURCE_STREAMS, headers={"User-Agent": headers["User-Agent"], "Referer": SOURCE_STREAMS})
            if k2g_res.status_code == 200:
                k2g_soup = BeautifulSoup(k2g_res.text, 'html.parser')
                for a in k2g_soup.find_all('a', href=True):
                    text = a.text.strip()
                    if 'مشاهدة' in text or 'مباراة' in text:
                        href = a['href']
                        if not href.startswith('http'):
                            href = SOURCE_STREAMS + href
                        
                        title = a.get('title', '') or text
                        stream_sources.append({'title': title, 'link': href})
        except Exception as e:
            print(f"⚠️ خطأ في سحب kora2goal: {e}")

        # --- الخطوة 2: سحب الجدول، التوقيت، واللوغوهات من usirtv.com ---
        print("📥 جاري سحب الجدول واللوغوهات من usirtv.com...")
        today_str = datetime.date.today().strftime("%Y-%m-%d")
        yesterday_str = (datetime.date.today() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
        tomorrow_str = (datetime.date.today() + datetime.timedelta(days=1)).strftime("%Y-%m-%d")

        pages_to_scrape = [
            (SOURCE_SCHEDULE, today_str),
            (f"{SOURCE_SCHEDULE}/yesterday", yesterday_str),
            (f"{SOURCE_SCHEDULE}/tomorrow", tomorrow_str)
        ]

        existing_matches = []
        try:
            res_man = requests.get(f"{BASE_URL}/api/manual-matches")
            existing_matches = res_man.json()
        except:
            pass

        total_cards = []
        for page_url, match_date in pages_to_scrape:
            try:
                res = requests.get(page_url, headers=headers)
                if res.status_code == 200:
                    soup = BeautifulSoup(res.text, 'html.parser')
                    cards = soup.find_all('a', class_='card')
                    if not cards:
                        cards = soup.select('.card')
                    for card in cards:
                        total_cards.append((card, match_date))
            except Exception as e:
                print(f"⚠️ خطأ في سحب الصفحة {page_url}: {e}")

        print(f"📌 إجمالي المباريات في usirtv: {len(total_cards)}")

        # --- الخطوة 3: المطابقة والدمج والإرسال ---
        for card, match_date in total_cards:
            tname_elements = card.select('.tname')
            if len(tname_elements) < 2:
                continue
            
            home = tname_elements[0].text.strip()
            away = tname_elements[1].text.strip()

            # استخراج اللوغوهات
            home_logo = ""
            away_logo = ""
            crest_images = card.select('img')
            if len(crest_images) >= 2:
                home_logo = crest_images[0].get('src', '')
                away_logo = crest_images[1].get('src', '')
                if home_logo and not home_logo.startswith('http'):
                    home_logo = SOURCE_SCHEDULE + home_logo
                if away_logo and not away_logo.startswith('http'):
                    away_logo = SOURCE_SCHEDULE + away_logo

            # استخراج التوقيت
            kick_element = card.select_one('.kick')
            kick_time = ""
            if kick_element and kick_element.has_attr('data-kickoff'):
                kick_time = kick_element['data-kickoff']
            
            if not kick_time:
                kick_time = f"{match_date}T18:00:00Z"

            # الحالة
            card_classes = card.get('class', [])
            status = "NS"
            if 'soon' in card_classes: status = "NS"
            elif 'live' in card_classes: status = "LIVE"
            elif 'finished' in card_classes: status = "FT"

            # البحث عن رابط البث المطابق في kora2goal
            stream_url = ""
            for ss in stream_sources:
                if home.lower() in ss['title'].lower() or away.lower() in ss['title'].lower():
                    stream_url = extract_stream_from_kora2goal(ss['link'], headers)
                    if stream_url:
                        break

            # التحقق هل المباراة موجودة مسبقاً لتجنب التكرار
            existing_match = None
            for em in existing_matches:
                if em['home_name'].lower() == home.lower() and em['away_name'].lower() == away.lower() and em.get('match_date') == match_date:
                    existing_match = em
                    break

            match_data = {
                "home_name": home,
                "home_logo": home_logo,
                "away_name": away,
                "away_logo": away_logo,
                "league_name": "مباريات اليوم",
                "league_logo": "",
                "match_time": kick_time,
                "match_date": match_date,
                "status": status,
                "direct_url": stream_url,
                "channel_ids": [],
                "hidden": False
            }

            if existing_match:
                match_data["id"] = existing_match["id"]
                requests.post(f"{BASE_URL}/api/manual-matches", json=match_data)
                print(f"   🔄 تحديث: {home} vs {away} (رابط البث: {'متوفر' if stream_url else 'غير متوفر'})")
            else:
                requests.post(f"{BASE_URL}/api/manual-matches", json=match_data)
                print(f"   ➕ إضافة جديدة: {home} vs {away} (رابط البث: {'متوفر' if stream_url else 'غير متوفر'})")

        print("--- تم التزامن المزدوج بنجاح ---")

    except Exception as e:
        print(f"❌ حدث خطأ عام في التزامن المزدوج: {e}")

if __name__ == "__main__":
    sync_dual_sources()
