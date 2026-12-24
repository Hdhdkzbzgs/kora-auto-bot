import requests
from bs4 import BeautifulSoup
import datetime
import re

BASE_URL = "https://kora-live-rwzz.arcada.app"
SOURCE_URL = "https://livekooray.net"

def extract_livekooray_stream(match_link, headers):
    try:
        res = requests.get(match_link, headers=headers)
        if res.status_code != 200:
            return ""
        soup = BeautifulSoup(res.text, 'html.parser')
        
        # البحث عن أي iframe للبث
        iframe = soup.find('iframe')
        if iframe and iframe.get('src'):
            src = iframe.get('src')
            if src.startswith('//'): src = 'https:' + src
            elif src.startswith('/'): src = SOURCE_URL + src
            if 'livekooray.net' not in src:
                return src

        # البحث عن رابط .m3u8
        m3u8_matches = re.findall(r'https?://[^\s<>"]+?\.m3u8[^\s<>"]*', res.text)
        if m3u8_matches:
            return m3u8_matches[0]

        return match_link
    except:
        return ""

def sync_from_livekooray():
    print("--- بدأ تشغيل بوت livekooray.net المخصص ---")
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://livekooray.net/"
    }
    
    try:
        existing_matches = []
        try:
            res_man = requests.get(f"{BASE_URL}/api/manual-matches")
            existing_matches = res_man.json()
        except:
            pass

        res = requests.get(SOURCE_URL, headers=headers)
        if res.status_code != 200:
            print(f"❌ تعذّر الاتصال بـ livekooray.net، الكود: {res.status_code}")
            return

        soup = BeautifulSoup(res.text, 'html.parser')
        
        match_links = []
        for a in soup.find_all('a', href=True):
            href = a['href']
            text = a.text.strip()
            if ('مباراة' in text or 'مشاهدة' in text or 'بث' in text) and ('livekooray.net' in href or href.startswith('/')):
                match_links.append(href)

        match_links = list(set(match_links))
        print(f"📌 تم العثور على {len(match_links)} رابط محتمل في livekooray.net")

        for link in match_links:
            if not link.startswith('http'):
                link = SOURCE_URL + link

            try:
                m_res = requests.get(link, headers=headers)
                if m_res.status_code != 200:
                    continue
                
                m_soup = BeautifulSoup(m_res.text, 'html.parser')
                title = m_soup.title.string if m_soup.title else ""
                
                clean_title = title.replace("مباراة", "").replace("مشاهدة", "").replace("بث", "").replace("مباشر", "").replace("كورة لايف", "").replace("koora live", "")
                parts = clean_title.split("ضد") if "ضد" in clean_title else clean_title.split("و")
                
                if len(parts) >= 2:
                    home = parts[0].strip()
                    away = parts[1].strip()
                else:
                    continue

                stream_url = extract_livekooray_stream(link, headers)

                match_date = datetime.date.today().strftime("%Y-%m-%d")
                kick_time = f"{match_date}T20:00:00Z"

                existing_match = None
                for em in existing_matches:
                    if em['home_name'].lower() in home.lower() and em['away_name'].lower() in away.lower():
                        existing_match = em
                        break

                match_data = {
                    "home_name": home,
                    "home_logo": "",
                    "away_name": away,
                    "away_logo": "",
                    "league_name": "كورة لايف",
                    "league_logo": "",
                    "match_time": kick_time,
                    "match_date": match_date,
                    "direct_url": stream_url,
                    "channel_ids": [],
                    "hidden": False
                }

                if existing_match:
                    match_data["id"] = existing_match["id"]
                    requests.post(f"{BASE_URL}/api/manual-matches", json=match_data)
                    print(f"   🔄 تحديث: {home} vs {away}")
                else:
                    requests.post(f"{BASE_URL}/api/manual-matches", json=match_data)
                    print(f"   ➕ إضافة جديدة: {home} vs {away}")

            except Exception as e:
                print(f"⚠️ خطأ في معالجة الرابط: {e}")

        print("--- تم التزامن مع livekooray.net بنجاح ---")

    except Exception as e:
        print(f"❌ حدث خطأ عام: {e}")

if __name__ == "__main__":
    sync_from_livekooray()
