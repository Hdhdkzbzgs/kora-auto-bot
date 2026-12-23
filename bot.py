import requests
from bs4 import BeautifulSoup
import datetime

BASE_URL = "https://kora-live-rwzz.arcada.app"
SOURCE_URL = "https://usirtv.com"

def update_matches():
    print("--- بدأ تشغيل بوت تحديث المباريات الذكي ---")
    
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    fixtures_url = f"{BASE_URL}/api/fixtures?date={today}"
    
    try:
        # 1. جلب مباريات موقعك
        response = requests.get(fixtures_url)
        data = response.json()
        matches = data.get("response", [])
        print(f"تم العثور على {len(matches)} مباراة في موقعك اليوم.")

        # 2. جلب صفحة موقع المصدر usirtv.com
        src_response = requests.get(SOURCE_URL, headers={"User-Agent": "Mozilla/5.0"})
        src_soup = BeautifulSoup(src_response.text, 'html.parser')
        
        source_cards = src_soup.select('.card')
        print(f"تم العثور على {len(source_cards)} مباراة في موقع المصدر.")

        # استخراج روابط المصدر وتخزينها
        source_matches = []
        for card in source_cards:
            match_link = card.get('href', '')
            if match_link:
                if not match_link.startswith('http'):
                    match_link = SOURCE_URL + match_link
                
                tname_elements = card.select('.tname')
                if len(tname_elements) >= 2:
                    home = tname_elements[0].text.strip()
                    away = tname_elements[1].text.strip()
                    source_matches.append({'home': home, 'away': away, 'link': match_link})

        print(f"تم تحليل {len(source_matches)} مباراة من المصدر بنجاح.")

        # 3. المطابقة والتحديث
        for match in matches:
            fixture_id = str(match['fixture']['id'])
            home_team = match['teams']['home']['name']
            away_team = match['teams']['away']['name']
            
            print(f"جاري مطابقة: {home_team} ضد {away_team}")
            
            matched_stream_url = ""
            for sm in source_matches:
                # مطابقة أسماء الفرق
                if (home_team.lower() in sm['home'].lower() or sm['home'].lower() in home_team.lower()) and \
                   (away_team.lower() in sm['away'].lower() or sm['away'].lower() in away_team.lower()):
                    
                    try:
                        match_page = requests.get(sm['link'], headers={"User-Agent": "Mozilla/5.0"})
                        match_soup = BeautifulSoup(match_page.text, 'html.parser')
                        
                        iframe = match_soup.find('iframe')
                        if iframe and iframe.get('src'):
                            matched_stream_url = iframe.get('src')
                        else:
                            matched_stream_url = sm['link']
                    except Exception as e:
                        print(f"خطأ في جلب صفحة المباراة من المصدر: {e}")
                    break

            if matched_stream_url:
                print(f"✅ وجدنا رابط للمباراة {home_team} vs {away_team}: {matched_stream_url}")
                
                payload = {
                    "fixture_id": fixture_id,
                    "channel_ids": [],
                    "direct_url": matched_stream_url,
                    "hidden": False
                }
                update_res = requests.post(f"{BASE_URL}/api/match-links", json=payload)
                print(f"📡 رد الموقع: {update_res.status_code}")
            else:
                print(f"⏳ لم يتم العثور على رابط مباشر بعد لـ {home_team} vs {away_team}")

    except Exception as e:
        print(f"حدث خطأ عام: {e}")

if __name__ == "__main__":
    update_matches()
