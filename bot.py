import requests
from bs4 import BeautifulSoup
import datetime

BASE_URL = "https://kora-live-rwzz.arcada.app"
SOURCE_URL = "https://usirtv.com"

def sync_schedule_and_streams():
    print("--- بدأ تشغيل التزامن الشامل (اليوم + الأمس + الغد) ---")
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "ar,en-US;q=0.9,en;q=0.8",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Referer": "https://usirtv.com/"
    }
    
    # الصفحات التي سنقوم بسحبها من موقع المصدر (اليوم، الأمس، الغد)
    pages_to_scrape = [
        SOURCE_URL,
        f"{SOURCE_URL}/yesterday",
        f"{SOURCE_URL}/tomorrow"
    ]
    
    try:
        total_cards = []
        
        for page_url in pages_to_scrape:
            try:
                src_response = requests.get(page_url, headers=headers)
                if src_response.status_code == 200:
                    src_soup = BeautifulSoup(src_response.text, 'html.parser')
                    cards = src_soup.find_all('a', class_='card')
                    if not cards:
                        cards = src_soup.select('.card')
                    total_cards.extend(cards)
                    print(f"📌 تم العثور على {len(cards)} مباراة في الصفحة: {page_url}")
            except Exception as e:
                print(f"⚠️ خطأ في سحب الصفحة {page_url}: {e}")

        print(f"📦 إجمالي المباريات المسحوبة من جميع الأيام: {len(total_cards)}")

        for card in total_cards:
            match_link = card.get('href', '')
            if match_link:
                if not match_link.startswith('http'):
                    match_link = SOURCE_URL + match_link
                
                tname_elements = card.select('.tname')
                kick_element = card.select_one('.kick')
                
                home = tname_elements[0].text.strip() if len(tname_elements) > 0 else "مضيف"
                away = tname_elements[1].text.strip() if len(tname_elements) > 1 else "ضيف"
                kick_time = kick_element.get('data-kickoff', datetime.datetime.now().isoformat()) if kick_element else datetime.datetime.now().isoformat()

                stream_url = ""
                try:
                    match_page = requests.get(match_link, headers=headers)
                    match_soup = BeautifulSoup(match_page.text, 'html.parser')
                    
                    iframe = match_soup.find('iframe')
                    if iframe and iframe.get('src'):
                        stream_url = iframe.get('src')
                    else:
                        stream_url = match_link
                except Exception as e:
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
                
                res = requests.post(f"{BASE_URL}/api/manual-matches", json=match_data)
                print(f"   📡 إرسال {home} vs {away}... رد السيرفر: {res.status_code}")

    except Exception as e:
        print(f"❌ حدث خطأ عام: {e}")

if __name__ == "__main__":
    sync_schedule_and_streams()
