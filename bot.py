import requests
from bs4 import BeautifulSoup
import datetime
import re

BASE_URL = "https://kora-live-rwzz.arcada.app"
SOURCE_URL = "https://usirtv.com"

def extract_real_stream(match_link, headers):
    try:
        match_page = requests.get(match_link, headers=headers)
        text = match_page.text
        
        # 1. البحث عن أي رابط .m3u8 في النص أو الجافاسكريبت
        m3u8_matches = re.findall(r'https?://[^\s<>"]+?\.m3u8[^\s<>"]*', text)
        if m3u8_matches:
            return m3u8_matches[0]

        # 2. البحث عن روابط سيرفرات البث المعروفة داخل النص أو السكريبتات
        domain_matches = re.findall(r'https?://[^\s<>"]+?(?:fabortv|siiir|cloudflare|akbarnews|pinkshooters|livemediama|stream)[^\s<>"]*', text)
        for d_url in domain_matches:
            if 'usirtv.com' not in d_url and ('m3u8' in d_url or 'player' in d_url or 'embed' in d_url or 'php' in d_url):
                return d_url

        # 3. البحث العميق داخل ملفات الجافاسكريبت (<script>) عن روابط الـ m3u8 أو الـ php
        match_soup = BeautifulSoup(text, 'html.parser')
        for script in match_soup.find_all('script'):
            script_text = script.string or ""
            url_match = re.search(r'["\'](https?://[^"\']+?\.(?:m3u8|php|html)[^"\']*?)["\']', script_text)
            if url_match:
                found_url = url_match.group(1)
                if 'usirtv.com' not in found_url:
                    return found_url

        # 4. البحث عن Iframe مباشر
        for iframe in match_soup.find_all('iframe'):
            src = iframe.get('src', '')
            if src:
                if src.startswith('//'): src = 'https:' + src
                elif src.startswith('/'): src = SOURCE_URL + src
                if 'usirtv.com' not in src:
                    return src

        return ""
    except Exception as e:
        print(f"⚠️ خطأ أثناء استخراج رابط البث: {e}")
        return ""

def update_streams_only():
    print("--- بدأ تشغيل بوت استخراج البث العميق (النسخة الخارقة) ---")
    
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
                print(f"   📡 تم استخراج وتحديث رابط البث الحقيقي لـ {home_team} vs {away_team} -> رد السيرفر: {update_res.status_code}")
            else:
                print(f"   ⏳ البث لم يبدأ بعد لـ {home_team} vs {away_team}")

    except Exception as e:
        print(f"❌ حدث خطأ عام: {e}")

if __name__ == "__main__":
    update_streams_only()
