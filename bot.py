import requests
from bs4 import BeautifulSoup
import datetime

BASE_URL = "https://kora-live-rwzz.arcada.app"
SOURCE_URL = "https://usirtv.com"

def sync_schedule_and_streams():
    print("--- بدأ تشغيل التزامن الشامل: الجدول والروابط من usirtv.com ---")
    
    try:
        # 1. جلب صفحة موقع المصدر usirtv.com
        src_response = requests.get(SOURCE_URL, headers={"User-Agent": "Mozilla/5.0"})
        src_soup = BeautifulSoup(src_response.text, 'html.parser')
        
        source_cards = src_soup.select('.card')
        print(f"📌 تم العثور على {len(source_cards)} مباراة في موقع المصدر اليوم.")

        synced_matches = []

        for card in source_cards:
            match_link = card.get('href', '')
            if match_link:
                if not match_link.startswith('http'):
                    match_link = SOURCE_URL + match_link
                
                tname_elements = card.select('.tname')
                kick_element = card.select_one('.kick')
                
                home = tname_elements[0].text.strip() if len(tname_elements) > 0 else "مضيف"
                away = tname_elements[1].text.strip() if len(tname_elements) > 1 else "ضيف"
                kick_time = kick_element.get('data-kickoff', datetime.datetime.now().isoformat()) if kick_element else datetime.datetime.now().isoformat()

                print(f"🔍 فحص مباراة المصدر: {home} vs {away}")

                # 2. زيارة صفحة المباراة في المصدر لجلب رابط البث
                stream_url = ""
                try:
                    match_page = requests.get(match_link, headers={"User-Agent": "Mozilla/5.0"})
                    match_soup = BeautifulSoup(match_page.text, 'html.parser')
                    
                    iframe = match_soup.find('iframe')
                    if iframe and iframe.get('src'):
                        stream_url = iframe.get('src')
                    else:
                        stream_url = match_link
                except Exception as e:
                    print(f"   ⚠️ خطأ في جلب رابط البث: {e}")
                    stream_url = match_link

                match_data = {
                    "home_name": home,
                    "home_logo": "",
                    "away_name": away,
                    "away_logo": "",
                    "league_name": "مباريات اليوم",
                    "league_logo": "",
                    "match_time": kick_time,
                    "match_date": datetime.datetime.now().strftime("%Y-%m-%d"),
                    "direct_url": stream_url,
                    "channel_ids": [],
                    "hidden": False
                }
                
                # إرسال المباراة مباشرة إلى موقعك
                res = requests.post(f"{BASE_URL}/api/manual-matches", json=match_data)
                print(f"   📡 إرسال {home} vs {away}... رد السيرفر: {res.status_code}")

    except Exception as e:
        print(f"❌ حدث خطأ عام في التزامن الشامل: {e}")

if __name__ == "__main__":
    sync_schedule_and_streams()
