import requests
from bs4 import BeautifulSoup
import datetime

BASE_URL = "https://kora-live-rwzz.arcada.app"
SOURCE_URL = "https://usirtv.com"

def update_from_usirtv():
    print("--- بدأ تشغيل البوت الشامل: جلب المواعيد الدقيقة والروابط من usirtv.com ---")
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://usirtv.com/"
    }
    
    pages_to_scrape = [
        SOURCE_URL,
        f"{SOURCE_URL}/yesterday",
        f"{SOURCE_URL}/tomorrow"
    ]
    
    try:
        total_cards = []
        for page_url in pages_to_scrape:
            try:
                res = requests.get(page_url, headers=headers)
                if res.status_code == 200:
                    soup = BeautifulSoup(res.text, 'html.parser')
                    cards = soup.find_all('a', class_='card')
                    if not cards:
                        cards = soup.select('.card')
                    total_cards.extend(cards)
            except Exception as e:
                print(f"⚠️ خطأ في سحب الصفحة {page_url}: {e}")

        print(f"📌 إجمالي المباريات المكتشفة في المصدر: {len(total_cards)}")

        for card in total_cards:
            match_link = card.get('href', '')
            if match_link:
                if not match_link.startswith('http'):
                    match_link = SOURCE_URL + match_link
                
                # استخراج أسماء الفرق
                tname_elements = card.select('.tname')
                home = tname_elements[0].text.strip() if len(tname_elements) > 0 else "مضيف"
                away = tname_elements[1].text.strip() if len(tname_elements) > 1 else "ضيف"
                
                # استخراج التوقيت الحقيقي بدقة من خاصية data-kickoff الموجودة في موقع المصدر
                kick_element = card.select_one('.kick')
                kick_time = ""
                if kick_element and kick_element.has_attr('data-kickoff'):
                    kick_time = kick_element['data-kickoff']
                
                # إذا لم يوجد توقيت، نأخذ الوقت الحالي كاحتياط
                if not kick_time:
                    kick_time = datetime.datetime.now().isoformat()

                match_date = kick_time.split('T')[0] if 'T' in kick_time else datetime.datetime.now().strftime("%Y-%m-%d")

                print(f"🔍 مباراة: {home} vs {away} | التوقيت: {kick_time}")

                # زيارة صفحة المباراة لجلب رابط البث (iframe)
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

                # تجهيز البيانات للإرسال إلى موقعك
                match_data = {
                    "home_name": home,
                    "home_logo": "",
                    "away_name": away,
                    "away_logo": "",
                    "league_name": "مباريات اليوم",
                    "league_logo": "",
                    "match_time": kick_time,  # التوقيت الحقيقي والدقيق لكل مباراة
                    "match_date": match_date, # التاريخ الحقيقي لكل مباراة
                    "direct_url": stream_url,
                    "channel_ids": [],
                    "hidden": False
                }
                
                # إرسال البيانات لموقعك
                update_res = requests.post(f"{BASE_URL}/api/manual-matches", json=match_data)
                print(f"   📡 إرسال {home} vs {away}... رد السيرفر: {update_res.status_code}")

    except Exception as e:
        print(f"❌ حدث خطأ عام: {e}")

if __name__ == "__main__":
    update_from_usirtv()
