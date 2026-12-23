import requests
from bs4 import BeautifulSoup
import datetime

BASE_URL = "https://kora-live-rwzz.arcada.app"
SOURCE_URL = "https://usirtv.com"

def update_matches():
    print("--- بدأ تشغيل بوت تحديث المباريات من usirtv.com ---")
    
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
        
        cards = src_soup.select('.card')
        print(f"تم العثور على {len(cards)} مباراة في موقع المصدر.")

        for match in matches:
            fixture_id = str(match['fixture']['id'])
            home_team = match['teams']['home']['name']
            away_team = match['teams']['away']['name']
            
            print(f"فحص مباراة موقعك: {home_team} ضد {away_team} (ID: {fixture_id})")

    except Exception as e:
        print(f"حدث خطأ أثناء السحب: {e}")

if __name__ == "__main__":
    update_matches()
