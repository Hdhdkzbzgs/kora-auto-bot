import requests
from bs4 import BeautifulSoup
import datetime

BASE_URL = "https://kora-live-rwzz.arcada.app"
SOURCE_URL = "https://usirtv.com"

def update_from_usirtv():
    print("--- بدأ تشغيل البوت الشامل (ضبط حالات: مباشر، منتهية، قادمة) ---")
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://usirtv.com/"
    }
    
    now = datetime.datetime.now()
    yesterday_time = (now - datetime.timedelta(days=1)).isoformat()
    tomorrow_time = (now + datetime.timedelta(days=1)).isoformat()

    pages_to_scrape = [
        (SOURCE_URL, "today"),
        (f"{SOURCE_URL}/yesterday", "yesterday"),
        (f"{SOURCE_URL}/tomorrow", "tomorrow")
    ]
    
    try:
        for page_url, day_type in pages_to_scrape:
            try:
                res = requests.get(page_url, headers=headers)
                if res.status_code == 200:
                    soup = BeautifulSoup(res.text, 'html.parser')
                    cards = soup.find_all('a', class_='card')
                    if not cards:
                        cards = soup.select('.card')
                    
                    print(f"📌 {day_type}: تم العثور على {len(cards)} مباراة.")

                    for card in cards:
                        match_link = card.get('href', '')
                        if match_link:
                            if not match_link.startswith('http'):
                                match_link = SOURCE_URL + match_link
                            
                            tname_elements = card.select('.tname')
                            home = tname_elements[0].text.strip() if len(tname_elements) > 0 else "مضيف"
                            away = tname_elements[1].text.strip() if len(tname_elements) > 1 else "ضيف"
                            
                            kick_element = card.select_one('.kick')
                            kick_time = ""
                            if kick_element and kick_element.has_attr('data-kickoff'):
                                kick_time = kick_element['data-kickoff']
                            
                            # ضبط التوقيت حسب اليوم لضمان الحالة الصحيحة (منتهية، مباشرة، قادمة)
                            if not kick_time:
                                if day_type == "yesterday":
                                    kick_time = yesterday_time
                                elif day_type == "tomorrow":
                                    kick_time = tomorrow_time
                                else:
                                    kick_time = now.isoformat()

                            match_date = kick_time.split('T')[0] if 'T' in kick_time else now.strftime("%Y-%m-%d")

                            # جلب رابط البث
                            stream_url = ""
                            try:
                                match_page = requests.get(match_link, headers=headers)
                                match_soup = BeautifulSoup(match_page.text, 'html.parser')
                                iframe = match_soup.find('iframe')
                                if iframe and iframe.get('src'):
                                    stream_url = iframe.get('src')
                                else:
                                    stream_url = match_link
                            except:
                                stream_url = match_link

                            match_data = {
                                "home_name": home,
                                "home_logo": "",
                                "away_name": away,
                                "away_logo": "",
                                "league_name": "مباريات اليوم",
                                "league_logo": "",
                                "match_time": kick_time,
                                "match_date": match_date,
                                "direct_url": stream_url,
                                "channel_ids": [],
                                "hidden": False
                            }
                            
                            requests.post(f"{BASE_URL}/api/manual-matches", json=match_data)
                            
            except Exception as e:
                print(f"⚠️ خطأ في الصفحة {page_url}: {e}")

        print("--- تم التزامن وضبط الحالات بنجاح ---")

    except Exception as e:
        print(f"❌ حدث خطأ عام: {e}")

if __name__ == "__main__":
    update_from_usirtv()
