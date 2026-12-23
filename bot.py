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
        print(f"تم العثور على {len.matches if hasattr(len, 'matches') else len(matches)} مباراة اليوم.")
        
        for match in matches:
            fixture_id = str(match['fixture']['id'])
            home_team = match['teams']['home']['name']
            away_team = match['teams']['away']['name']
            
            print(checking match: {home_team} vs {away_team} (ID: {fixture_id}))
            
            # --- هنا يمكنك إضافة كود السكرابينغ (Scraping) لاحقاً لجلب الرابط من المصدر ---
            # مثال: 
            # stream_url = scrape_from_source(home_team, away_team)
            
            # إذا وجدنا الرابط، نرسله تلقائياً لموقعك:
            # if stream_url:
            #     payload = {
            #         "fixture_id": fixture_id,
            #         "direct_url": stream_url,
            #         "hidden": False
            #     }
            #     res = requests.post(f"{BASE_URL}/api/match-links", json=payload)
            #     print(f"تم تحديث رابط مباراة {home_team} بنجاح!")

    except Exception as e:
        print(f"حدث خطأ: {e}")

if __name__ == "__main__":
    update_matches()
