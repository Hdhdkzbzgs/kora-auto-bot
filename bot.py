import requests
from bs4 import BeautifulSoup
import datetime
import re

BASE_URL = "https://kora-live-rwzz.arcada.app"
SOURCE_URL = "https://fabor-tv.vip"

def extract_fabor_stream(match_link, headers):
    try:
        match_page = requests.get(match_link, headers=headers)
        if match_page.status_code != 200:
            return ""
        soup = BeautifulSoup(match_page.text, 'html.parser')
        
        iframe = soup.find('iframe')
        if iframe and iframe.get('src'):
            src = iframe.get('src')
            if src.startswith('//'): src = 'https:' + src
            elif src.startswith('/'): src = SOURCE_URL + src
            return src

        m3u8_matches = re.findall(r'https?://[^\s<>"]+?\.m3u8[^\s<>"]*', match_page.text)
        if m3u8_matches:
            return m3u8_matches[0]

        links = soup.find_all('a', href=True)
        for a in links:
            href = a['href']
            if 'fabortv' in href or 'fabor-tv' in href or 'siiir' in href or '.m3u8' in href:
                return href

        return ""
    except:
        return ""

def sync_all_from_fabor():
    print("--- بدأ التزامن الشامل من fabor-tv.vip (الجدول، التوقيت، الحالات، والروابط) ---")
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://fabor-tv.vip/"
    }
    
    today_str = datetime.date.today().strftime("%Y-%m-%d")
    yesterday_str = (datetime.date.today() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    tomorrow_str = (datetime.date.today() + datetime.timedelta(days=1)).strftime("%Y-%m-%d")

    pages_to_scrape = [
        (SOURCE_URL, today_str),
        (f"{SOURCE_URL}/yesterday", yesterday_str),
        (f"{SOURCE_URL}/tomorrow", tomorrow_str)
    ]
    
    try:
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

        print(f"📌 إجمالي البطاقات المكتشفة في fabor-tv.vip: {len(total_cards)}")

        for card, match_date in total_cards:
            match_link = card.get('href', '')
            if match_link:
                if not match_link.startswith('http'):
                    match_link = SOURCE_URL + match_link
                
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
                        home_logo = SOURCE_URL + home_logo
                    if away_logo and not away_logo.startswith('http'):
                        away_logo = SOURCE_URL + away_logo

                # استخراج التوقيت الحقيقي
                kick_element = card.select_one('.kick')
                kick_time = ""
                if kick_element and kick_element.has_attr('data-kickoff'):
                    kick_time = kick_element['data-kickoff']
                
                if not kick_time:
                    if match_date == yesterday_str:
                        kick_time = f"{match_date}T14:00:00Z"
                    elif match_date == tomorrow_str:
                        kick_time = f"{match_date}T20:00:00Z"
                    else:
                        kick_time = f"{match_date}T18:00:00Z"

                # استخراج الحالة (قادمة، مباشرة، منتهية)
                card_classes = card.get('class', [])
                status = "NS"
                if 'soon' in card_classes: status = "NS"
                elif 'live' in card_classes: status = "LIVE"
                elif 'finished' in card_classes: status = "FT"

                # جلب رابط البث الحقيقي
                stream_url = extract_fabor_stream(match_link, headers)

                # منع التكرار والتحديث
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
                    "league_name": "فابور تيفي",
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
                    print(f"   🔄 تحديث: {home} vs {away} ({match_date} - {status})")
                else:
                    requests.post(f"{BASE_URL}/api/manual-matches", json=match_data)
                    print(f"   ➕ إضافة جديدة: {home} vs {away} ({match_date} - {status})")

        print("--- تم التزامن الشامل مع fabor-tv.vip بنجاح ---")

    except Exception as e:
        print(f"❌ حدث خطأ عام: {e}")

if __name__ == "__main__":
    sync_all_from_fabor()
