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
    print("--- بدأ تشغيل بوت تحديث المباريات (تشخيص دقيق) ---")
    
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    fixtures_url = f"{BASE_URL}/api/fixtures?date={today}"
    manual_url = f"{BASE_URL}/api/manual-matches"
    
    try:
        all_matches = []
        
        # 1. جلب المباريات الرسمية
        try:
            res_fix = requests.get(fixtures_url)
            fix_data = res_fix.json().get("response", [])
            for f in fix_data:
                all_matches.append({
                    "id": str(f['fixture']['id']),
                    "home": f['teams']['home']['name'],
                    "away": f['teams']['away']['name']
                })
        except:
            pass

        # 2. جلب المباريات اليدوية
        try:
            res_man = requests.get(manual_url)
            man_data = res_man.json()
            for m in man_data:
                all_matches.append({
                    "id": f"manual-{m['id']}",
                    "home": m['home_name'],
                    "away": m['away_name']
                })
        except:
            pass

        print(f"📌 إجمالي المباريات في موقعك: {len(all_matches)}")

        # 3. جلب موقع المصدر usirtv.com
        src_response = requests.get(SOURCE_URL, headers={"User-Agent": "Mozilla/5.0"})
        src_soup = BeautifulSoup(src_response.text, 'html.parser')
        
        source_cards = src_soup.select('.card')
        print(f"📌 تم العثور على {len(source_cards)} مباراة في موقع المصدر (usirtv.com).")

        source_matches = []
        for card in source_cards:
            match_link = card.get('href', '')
            if match_link:
                if not match_link.startswith('http'):
                    match_link = SOURCE_URL + match_link
                
                tname_elements = card.select('.tname')
                if len(tname_elements) >= 2:
                    home = tname_elements[0].text.strip()
                    away = tname_elements[1].text.strip()
                    source_matches.append({
                        'home': home, 
                        'away': away, 
                        'link': match_link,
                        'home_words': clean_team_name(home),
                        'away_words': clean_team_name(away)
                    })
                    print(f"   [مصدر] {home} vs {away}")

        # 4. المطابقة مع طباعة تفاصيل التشخيص
        for match in all_matches:
            fixture_id = match['id']
            home_team = match['home']
            away_team = match['away']
            
            h_words = clean_team_name(home_team)
            a_words = clean_team_name(away_team)
            
            print(f"\n🔍 فحص مباراة موقعك: [{home_team}] ضد [{away_team}] (ID: {fixture_id})")
            
            matched_stream_url = ""
            for sm in source_matches:
                match_normal = (bool(h_words & sm['home_words']) or any(hw in sm['home'] for hw in h_words)) and \
                               (bool(a_words & sm['away_words']) or any(aw in sm['away'] for aw in a_words))
                               
                match_swapped = (bool(h_words & sm['away_words']) or any(hw in sm['away'] for hw in h_words)) and \
                                (bool(a_words & sm['home_words']) or any(aw in sm['home'] for aw in a_words))
                
                if match_normal or match_swapped:
                    print(f"   🎯 تطابق ناجح مع مباراة المصدر: {sm['home']} vs {sm['away']}")
                    try:
                        match_page = requests.get(sm['link'], headers={"User-Agent": "Mozilla/5.0"})
                        match_soup = BeautifulSoup(match_page.text, 'html.parser')
                        
                        iframe = match_soup.find('iframe')
                        if iframe and iframe.get('src'):
                            matched_stream_url = iframe.get('src')
                            print(f"   📺 وجدنا iframe src: {matched_stream_url}")
                        else:
                            matched_stream_url = sm['link']
                            print(f"   🔗 لم يُجد iframe، تم أخذ رابط الصفحة: {matched_stream_url}")
                    except Exception as e:
                        print(f"   ❌ خطأ في جلب صفحة المباراة: {e}")
                    break

            if matched_stream_url:
                payload = {
                    "fixture_id": fixture_id,
                    "channel_ids": [],
                    "direct_url": matched_stream_url,
                    "hidden": False
                }
                update_res = requests.post(f"{BASE_URL}/api/match-links", json=payload)
                print(f"   📡 إرسال لموقعك... رد السيرفر: {update_res.status_code}")
            else:
                print(f"   ⏳ لم يحدث تطابق مع أي مباراة في المصدر.")

    except Exception as e:
        print(f"❌ حدث خطأ عام: {e}")

if __name__ == "__main__":
    update_matches()
