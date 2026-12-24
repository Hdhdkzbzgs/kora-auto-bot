import requests
from bs4 import BeautifulSoup
import datetime

BASE_URL = "https://kora-live-rwzz.arcada.app"
SOURCE_URL = "https://usirtv.com"

def update_matches():
    print("--- بدأ تشغيل بوت تحديث روابط البث (بدون تكرار) ---")
    
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    fixtures_url = f"{BASE_URL}/api/fixtures?date={today}"
    manual_url = f"{BASE_URL}/api/manual-matches"
    
    try:
        all_matches = []
        
        # 1. جلب المباريات الرسمية من موقعك
        try:
            res_fix = requests.get(fixtures_url)
            fix_data = res_fix.json().get("response", [])
            for f in fix_data:
                all_matches.append({
                    "id": str(f['fixture']['id']),
                    "home": f['teams']['home']['name'],
                    "away": f['teams']['away']['name']
                })
        except:
            pass

        # 2. جلب المباريات اليدوية من موقعك
        try:
            res_man = requests.get(manual_url)
            man_data = res_man.json()
            for m in man_data:
                all_matches.append({
                    "id": f"manual-{m['id']}",
                    "home": m['home_name'],
                    "away": m['away_name']
                })
        except:
            pass

        print(f"📌 عدد المباريات في موقعك اليوم: {len(all_matches)}")

        # 3. جلب موقع المصدر usirtv.com
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Referer": "https://usirtv.com/"
        }
        src_response = requests.get(SOURCE_URL, headers=headers)
        src_soup = BeautifulSoup(src_response.text, 'html.parser')
        
        source_cards = src_soup.find_all('a', class_='card')
        if not source_cards:
            source_cards = src_soup.select('.card')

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
                    source_matches.append({
                        'home': home, 
                        'away': away, 
                        'link': match_link
                    })

        # 4. مطابقة وتحديث روابط البث فقط (بدون المساس بالجدول أو التوقيت)
        for match in all_matches:
            fixture_id = match['id']
            home_team = match['home']
            away_team = match['away']
            
            matched_stream_url = ""
            for sm in source_matches:
                # مطابقة بسيطة وذكية لأسماء الفرق
                if (home_team.lower() in sm['home'].lower() or sm['home'].lower() in home_team.lower()) and \
                   (away_team.lower() in sm['away'].lower() or sm['away'].lower() in away_team.lower()):
                    
                    try:
                        match_page = requests.get(sm['link'], headers=headers)
                        match_soup = BeautifulSoup(match_page.text, 'html.parser')
                        
                        iframe = match_soup.find('iframe')
                        if iframe and iframe.get('src'):
                            matched_stream_url = iframe.get('src')
                        else:
                            matched_stream_url = sm['link']
                    except:
                        pass
                    break

            if matched_stream_url:
                payload = {
                    "fixture_id": fixture_id,
                    "channel_ids": [],
                    "direct_url": matched_stream_url,
                    "hidden": False
                }
                update_res = requests.post(f"{BASE_URL}/api/match-links", json=payload)
                print(f"   📡 تم تحديث رابط: {home_team} vs {away_team} -> رد السيرفر: {update_res.status_code}")

    except Exception as e:
        print(f"❌ حدث خطأ عام: {e}")

if __name__ == "__main__":
    update_matches()
