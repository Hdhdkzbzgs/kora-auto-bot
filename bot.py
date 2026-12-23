import requests
import datetime

# رابط موقعك الأساسي
BASE_URL = "https://kora-live-rwzz.arcada.app"

def update_matches():
    print("--- بدأ تشغيل بوت تحديث المباريات ---")
    
    # 1. جلب مباريات اليوم من موقعك
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    fixtures_url = f"{BASE_URL}/api/fixtures?date={today}"
    
    try:
        response = requests.get(fixtures_url)
        data = response.json()
        matches = data.get("response", [])
        print(f"تم العثور على {len(matches)} مباراة اليوم.")
        
        for match in matches:
            fixture_id = str(match['fixture']['id'])
            home_team = match['teams']['home']['name']
            away_team = match['teams']['away']['name']
            
            print(f"مباراة: {home_team} ضد {away_team} (ID: {fixture_id})")

    except Exception as e:
        print(f"حدث خطأ: {e}")

if __name__ == "__main__":
    update_matches()
