import requests
from bs4 import BeautifulSoup
import datetime

BASE_URL = "https://kora-live-rwzz.arcada.app"
SOURCE_URL = "https://usirtv.com"

def clean_team_name(name):
    if not name:
        return set()
    n = name.lower()
    for word in ["السعودي", "المغربي", "المصري", "التونسي", "الجزائري", "نادي", "الرياضي", "الدوري", "إتحاد", "اتحاد"]:
        n = n.replace(word, "")
    words = [w.strip("ال") for w in n.split() if len(w.strip("ال")) > 2]
    return set(words)

def update_matches():
    print("--- بدأ تشغيل التزامن الشامل (تصنيف التواريخ: أمس، اليوم، الغد) ---")
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "ar,en-US;q=0.9,en;q=0.8",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Referer": "https://usirtv.com/"
    }
    
    today_date = datetime.date.today()
    yesterday_date = today_date - datetime.timedelta(days=1)
    tomorrow_date = today_date + datetime.timedelta(days=1)
    
    # ربط كل صفحة بالتاريخ الحقيقي الخاص بها
    pages_to_scrape = [
        (SOURCE_URL, today_date.strftime("%Y-%m-%d")),
        (f"{SOURCE_URL}/yesterday", yesterday_date.strftime("%Y-%m-%d")),
        (f"{SOURCE_URL}/tomorrow", tomorrow_date.strftime("%Y-%m-%d"))
    ]
    
    try:
        for page_url, match_date in pages_to_scrape:
            try:
                src_response = requests.get(page_url, headers=headers)
                if src_response.status_code == 200:
                    src_soup = BeautifulSoup(src_response.text, 'html.parser')
                    cards = src_soup.find_all('a', class_='card')
                    if not cards:
                        cards = src_soup.select('.card')
                    
                    print(f"📌 تم العثور على {len(cards)} مباراة في تاريخ: {match_date}")
                    
                    for card in cards:
                        match_link = card.get('href', '')
                        if match_link:
                            if not match_link.startswith('http'):
                                match_link = SOURCE_URL + match_link
                            
                            tname_elements = card.select('.tname')
                            kick_element = card.select_one('.kick')
                            
                            home = tname_elements[0].text.strip() if len(tname_elements) > 0 else "مضيف"
                            away = tname_elements[1].text.strip() if len(tname_elements) > 1 else "ضيف"
                            
                            # التوقيت مع التاريخ الصحيح
                            time_str = kick_element.text.strip() if kick_element else "20:00"
                            match_time_iso = f"{match_date}T20:00:00Z"
                            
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
                                "match_time": match_time_iso,
                                "match_date": match_date, # التاريخ الحقيقي (أمس، اليوم، أو الغد)
                                "direct_url": stream_url,
                                "channel_ids": [],
                                "hidden": False
                            }
                            
                            res = requests.post(f"{BASE_URL}/api/manual-matches", json=match_data)
                            print(f"   📡 إرسال ({match_date}) {home} vs {away}... رد السيرفر: {res.status_code}")
                            
            except Exception as e:
                print(f"⚠️ خطأ في سحب الصفحة {page_url}: {e}")

    except Exception as e:
        print(f"❌ حدث خطأ عام: {e}")

if __name__ == "__main__":
    update_matches()
