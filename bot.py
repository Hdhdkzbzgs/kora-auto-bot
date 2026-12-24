import requests
from bs4 import BeautifulSoup
import datetime
import re

BASE_URL = "https://kora-live-rwzz.arcada.app"
SOURCE_URL = "https://usirtv.com"

def extract_real_stream(match_link, headers):
    try:
        match_page = requests.get(match_link, headers=headers)
        match_soup = BeautifulSoup(match_page.text, 'html.parser')
        
        # 1. البحث عن أي iframe مباشر في الصفحة
        iframe = match_soup.find('iframe')
        if iframe and iframe.get('src'):
            src = iframe.get('src')
            if src.startswith('//'): src = 'https:' + src
            elif src.startswith('/'): src = SOURCE_URL + src
            return src

        # 2. البحث عن زر أو رابط مشاهدة / بث داخل الصفحة يحيل للصفحة الثانية التي فيها المشغل
        for a in match_soup.find_all('a', href=True):
            href = a['href']
            text = a.text.lower()
            if 'watch' in href or 'play' in href or 'stream' in href or 'مشاهدة' in text or 'بث' in text or '.m3u8' in href:
                if href.startswith('//'):
                    href = 'https:' + href
                elif href.startswith('/'):
                    href = SOURCE_URL + href
                return href
        
        # 3. البحث عن أي رابط .m3u8 في كود الصفحة
        m3u8_matches = re.findall(r'https?://[^\s<>"]+?\.m3u8[^\s<>"]*', match_page.text)
        if m3u8_matches:
            return m3u8_matches[0]

        return match_link
    except Exception as e:
        print(f"⚠️ خطأ أثناء استخراج رابط المشاهدة: {e}")
        return match_link

def update_streams_only():
    print("--- بدأ تشغيل بوت استخراج روابط البث المتقدمة ---")
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://usirtv.com/"
    }
    
    try:
        all_matches = []
        try:
            res_fix = requests.get(f"{BASE_URL}/api/fixtures?date={datetime.datetime.now().strftime('%Y-%m-%d')}")
            for f in res_fix.json().get("response", []):
                all_matches.append({"id": str(f['fixture']['id']), "home": f['teams']['home']['name'], "away": f['teams']['away']['name']})
        except:
            pass

        try:
            res_man = requests.get(f"{BASE_URL}/api/manual-matches")
            for m in res_man.json():
                all_matches.append({"id": f"manual-{m['id']}", "home": m['home_name'], "away": m['away_name']})
        except:
            pass

        print(f"📌 إجمالي المباريات في موقعك: {len(all_matches)}")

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
                    source_matches.append({
                        'home': tname_elements[0].text.strip(),
                        'away': tname_elements[1].text.strip(),
                        'link': match_link
                    })

        for match in all_matches:
            fixture_id = match['id']
            home_team = match['home']
            away_team = match['away']
            
            stream_url = ""
            for sm in source_matches:
                if (home_team.lower() in sm['home'].lower() or sm['home'].lower() in home_team.lower()) and \
                   (away_team.lower() in sm['away'].lower() or sm['away'].lower() in away_team.lower()):
                    
                    stream_url = extract_real_stream(sm['link'], headers)
                    break

            if stream_url:
                payload = {
                    "fixture_id": fixture_id,
                    "channel_ids": [],
                    "direct_url": stream_url,
                    "hidden": False
                }
                update_res = requests.post(f"{BASE_URL}/api/match-links", json=payload)
                print(f"   📡 تم تحديث رابط البث لـ {home_team} vs {away_team} -> رد السيرفر: {update_res.status_code}")
            else:
                print(f"   ⏳ لا يوجد رابط بث مباشر بعد لـ {home_team} vs {away_team}")

    except Exception as e:
        print(f"❌ حدث خطأ عام: {e}")

if __name__ == "__main__":
    update_streams_only()
