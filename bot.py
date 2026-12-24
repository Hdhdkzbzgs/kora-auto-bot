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
        
        # البحث عن أي iframe للبث
        iframe = soup.find('iframe')
        if iframe and iframe.get('src'):
            src = iframe.get('src')
            if src.startswith('//'): src = 'https:' + src
            elif src.startswith('/'): src = SOURCE_URL + src
            return src

        # البحث عن روابط فابور للمشغل أو .m3u8
        links = soup.find_all('a', href=True)
        for a in links:
            href = a['href']
            if 'fabortv' in href or 'fabor-tv' in href or 'siiir' in href or '.m3u8' in href:
                return href

        m3u8_matches = re.findall(r'https?://[^\s<>"]+?\.m3u8[^\s<>"]*', match_page.text)
        if m3u8_matches:
            return m3u8_matches[0]

        return ""
    except:
        return ""

def update_fabor_links():
    print("--- بدأ تشغيل بوت فابور تيفي (fabor-tv.vip) ---")
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://fabor-tv.vip/"
    }
    
    try:
        # 1. جلب المباريات من موقعك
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

        # 2. جلب صفحة فابور تيفي
        res = requests.get(SOURCE_URL, headers=headers)
        if res.status_code != 200:
            print(f"❌ تعذّر الاتصال بـ fabor-tv.vip، الكود: {res.status_code}")
            return

        soup = BeautifulSoup(res.text, 'html.parser')
        
        match_links = []
        for a in soup.find_all('a', href=True):
            href = a['href']
            text = a.text.strip()
            if ('مباراة' in text or 'مشاهدة' in text or 'بث' in text) and ('fabor-tv.vip' in href or href.startswith('/')):
                match_links.append(href)

        match_links = list(set(match_links))
        print(f"📌 تم العثور على {len(match_links)} رابط مباراة في fabor-tv.vip")

        source_matches = []
        for link in match_links:
            if not link.startswith('http'):
                link = SOURCE_URL + link
            try:
                m_res = requests.get(link, headers=headers)
                if m_res.status_code != 200:
                    continue
                m_soup = BeautifulSoup(m_res.text, 'html.parser')
                title = m_soup.title.string if m_soup.title else ""
                
                clean_title = title.replace("مشاهدة", "").replace("مباراة", "").replace("بث", "").replace("مباشر", "").replace("فابور تيفي", "").replace("Fabor TV", "")
                parts = clean_title.split("ضد") if "ضد" in clean_title else clean_title.split("و")
                
                if len(parts) >= 2:
                    home = parts[0].strip()
                    away = parts[1].strip()
                    stream_url = extract_fabor_stream(link, headers)
                    if stream_url:
                        source_matches.append({"home": home, "away": away, "url": stream_url})
            except Exception as e:
                print(f"⚠️ خطأ في معالجة رابط فابور: {e}")

        print(f"🔗 تم استخراج {len(source_matches)} رابط بث حقيقي من فابور تيفي.")

        # 3. المطابقة والتحديث في موقعك
        for match in all_matches:
            fixture_id = match['id']
            home_team = match['home']
            away_team = match['away']
            
            matched_url = ""
            for sm in source_matches:
                if (home_team.lower() in sm['home'].lower() or sm['home'].lower() in home_team.lower()) and \
                   (away_team.lower() in sm['away'].lower() or sm['away'].lower() in away_team.lower()):
                    matched_url = sm['url']
                    break

            if matched_url:
                payload = {
                    "fixture_id": fixture_id,
                    "channel_ids": [],
                    "direct_url": matched_url,
                    "hidden": False
                }
                update_res = requests.post(f"{BASE_URL}/api/match-links", json=payload)
                print(f"   📡 تحديث رابط البث لـ {home_team} vs {away_team} -> رد السيرفر: {update_res.status_code}")
            else:
                print(f"   ⏳ لا يوجد رابط بث بعد لـ {home_team} vs {away_team}")

        print("--- تم التزامن مع fabor-tv.vip بنجاح ---")

    except Exception as e:
        print(f"❌ حدث خطأ عام: {e}")

if __name__ == "__main__":
    update_fabor_links()
