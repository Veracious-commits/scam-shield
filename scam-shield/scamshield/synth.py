"""Synthetic training data for Scam Shield.

IMPORTANT: everything here is synthetic. The Hindi, Hinglish and Kannada templates were drafted
by an AI assistant and MUST be reviewed by native speakers before you quote any metric
publicly. Real-world performance will be lower than scores on this data; always report the
hand-written evaluation set (tests/handwritten.csv) alongside it.

Structure: TEMPLATES[label][concept][lang] -> template string with {slots}.
A "concept" is one underlying message idea (e.g. "cashback collect request") expressed in
several languages. Train/test splitting is done BY CONCEPT so a translation of a training
message can never leak into the test set.
"""

from __future__ import annotations

import random

import pandas as pd

SCAM_LABELS = [
    "digital_arrest",
    "fake_kyc",
    "upi_collect",
    "job_task",
    "courier",
    "investment",
    "other_scam",  # prizes, loans, refunds, e-challans: see synth2.py (no hand-drafted templates)
]
LABELS = SCAM_LABELS + ["legit"]

# Languages: en = English, hi_en = Hinglish (Hindi in Latin script), hi = Hindi, kn = Kannada
TEMPLATES: dict[str, dict[str, dict[str, str]]] = {
    "digital_arrest": {
        "parcel_video_call": {
            "en": "This is {agency} officer. A parcel in your name with illegal items was intercepted. You are under digital arrest. Stay on video call and do not tell anyone. Call {phone} now.",
            "hi_en": "Aapke naam par ek parcel mein drugs mile hain. {agency} se baat kijiye, aap digital arrest mein hain. Video call par rahiye aur kisi ko mat bataiye.",
            "hi": "आपके नाम पर एक पार्सल में अवैध सामान मिला है। आप डिजिटल अरेस्ट में हैं। वीडियो कॉल पर रहें और किसी को न बताएं। अभी {phone} पर कॉल करें।",
            "kn": "ನಿಮ್ಮ ಹೆಸರಿನ ಪಾರ್ಸೆಲ್‌ನಲ್ಲಿ ಅಕ್ರಮ ವಸ್ತುಗಳು ಸಿಕ್ಕಿವೆ. ನೀವು ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್‌ನಲ್ಲಿದ್ದೀರಿ. ವಿಡಿಯೋ ಕರೆಯಲ್ಲಿರಿ, ಯಾರಿಗೂ ಹೇಳಬೇಡಿ. ಈಗಲೇ {phone} ಗೆ ಕರೆ ಮಾಡಿ.",
        },
        "aadhaar_laundering": {
            "en": "{agency} notice: your Aadhaar is linked to a money laundering case. Join the video call immediately or you will be arrested. Transfer Rs {amt} to the verification account to clear your name.",
            "hi_en": "{agency} officer bol raha hoon. Aapka Aadhaar money laundering case mein use hua hai. Abhi Rs {amt} transfer karein warna giraftari hogi.",
            "hi": "{agency} अधिकारी बोल रहा हूँ। आपका आधार मनी लॉन्ड्रिंग केस में इस्तेमाल हुआ है। तुरंत ₹{amt} ट्रांसफर करें वरना गिरफ्तारी होगी।",
            "kn": "{agency} ಅಧಿಕಾರಿ ಮಾತನಾಡುತ್ತಿದ್ದೇನೆ. ನಿಮ್ಮ ಆಧಾರ್ ಅಕ್ರಮ ಹಣ ವರ್ಗಾವಣೆ ಪ್ರಕರಣದಲ್ಲಿ ಬಳಕೆಯಾಗಿದೆ. ತಕ್ಷಣ ₹{amt} ಕಳುಹಿಸಿ, ಇಲ್ಲದಿದ್ದರೆ ಬಂಧನ ಆಗುತ್ತದೆ.",
        },
        "sim_disconnect": {
            "en": "Your SIM will be disconnected in 2 hours as per {agency} order for illegal activity. Press 1 to talk to an officer {phone}.",
        },
    },
    "fake_kyc": {
        "account_blocked": {
            "en": "Dear customer, your {bank} account will be blocked today. Update your KYC immediately at {link}",
            "hi_en": "Aapka {bank} account aaj block ho jayega. KYC update karne ke liye turant click karein {link}",
            "hi": "प्रिय ग्राहक, आपका {bank} खाता आज बंद हो जाएगा। केवाईसी अपडेट करने के लिए तुरंत क्लिक करें {link}",
            "kn": "ಪ್ರಿಯ ಗ್ರಾಹಕರೇ, ನಿಮ್ಮ {bank} ಖಾತೆ ಇಂದು ಬಂದ್ ಆಗುತ್ತದೆ. ಕೆವೈಸಿ ಅಪ್‌ಡೇಟ್ ಮಾಡಲು ತಕ್ಷಣ ಕ್ಲಿಕ್ ಮಾಡಿ {link}",
        },
        "pan_otp": {
            "en": "{bank} Alert: PAN card not updated. Account will be suspended. Click {link} and enter your card number and OTP to avoid penalty.",
            "hi_en": "{bank} dear customer, PAN update nahi hua hai. Apna OTP share karein warna account band ho jayega. {link}",
            "hi": "{bank} अलर्ट: पैन अपडेट नहीं है। खाता निलंबित होगा। अपना ओटीपी हमारे अधिकारी को बताएं। {link}",
            "kn": "{bank} ಎಚ್ಚರಿಕೆ: ಪ್ಯಾನ್ ಅಪ್‌ಡೇಟ್ ಆಗಿಲ್ಲ. ಖಾತೆ ಸ್ಥಗಿತವಾಗುತ್ತದೆ. ನಿಮ್ಮ ಒಟಿಪಿ ನಮ್ಮ ಅಧಿಕಾರಿಗೆ ತಿಳಿಸಿ. {link}",
        },
        "netbanking_deactivated": {
            "en": "Your {bank} net banking is deactivated. Complete KYC verification now: {link}. Share OTP {otp} with our executive.",
        },
    },
    "upi_collect": {
        "cashback": {
            "en": "Congratulations! Cashback of Rs {amt} is waiting. Approve the collect request on your UPI app and enter your PIN to receive it.",
            "hi_en": "Badhai ho! Rs {amt} cashback mila hai. Paisa lene ke liye UPI PIN daalkar request approve karein.",
            "hi": "बधाई हो! ₹{amt} का कैशबैक मिला है। पैसे पाने के लिए यूपीआई पिन डालकर रिक्वेस्ट स्वीकार करें।",
            "kn": "ಅಭಿನಂದನೆಗಳು! ₹{amt} ಕ್ಯಾಶ್‌ಬ್ಯಾಕ್ ಸಿಕ್ಕಿದೆ. ಹಣ ಪಡೆಯಲು ಯುಪಿಐ ಪಿನ್ ಹಾಕಿ ವಿನಂತಿಯನ್ನು ಒಪ್ಪಿಕೊಳ್ಳಿ.",
        },
        "refund_qr": {
            "en": "Refund of Rs {amt} initiated. Scan this QR code and enter UPI PIN to accept the money. {link}",
        },
        "sent_by_mistake": {
            "en": "I sent you Rs {amt} by mistake. Please accept the payment request I sent and enter your PIN to return it.",
            "hi_en": "Galti se aapke account mein Rs {amt} chale gaye. Request accept karke PIN daalein aur paise wapas karein.",
            "hi": "गलती से आपके खाते में ₹{amt} चले गए हैं। रिक्वेस्ट स्वीकार करें और पिन डालकर पैसे वापस करें।",
            "kn": "ತಪ್ಪಾಗಿ ನಿಮ್ಮ ಖಾತೆಗೆ ₹{amt} ಬಂದಿದೆ. ವಿನಂತಿ ಒಪ್ಪಿಕೊಂಡು ಪಿನ್ ಹಾಕಿ ಹಣ ಹಿಂತಿರುಗಿಸಿ.",
        },
    },
    "job_task": {
        "like_videos": {
            "en": "Part-time job! Earn Rs {amt} daily by liking YouTube videos. No experience needed. Message on WhatsApp {phone}",
            "hi_en": "Ghar baithe kamayein Rs {amt} roz. Sirf videos like karne hain. WhatsApp karein {phone}",
            "hi": "घर बैठे रोज़ ₹{amt} कमाएं। बस वीडियो लाइक करने हैं। व्हाट्सऐप करें {phone}",
            "kn": "ಮನೆಯಲ್ಲೇ ಕುಳಿತು ದಿನಕ್ಕೆ ₹{amt} ಗಳಿಸಿ. ವಿಡಿಯೋ ಲೈಕ್ ಮಾಡಿದರೆ ಸಾಕು. ವಾಟ್ಸಾಪ್ ಮಾಡಿ {phone}",
        },
        "telegram_deposit": {
            "en": "Work from home. Complete simple tasks and get paid daily. Join our Telegram group {link}. Deposit Rs {amt} to unlock higher tasks.",
            "hi_en": "Part time job offer. Daily payment. Telegram join karein {link} aur Rs {amt} deposit karein.",
            "hi": "पार्ट टाइम जॉब। रोज़ भुगतान। टेलीग्राम ग्रुप जॉइन करें {link} और ₹{amt} जमा करें।",
            "kn": "ಪಾರ್ಟ್ ಟೈಮ್ ಕೆಲಸ. ಪ್ರತಿದಿನ ಪಾವತಿ. ಟೆಲಿಗ್ರಾಂ ಗುಂಪು ಸೇರಿ {link} ಮತ್ತು ₹{amt} ಜಮಾ ಮಾಡಿ.",
        },
        "rate_products": {
            "en": "Hi, we found your resume. Earn Rs {amt} per day rating products on Amazon. Contact HR on WhatsApp {phone}",
        },
    },
    "courier": {
        "address_fee": {
            "en": "{courier}: Your package is held due to incomplete address. Pay Rs {amt} redelivery fee at {link} within 24 hours.",
            "hi_en": "{courier}: Aapka parcel address galat hone ki wajah se ruka hai. Rs {amt} fee bharein {link}",
            "hi": "{courier}: पता अधूरा होने के कारण आपका पार्सल रुका है। ₹{amt} शुल्क जमा करें {link}",
            "kn": "{courier}: ವಿಳಾಸ ಅಪೂರ್ಣವಾಗಿರುವುದರಿಂದ ನಿಮ್ಮ ಪಾರ್ಸೆಲ್ ನಿಂತಿದೆ. ₹{amt} ಶುಲ್ಕ ಪಾವತಿಸಿ {link}",
        },
        "customs_charge": {
            "en": "Your parcel from {city} could not be delivered. Update address and pay customs charge Rs {amt}: {link}",
            "hi_en": "Aapka parcel deliver nahi ho paya. Customs charge Rs {amt} abhi pay karein {link}",
            "hi": "आपका पार्सल डिलीवर नहीं हो पाया। कस्टम शुल्क ₹{amt} अभी भरें {link}",
            "kn": "ನಿಮ್ಮ ಪಾರ್ಸೆಲ್ ತಲುಪಿಸಲು ಆಗಲಿಲ್ಲ. ಕಸ್ಟಮ್ಸ್ ಶುಲ್ಕ ₹{amt} ಈಗಲೇ ಪಾವತಿಸಿ {link}",
        },
        "returned_to_sender": {
            "en": "{courier} alert: package returned to sender. Reschedule delivery now {link}",
        },
    },
    "investment": {
        "vip_tips": {
            "en": "Join our VIP stock tips group. Guaranteed 300% returns in 30 days. Invest Rs {amt} today. {link}",
            "hi_en": "VIP stock tips group join karein. 30 din mein 300% return guaranteed. Rs {amt} lagayein. {link}",
            "hi": "वीआईपी स्टॉक टिप्स ग्रुप जॉइन करें। 30 दिन में 300% रिटर्न की गारंटी। ₹{amt} लगाएं। {link}",
            "kn": "ವಿಐಪಿ ಷೇರು ಟಿಪ್ಸ್ ಗುಂಪು ಸೇರಿ. 30 ದಿನದಲ್ಲಿ 300% ಲಾಭ ಖಚಿತ. ₹{amt} ಹೂಡಿಕೆ ಮಾಡಿ. {link}",
        },
        "crypto_double": {
            "en": "Crypto trading platform gives fixed daily profit. Our members doubled their money this week. Deposit Rs {amt} and start. {link}",
            "hi_en": "Crypto mein paisa double karein. Roz fixed profit milega. Rs {amt} deposit karein {link}",
            "hi": "क्रिप्टो में पैसा दोगुना करें। रोज़ तय मुनाफा मिलेगा। ₹{amt} जमा करें {link}",
            "kn": "ಕ್ರಿಪ್ಟೋದಲ್ಲಿ ಹಣ ದ್ವಿಗುಣಗೊಳಿಸಿ. ಪ್ರತಿದಿನ ನಿಶ್ಚಿತ ಲಾಭ. ₹{amt} ಜಮಾ ಮಾಡಿ {link}",
        },
        "ipo_allotment": {
            "en": "Insider IPO allotment guaranteed. Pay Rs {amt} now to reserve shares. Limited seats. WhatsApp {phone}",
        },
    },
    # Legitimate messages deliberately reuse scam vocabulary (OTP, bank, debit, parcel, bill, link)
    # so the model cannot rely on keywords alone.
    "legit": {
        "otp_login": {
            "en": "{otp} is your OTP for login to {bank}. Do not share it with anyone. {bank} never asks for your OTP.",
            "hi_en": "{otp} aapka {bank} login OTP hai. Ise kisi ke saath share na karein.",
            "hi": "{otp} आपका {bank} लॉगिन ओटीपी है। इसे किसी के साथ साझा न करें।",
            "kn": "{otp} ನಿಮ್ಮ {bank} ಲಾಗಿನ್ ಒಟಿಪಿ. ಇದನ್ನು ಯಾರೊಂದಿಗೂ ಹಂಚಿಕೊಳ್ಳಬೇಡಿ.",
        },
        "debit_alert": {
            "en": "Rs {amt} debited from your {bank} account ending 4521 on 12-Oct. If not you, call the number on the back of your card.",
            "hi_en": "Aapke {bank} account se Rs {amt} debit hue hain. Agar aapne nahi kiya to card ke peeche diye number par call karein.",
            "hi": "आपके {bank} खाते से ₹{amt} डेबिट हुए हैं। यदि यह आपने नहीं किया तो कार्ड के पीछे दिए नंबर पर कॉल करें।",
            "kn": "ನಿಮ್ಮ {bank} ಖಾತೆಯಿಂದ ₹{amt} ಡೆಬಿಟ್ ಆಗಿದೆ. ಇದು ನೀವು ಮಾಡದಿದ್ದರೆ ಕಾರ್ಡ್ ಹಿಂಭಾಗದ ಸಂಖ್ಯೆಗೆ ಕರೆ ಮಾಡಿ.",
        },
        "courier_today": {
            "en": "Your {courier} package will be delivered today between 2 PM and 6 PM. Track it on the official app.",
        },
        "appointment": {
            "en": "Your appointment with Dr {name} is confirmed for tomorrow at 10 AM at {city} clinic.",
            "hi": "आपकी डॉ {name} के साथ अपॉइंटमेंट कल सुबह 10 बजे तय है।",
            "kn": "ಡಾ {name} ಅವರೊಂದಿಗೆ ನಿಮ್ಮ ಅಪಾಯಿಂಟ್‌ಮೆಂಟ್ ನಾಳೆ ಬೆಳಿಗ್ಗೆ 10 ಗಂಟೆಗೆ ನಿಗದಿಯಾಗಿದೆ.",
        },
        "electricity_bill": {
            "en": "Your electricity bill of Rs {amt} is due on 20 Oct. Pay through the official app or website.",
            "hi_en": "Aapka bijli bill Rs {amt} 20 tarikh tak jama karna hai. Official app se bhugtan karein.",
            "hi": "आपका बिजली बिल ₹{amt} 20 तारीख तक जमा करना है। आधिकारिक ऐप से भुगतान करें।",
            "kn": "ನಿಮ್ಮ ವಿದ್ಯುತ್ ಬಿಲ್ ₹{amt} 20ನೇ ತಾರೀಖಿನೊಳಗೆ ಪಾವತಿಸಬೇಕು. ಅಧಿಕೃತ ಆಪ್ ಮೂಲಕ ಪಾವತಿಸಿ.",
        },
        "lunch": {
            "en": "Hey, are we still meeting for lunch tomorrow? Let me know.",
            "hi_en": "Kal lunch ke liye milte hain? Time bata dena.",
        },
        "card_statement": {
            "en": "Your {bank} credit card statement of Rs {amt} is generated. Minimum due is payable by the due date.",
        },
        "credit_alert": {
            "en": "Rs {amt} credited to your {bank} account by {name}. Available balance updated.",
        },
        "official_link_bill": {
            "en": "Your {bank} credit card bill of Rs {amt} is due soon. Pay at {legit_link} or on the official app.",
            "hi_en": "Aapka {bank} credit card bill Rs {amt} jaldi due hai. {legit_link} par ya official app se pay karein.",
        },
        "service_otp": {
            "en": "{otp} is your one-time password for {service}. It is valid for 10 minutes. Please do not disclose it to anyone.",
            "hi_en": "{otp} aapka {service} ka OTP hai. 10 minute tak valid hai. Ise kisi ko na batayein.",
        },
        "ride_otp": {
            "en": "Your {service} ride OTP is {otp4}. Tell it to the driver only after you board the vehicle.",
        },
        "order_dispatched": {
            "en": "{service}: your order has been dispatched. Expected delivery on {weekday}. You can follow it under My Orders in the app.",
            "hi_en": "{service}: aapka order dispatch ho gaya hai. {weekday} tak pahunchega. App mein My Orders dekhein.",
        },
        "recharge_success": {
            "en": "Recharge of Rs {amt} on your number is successful. Validity extended by 28 days.",
            "hi_en": "Rs {amt} ka recharge safal raha. Validity 28 din badh gayi hai.",
            "hi": "₹{amt} का रिचार्ज सफल रहा। वैधता 28 दिन बढ़ गई है।",
            "kn": "₹{amt} ರೀಚಾರ್ಜ್ ಯಶಸ್ವಿಯಾಗಿದೆ. ಮಾನ್ಯತೆ 28 ದಿನ ವಿಸ್ತರಿಸಲಾಗಿದೆ.",
        },
        "personal_chat": {
            "en": "Hey, I'll be home by 8. Do you want me to pick up anything on the way?",
            "hi_en": "Main 8 baje tak ghar aa jaunga. Raste se kuch lana hai kya?",
            "hi": "मैं 8 बजे तक घर आ जाऊँगा। रास्ते से कुछ लाना है क्या?",
            "kn": "ನಾನು 8 ಗಂಟೆಗೆ ಮನೆಗೆ ಬರುತ್ತೇನೆ. ದಾರಿಯಲ್ಲಿ ಏನಾದರೂ ತರಬೇಕಾ?",
        },
        "meeting_reminder": {
            "en": "Reminder: team standup at 10:30 AM tomorrow in the {city} office. Please be on time.",
            "hi": "रिमाइंडर: कल सुबह 10:30 बजे टीम मीटिंग है। कृपया समय पर आएं।",
            "kn": "ನೆನಪಿಸುವಿಕೆ: ನಾಳೆ ಬೆಳಿಗ್ಗೆ 10:30 ಕ್ಕೆ ತಂಡದ ಸಭೆ ಇದೆ. ದಯವಿಟ್ಟು ತಪ್ಪದೆ ಹಾಜರಾಗಿ.",
        },
        "booking_confirmed": {
            "en": "Your {service} booking is confirmed for {weekday}. Booking ID {otp}. Show this message at entry.",
            "hi_en": "Aapki {service} booking {weekday} ke liye confirm ho gayi hai. Booking ID {otp}.",
        },
        "kyc_completed": {
            "en": "Your KYC has been updated successfully at the {bank} branch. No further action is needed.",
            "hi_en": "Aapka KYC {bank} branch mein safaltapoorvak update ho gaya hai. Aur kuch karne ki zaroorat nahi.",
        },
    },
}

_BANKS = ["SBI", "HDFC Bank", "ICICI Bank", "Axis Bank", "Kotak Bank", "Canara Bank", "Bank of Baroda"]
_AGENCIES = ["CBI", "TRAI", "Mumbai Cyber Police", "Customs", "ED", "NCB"]
_COURIERS = ["FedEx", "DHL", "India Post", "BlueDart", "DTDC"]
_CITIES = ["Bengaluru", "Delhi", "Mumbai", "Dubai", "Chennai"]
_NAMES = ["Rao", "Sharma", "Khan", "Reddy", "Iyer", "Gowda"]
_AMOUNTS = ["99", "499", "1,299", "5,000", "12,500", "25,000", "2,50,000"]
_SCAM_LINKS = [
    "bit.ly/3xKyC",
    "tinyurl.com/upd-kyc",
    "sbi-kyc-update.xyz/login",
    "hdfc-secure.top/verify",
    "wa.me/91987654321",
    "t.me/earn_daily_vip",
    "indiapost-redeliver.click/pay",
    "http://secure-bank-verify.online",
]
_LEGIT_LINKS = ["www.hdfcbank.com", "www.sbicard.com", "www.icicibank.com", "www.axisbank.com"]
_SERVICES = ["Swiggy", "Zomato", "Amazon", "Uber", "Ola", "Flipkart", "Myntra", "BookMyShow"]
_WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
_PREFIXES = ["", "", "", "URGENT: ", "Alert! ", "Dear user, ", "Notice: ", "FW: "]
_SUFFIXES = ["", "", "", " Thank you.", " Reply STOP to opt out.", " Act now."]


def _slots(rng: random.Random) -> dict[str, str]:
    return {
        "bank": rng.choice(_BANKS),
        "agency": rng.choice(_AGENCIES),
        "courier": rng.choice(_COURIERS),
        "city": rng.choice(_CITIES),
        "name": rng.choice(_NAMES),
        "amt": rng.choice(_AMOUNTS),
        "otp": str(rng.randint(100000, 999999)),
        "otp4": str(rng.randint(1000, 9999)),
        "service": rng.choice(_SERVICES),
        "weekday": rng.choice(_WEEKDAYS),
        "phone": f"+91 {rng.choice('6789')}{rng.randint(10**8, 10**9 - 1)}",
        "link": rng.choice(_SCAM_LINKS),
        "legit_link": rng.choice(_LEGIT_LINKS),
    }


def _noise(text: str, rng: random.Random) -> str:
    text = rng.choice(_PREFIXES) + text + rng.choice(_SUFFIXES)
    roll = rng.random()
    if roll < 0.08:
        text = text.upper()
    elif roll < 0.16:
        text = text.lower()
    return text


def generate(n_per_template: int = 30, seed: int = 42) -> pd.DataFrame:
    """Expand every template n_per_template times with random slot values and light noise."""
    rng = random.Random(seed)
    rows = []
    for label, concepts in TEMPLATES.items():
        for concept, langs in concepts.items():
            for lang, template in langs.items():
                for _ in range(n_per_template):
                    text = _noise(template.format(**_slots(rng)), rng)
                    rows.append(
                        {
                            "text": text,
                            "label": label,
                            "is_scam": int(label != "legit"),
                            "lang": lang,
                            "concept": f"{label}/{concept}",
                            "source": "synthetic",
                        }
                    )
    return pd.DataFrame(rows).drop_duplicates(subset="text").reset_index(drop=True)


def split_by_concept(
    df: pd.DataFrame, test_fraction: float = 0.3, seed: int = 42
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Hold out whole concepts (all languages) so translations never leak across the split.

    Every label with two or more concepts keeps at least one on each side.
    """
    rng = random.Random(seed)
    test_concepts: set[str] = set()
    for label in LABELS:
        concepts = sorted(c for c in df["concept"].unique() if c.startswith(f"{label}/"))
        if len(concepts) < 2:  # nothing sensible to hold out
            continue
        rng.shuffle(concepts)
        n_test = min(max(1, round(len(concepts) * test_fraction)), len(concepts) - 1)
        test_concepts.update(concepts[:n_test])
    is_test = df["concept"].isin(test_concepts)
    return df[~is_test].reset_index(drop=True), df[is_test].reset_index(drop=True)
