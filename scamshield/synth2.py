"""Compositional synthetic data: many surface forms from a few hundred building blocks.

Scam messages are assembled as  [opener] + pretext + [pressure] + action , so one scam *type* shows up with
many different pretexts, pressure phrases and calls to action. Each pretext is a "concept" (for example
"fake_kyc/sim_kyc"), and train/test splits hold out whole concepts, which measures whether the model copes
with a pretext it has not seen.

DELIBERATELY NOT COVERED (kept out so we can measure generalisation to unseen scam kinds, see
tests/locked_test.csv column `novel`): relative-in-custody, romance or gift-parcel, game giveaways,
wrong-number crypto chats and LPG-subsidy phishing. Do not add them here without re-labelling that set.

Only English and Hinglish are composed. Hindi and Kannada still come from the hand-drafted templates in
synth.py. All non-English text was drafted by an AI assistant and needs native-speaker review.
"""

from __future__ import annotations

import random

import pandas as pd

_BRANDS = ["SBI", "HDFC Bank", "ICICI Bank", "Axis Bank", "Kotak", "Canara Bank", "Paytm", "PhonePe", "Amazon",
           "Flipkart", "Jio", "Airtel", "Bank of Baroda", "PNB"]
_WALLETS = ["Paytm", "PhonePe", "Amazon Pay", "Mobikwik", "Airtel Money"]
_AGENCIES = ["CBI", "TRAI", "Mumbai Cyber Police", "Customs", "ED", "NCB", "Delhi Police", "RBI"]
_COURIERS = ["FedEx", "DHL", "India Post", "BlueDart", "DTDC", "Delhivery", "Ecom Express"]
_NAMES = ["Rao", "Sharma", "Khan", "Reddy", "Iyer", "Gowda", "Singh", "Patel", "Nair"]
_AMT = ["99", "499", "1,299", "2,999", "5,000", "12,500", "25,000"]
_BIG = ["5 lakh", "10 lakh", "25 lakh", "12,00,000", "50,000", "2,50,000"]
_FEE = ["25", "49", "199", "999", "1,500", "2,000", "4,500"]
_TLD = ["xyz", "top", "click", "online", "live", "buzz", "icu"]
_SLUG = ["verify", "update", "secure", "kyc", "claim", "refund", "login", "pay", "redeliver"]
_SHORT = ["bit.ly/3xKyC", "tinyurl.com/kyc-now", "t.me/earn_daily_vip", "wa.me/919876543210", "rb.gy/a8x2k"]
_MERCHANTS = ["BigBasket", "Swiggy", "Zomato", "Amazon", "Flipkart", "Uber", "Ola", "Myntra", "Chai Point", "Reliance Fresh",
              "Apollo Pharmacy", "BookMyShow", "Dmart"]
_BANKS = ["SBI", "HDFC Bank", "ICICI Bank", "Axis Bank", "Kotak Bank", "Canara Bank", "Union Bank"]
_CITIES = ["Bengaluru", "Delhi", "Mumbai", "Chennai", "Hyderabad", "Pune", "Mysuru"]
_LEGIT_LINKS = ["amzn.in/d/{r}", "fkrt.it/{r}", "www.bluedart.com/tracking", "www.indiapost.gov.in/track", "www.sbi.co.in",
                "www.hdfcbank.com", "www.icicibank.com", "www.axisbank.com", "myjio.jio.com", "www.airtel.in"]
_WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
_ALNUM = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _slots(rng: random.Random) -> dict[str, str]:
    brand = rng.choice(_BRANDS)
    slug = rng.choice(_SLUG)
    if rng.random() < 0.55:  # lookalike domain
        link = f"{brand.split()[0].lower()}-{slug}.{rng.choice(_TLD)}/{rng.choice(_SLUG)}"
        if rng.random() < 0.3:
            link = "https://" + link
    else:
        link = rng.choice(_SHORT)
    rand = "".join(rng.choice(_ALNUM) for _ in range(7))
    return {
        "legit_link": rng.choice(_LEGIT_LINKS).format(r=rand),
        "hash": "".join(rng.choice(_ALNUM) for _ in range(11)),
        "weekday": rng.choice(_WEEKDAYS),
        "brand": brand,
        "wallet": rng.choice(_WALLETS),
        "agency": rng.choice(_AGENCIES),
        "courier": rng.choice(_COURIERS),
        "name": rng.choice(_NAMES),
        "officer": f"Officer {rng.choice(_NAMES)}",
        "amt": rng.choice(_AMT),
        "big": rng.choice(_BIG),
        "fee": rng.choice(_FEE),
        "days": str(rng.choice([3, 7, 10, 15, 30])),
        "phone": f"{rng.choice('6789')}{rng.randint(10**8, 10**9 - 1)}",
        "link": link,
        "merchant": rng.choice(_MERCHANTS),
        "bank": rng.choice(_BANKS),
        "last4": str(rng.randint(1000, 9999)),
        "ref": str(rng.randint(10**8, 10**12 - 1)),
        "otp": str(rng.randint(100000, 999999)),
        "otp4": str(rng.randint(1000, 9999)),
        "city": rng.choice(_CITIES),
        "date": f"{rng.randint(1, 28)}-Oct",
        "hour": str(rng.randint(1, 11)),
    }


OPENERS = {
    "en": ["", "", "Dear customer,", "Dear user,", "Sir,", "Hello,", "ALERT:", "URGENT:", "Notice:", "Hi,", "Dear {name} ji,"],
    "hi_en": ["", "", "Priya grahak,", "Sir,", "Namaste,", "ALERT:", "Zaroori suchna:", "Dear customer,"],
}

PRESSURE = {
    "en": ["", "", "", "Act now.", "Do it today to avoid penalty.", "Within 24 hours.", "Within 2 hours.", "Immediately.",
           "This is your last warning.", "Offer valid for today only.", "Failure to respond will lead to legal action."],
    "hi_en": ["", "", "", "Abhi karein.", "Aaj hi karein warna penalty lagegi.", "24 ghante mein.", "Turant.",
              "Yeh aakhri chetavani hai.", "Offer sirf aaj ke liye."],
}

# scam[label][concept] = {lang: [pretext variants]};  ACTIONS[label][lang] = [calls to action]
SCAM: dict[str, dict[str, dict[str, list[str]]]] = {
    "fake_kyc": {
        "account_blocked": {"en": ["Your {brand} account will be blocked today.", "Your {brand} account has been suspended.",
                                   "Your {brand} net banking will be deactivated within 2 hours."],
                            "hi_en": ["Aapka {brand} account aaj band ho jayega.", "Aapka {brand} net banking suspend ho gaya hai."]},
        "kyc_expired": {"en": ["Your {brand} KYC has expired.", "KYC verification pending for your {brand} account.",
                               "Your {wallet} KYC is incomplete."],
                        "hi_en": ["Aapka {brand} KYC expire ho gaya hai.", "{wallet} KYC pending hai."]},
        "pan_unlinked": {"en": ["PAN card not linked to your {brand} account.", "Your PAN is blocked.",
                                "Your PAN and Aadhaar are not updated with {brand}."],
                         "hi_en": ["Aapka PAN {brand} se link nahi hai.", "Aapka PAN block ho gaya hai."]},
        "card_deactivated": {"en": ["Your {brand} debit card has been deactivated.", "Your credit card will be blocked due to unpaid reward redemption.",
                                    "Reward points worth Rs {amt} on your {brand} card expire today."],
                             "hi_en": ["Aapka {brand} debit card deactivate ho gaya hai.", "Aapke card ke reward points aaj expire honge."]},
        "sim_kyc": {"en": ["Your SIM card will be disconnected in 2 hours due to incomplete KYC.", "Your {brand} number will be deactivated today.",
                           "Your mobile number will be blocked as per new rules."],
                    "hi_en": ["Aapka SIM 2 ghante mein band ho jayega, KYC adhoora hai.", "Aapka number aaj block ho jayega."]},
        "fastag_wallet": {"en": ["Your FASTag will be blacklisted.", "Your {wallet} wallet will be frozen.", "Your toll tag KYC has expired."],
                          "hi_en": ["Aapka FASTag blacklist ho jayega.", "Aapka {wallet} wallet freeze ho jayega."]},
    },
    "upi_collect": {
        "cashback": {"en": ["Congratulations! You have won cashback of Rs {amt}.", "Cashback of Rs {amt} is waiting for you.",
                            "You have received a reward of Rs {amt} from {brand}."],
                     "hi_en": ["Badhai ho! Aapko Rs {amt} ka cashback mila hai.", "{brand} se Rs {amt} ka reward mila hai."]},
        "refund_ready": {"en": ["Your {brand} refund of Rs {amt} is ready.", "Refund of Rs {amt} has been initiated.",
                                "Your electricity bill refund of Rs {amt} is approved."],
                         "hi_en": ["Aapka Rs {amt} ka refund ready hai.", "Rs {amt} ka refund initiate ho gaya hai."]},
        "sent_by_mistake": {"en": ["I sent Rs {amt} to your number by mistake.", "Wrong payment of Rs {amt} reached your account."],
                            "hi_en": ["Galti se aapke number par Rs {amt} chale gaye.", "Mera Rs {amt} ka payment galat number par gaya."]},
    },
    "digital_arrest": {
        "parcel_illegal": {"en": ["This is {agency} {officer}. A parcel in your name contains illegal items.",
                                  "A parcel booked with your Aadhaar was seized and has banned drugs."],
                           "hi_en": ["Main {agency} officer bol raha hoon. Aapke naam ke parcel mein illegal saaman mila hai."]},
        "aadhaar_laundering": {"en": ["Your Aadhaar is linked to a money laundering case.", "A case has been registered against you at {agency}.",
                                      "Your bank account was used in a fraud."],
                               "hi_en": ["Aapka Aadhaar money laundering case se juda hai.", "Aapke khilaf {agency} mein case darj hua hai."]},
        "sim_illegal": {"en": ["Your mobile number is involved in illegal activity, {agency} complaint received.",
                               "Your number was used for harassing calls and {agency} has filed a report."],
                        "hi_en": ["Aapka mobile number illegal activity mein use hua hai, {agency} ko shikayat mili hai."]},
    },
    "job_task": {
        "like_videos": {"en": ["Earn Rs {amt} daily by liking YouTube videos.", "Part-time job: like and subscribe to channels, earn Rs {amt} per day."],
                        "hi_en": ["Ghar baithe Rs {amt} roz kamayein, bas videos like karni hain."]},
        "copy_paste": {"en": ["Work from home, copy-paste work, Rs {amt} per day.", "Data entry from home, salary Rs {amt} per day, no experience needed."],
                       "hi_en": ["Ghar se kaam, data entry, Rs {amt} roz. Koi experience nahi chahiye."]},
        "rate_products": {"en": ["Rate products on {brand} and earn Rs {amt} per task.", "Review hotels on Google Maps and get Rs {amt} per task."],
                          "hi_en": ["{brand} par products rate karein aur har task par Rs {amt} kamayein."]},
        "resume_found": {"en": ["We found your resume. Part-time job offer, Rs {amt} per day.", "Hi, I am from HR. You are shortlisted for a remote job, salary Rs {amt} per day."],
                         "hi_en": ["Aapka resume mila. Part-time job offer, Rs {amt} per din."]},
    },
    "courier": {
        "package_held": {"en": ["Your {courier} package is held at the warehouse.", "Your {courier} shipment is on hold."],
                        "hi_en": ["Aapka {courier} parcel warehouse mein ruka hua hai."]},
        "address_issue": {"en": ["Your parcel could not be delivered due to incomplete address.", "Delivery failed: house number missing."],
                          "hi_en": ["Aapka parcel address adhoora hone ki wajah se deliver nahi hua."]},
        "customs_pending": {"en": ["Customs clearance pending for your parcel.", "Your international parcel is stuck at customs."],
                            "hi_en": ["Aapka parcel customs mein atka hai."]},
    },
    "investment": {
        "vip_tips": {"en": ["Join our VIP stock tips group, guaranteed returns.", "Our SEBI-registered expert gives 100% accurate intraday calls."],
                     "hi_en": ["Hamare VIP stock tips group mein judiye, returns guaranteed."]},
        "crypto_fixed": {"en": ["Our crypto platform gives fixed daily profit.", "Bitcoin mining app doubles your deposit in {days} days."],
                         "hi_en": ["Hamara crypto platform roz fixed profit deta hai.", "Crypto app mein paisa {days} din mein double."]},
        "ipo_allotment": {"en": ["IPO allotment guaranteed, limited seats.", "Pre-IPO shares at a huge discount, guaranteed listing gains."],
                          "hi_en": ["IPO allotment guaranteed, seats limited."]},
        "returns_app": {"en": ["Trading app with 20% weekly returns, thousands already profited.", "Double your money in {days} days, risk-free."],
                        "hi_en": ["Trading app mein har hafte 20% return, hazaaron log kama rahe hain."]},
    },
    "other_scam": {
        "lottery": {"en": ["Congratulations! You have won Rs {big} in the {brand} lucky draw.", "You are the winner of the KBC lottery worth Rs {big}.",
                           "Your number has been selected for a prize of Rs {big}."],
                    "hi_en": ["Badhai ho! Aapne {brand} lucky draw mein Rs {big} jeete hain."]},
        "loan_app": {"en": ["Instant loan up to Rs {big}, no CIBIL check.", "Get Rs {big} in 5 minutes, no documents needed."],
                     "hi_en": ["Turant loan Rs {big} tak, CIBIL check nahi."]},
        "challan_refund": {"en": ["E-challan of Rs {amt} is pending for your vehicle.", "Income tax refund of Rs {amt} is approved.",
                                  "Your traffic fine of Rs {amt} is overdue."],
                           "hi_en": ["Aapki gaadi par Rs {amt} ka e-challan pending hai.", "Income tax refund Rs {amt} approve ho gaya hai."]},
        "electricity": {"en": ["Your electricity connection will be disconnected tonight as your previous bill is not updated.",
                               "Electricity bill unpaid, power will be cut at 9:30 PM."],
                        "hi_en": ["Aapka bijli ka connection aaj raat kat jayega, pichla bill update nahi hua."]},
    },
}

ACTIONS = {
    "fake_kyc": {"en": ["Update now at {link}", "Click {link} to verify.", "Verify at {link} and enter your card number and CVV.",
                        "Share the OTP you receive with our executive.", "Call {phone} immediately.", "Complete KYC here: {link}",
                        "Reply with your PAN and OTP."],
                 "hi_en": ["Abhi update karein: {link}", "Verify karne ke liye click karein {link}", "Apna OTP hamare executive ko batayein.",
                           "{phone} par turant call karein."]},
    "upi_collect": {"en": ["Approve the request and enter your UPI PIN to receive it.", "Scan this QR and enter your PIN to accept the money.",
                           "Accept the collect request on {wallet} and enter your PIN.", "Enter your UPI PIN to claim it. {link}"],
                    "hi_en": ["Request approve karke UPI PIN daalein, paisa mil jayega.", "QR scan karein aur PIN daalkar paise receive karein.",
                              "Collect request accept karein aur PIN enter karein."]},
    "digital_arrest": {"en": ["Join the video call now and do not disconnect.", "Do not tell anyone, you are under digital arrest.",
                              "Stay on the video call until verification is complete.", "Transfer Rs {amt} to the safe account for verification.",
                              "Call {phone} now or you will be arrested."],
                       "hi_en": ["Abhi video call par aaiye, kisi ko mat batana.", "Aap digital arrest mein hain, call disconnect mat karein.",
                                 "Verification ke liye Rs {amt} safe account mein bhejein.", "Warna giraftari ho jayegi."]},
    "job_task": {"en": ["Message on WhatsApp {phone}.", "Join Telegram {link}.", "Pay Rs {fee} refundable registration fee to confirm.",
                        "Deposit Rs {fee} to unlock higher tasks.", "Contact HR on WhatsApp {phone}.", "Apply now: {link}"],
                 "hi_en": ["WhatsApp karein {phone}.", "Telegram join karein {link}.", "Registration ke liye Rs {fee} deposit karein.",
                           "HR se sampark karein {phone}."]},
    "courier": {"en": ["Pay Rs {fee} delivery fee at {link}", "Update address at {link}", "Reschedule delivery: {link}",
                       "Pay customs charge Rs {amt}: {link}", "Confirm details and pay Rs {fee} to release it."],
                "hi_en": ["Rs {fee} fee bharein {link}", "Address update karein {link}", "Customs charge Rs {amt} abhi pay karein {link}"]},
    "investment": {"en": ["Deposit Rs {amt} to start.", "WhatsApp {phone} now.", "Join {link}", "Minimum investment Rs {amt}.",
                          "Pay Rs {amt} to reserve your slot.", "Limited slots, join today: {link}"],
                   "hi_en": ["Rs {amt} deposit karke shuru karein.", "{phone} par WhatsApp karein.", "Abhi join karein {link}"]},
    "other_scam": {"en": ["Pay processing fee Rs {fee} to claim.", "Contact our manager on WhatsApp {phone}.", "Pay at {link}",
                          "Call {officer} on {phone} immediately.", "Share your bank account number and Aadhaar to receive it.",
                          "Install our app {link} and register.", "Click {link} to proceed."],
                   "hi_en": ["Claim karne ke liye Rs {fee} processing fee bharein.", "Manager ko WhatsApp karein {phone}.", "{link} par pay karein",
                             "{phone} par turant call karein."]},
}

# Genuine messages. Deliberately reuse scam vocabulary (OTP, KYC, account, link, bank, parcel, refund, blocked).
LEGIT: dict[str, dict[str, list[str]]] = {
    "otp_delivery": {"en": [
        "{otp} is your OTP for {merchant} login. Valid for 10 minutes. Do not share it with anyone.",
        "Your {bank} OTP is {otp}. Never share it with anyone, including bank staff.",
        "OTP: {otp}. Use it to complete your payment of Rs {amt} on {merchant}. Do not share.",
        "Your {merchant} ride OTP is {otp4}. Tell it to the driver only after you board.",
        "Delivery OTP: {otp4}. Share it only with the delivery executive at your door.",
        "Use code {otp} to verify your mobile number on {merchant}. It expires in 5 minutes."],
        "hi_en": ["{otp} aapka {merchant} OTP hai. Kisi ke saath share na karein.", "Aapka delivery OTP {otp4} hai, sirf delivery agent ko dein."]},
    "bank_debit_credit": {"en": [
        "INR {amt}.00 debited from A/c XX{last4} on {date} at {merchant}. Not you? Call the number on your card.",
        "Rs {amt} credited to your {bank} account XX{last4} via UPI. Ref {ref}.",
        "Your a/c XX{last4} is debited by Rs {amt} on {date} via UPI to {merchant}. If not done by you, report to your bank.",
        "{bank}: Rs {amt} withdrawn from ATM on {date}. If this was not you, block your card in the app.",
        "Your payment of Rs {amt} to {merchant} was successful. UPI Ref {ref}.",
        "Salary of Rs {amt} credited to your account XX{last4}. Available balance updated."],
        "hi_en": ["Aapke {bank} account se Rs {amt} UPI se debit hue. Ref {ref}. Agar aapne nahi kiya to bank ko batayein.",
                  "Aapke account mein Rs {amt} jama hue hain. Ref {ref}."]},
    "order_travel": {"en": [
        "Your {merchant} order #{otp4} has been shipped and will arrive by Friday. Track it in the app.",
        "Your {merchant} order is out for delivery today. Rate your experience in the app after delivery.",
        "Your parcel from {merchant} is out for delivery. Keep your phone handy.",
        "Your ticket is confirmed. PNR {ref}, Bengaluru to {city} on {date}.",
        "Flight reminder: departs {date} at 07:45. Web check-in is open on the airline's website.",
        "Your {merchant} booking is confirmed for Saturday. Booking ID {otp}."],
        "hi_en": ["Aapka {merchant} order kal tak deliver ho jayega. App mein track karein.", "Aapki booking confirm ho gayi hai. ID {otp}."]},
    "bills_reminders": {"en": [
        "Reminder: your electricity bill of Rs {amt} is due on {date}. Pay through the official app or website.",
        "Your credit card statement of Rs {amt} is generated. Pay by the due date using the bank's official app.",
        "Your {merchant} subscription of Rs {amt} was renewed successfully. Manage it in account settings.",
        "Recharge of Rs {amt} on your number is successful. Validity extended by 28 days.",
        "Your insurance premium of Rs {amt} is due on {date}. Pay on the official website."],
        "hi_en": ["Aapka bijli bill Rs {amt} {date} tak jama karna hai. Official app se pay karein.", "Aapka Rs {amt} ka recharge safal raha."]},
    "appointments_work": {"en": [
        "Your appointment with Dr {name} is confirmed for tomorrow at {hour}:30 PM at the {city} clinic.",
        "Reminder: team standup at 10:30 AM tomorrow. Please join on time.",
        "Interview scheduled for Monday {hour} AM at our {city} office. Please carry your ID and resume. Reply YES to confirm.",
        "Hi, running 10 mins late. Start without me, I will join on the call.",
        "I have sent the project files on email. Let me know if you face any issue opening them.",
        "The semester exam timetable has been published on the college portal. Check your login for details.",
        "Society notice: water supply will be off tomorrow from 10 AM to 1 PM for tank cleaning."],
        "hi_en": ["Kal subah {hour} baje meeting hai, time par aana.", "Bhai aaj raat ka plan kya hai? Dinner ke liye chalein?",
                  "Mummy, maine Rs {amt} bhej diye hain, check kar lena."]},
    "safety_awareness_kyc": {"en": [
        "Please do not share your OTP, PIN or password with anyone. Bank officials never ask for them.",
        "Beware of fraud calls. {bank} never asks for your card number, CVV or OTP.",
        "Your KYC has been updated successfully at the {bank} branch. No further action is needed.",
        "Your KYC documents were received and verified. Thank you for banking with {bank}.",
        "Your Aadhaar address update request was received. Track its status on the official UIDAI website with your URN.",
        "Your refund of Rs {amt} for the cancelled order has been processed to your original payment method in 5 to 7 working days."],
        "hi_en": ["Kripya apna OTP ya PIN kisi ke saath share na karein. Bank kabhi ye nahi maangta.",
                  "Aapka KYC {bank} branch mein update ho gaya hai. Aur kuch karne ki zaroorat nahi."]},
    "delivery_updates": {"en": [
        "{courier}: Your shipment {ref} is out for delivery today. Track it at {legit_link}",
        "Your {merchant} package will be delivered by {weekday}. Track: {legit_link}",
        "Hi, your {courier} delivery agent is nearby. Please keep Rs {amt} ready for cash on delivery.",
        "Your order {ref} was delivered at your doorstep. Not received? Contact support in the {merchant} app.",
        "Your {courier} parcel is delayed due to heavy rain. New delivery date: {date}. No action is needed from you.",
        "Your {merchant} return request is approved. The pickup agent will visit on {weekday}. Keep the item packed.",
        "Your {merchant} order will arrive today between 2 PM and 6 PM. Track it in the app."],
        "hi_en": ["Aapka {courier} parcel aaj deliver hoga. Track karein: {legit_link}",
                  "Aapka {merchant} order {weekday} tak pahunchega. Track: {legit_link}",
                  "Aapka parcel delay ho gaya hai, nayi date {date}. Aapko kuch karne ki zaroorat nahi."]},
    "otp_formats": {"en": [
        "<#> {otp} is your {merchant} verification code. {hash}",
        "{otp} is the OTP for your transaction of Rs {amt} at {merchant}. Valid for 10 mins. Do not disclose to anyone.",
        "Dear customer, {otp} is your one time password for {bank}. Do not share it with anyone. Not requested by you? Call the number on your card.",
        "Your {merchant} verification code is {otp}. Don't share this code with anyone; our employees will never ask for it.",
        "Use {otp} as your {merchant} login code. If you did not request this, ignore this message.",
        "{otp} is your {bank} NetBanking OTP. Valid for 5 minutes. Never share it with anyone."],
        "hi_en": ["Aapka {merchant} verification code {otp} hai. Kisi ko na batayein.",
                  "{otp} aapka {bank} OTP hai. 5 minute tak valid. Kisi ke saath share na karein."]},
    "bank_official_links": {"en": [
        "Dear {bank} customer, your e-statement for {date} is ready. Download it from {legit_link} or the official app.",
        "{bank}: Your debit card ending {last4} is due for renewal. Visit your nearest branch or {legit_link}",
        "Your {bank} credit card bill of Rs {amt} is due soon. Pay at {legit_link} or on the official app.",
        "{bank}: Your account statement is available. Log in to {legit_link} to view it."],
        "hi_en": ["Aapka {bank} e-statement ready hai. {legit_link} ya official app se download karein.",
                  "Aapka {bank} bill Rs {amt} jaldi due hai. {legit_link} par pay karein."]},
    "telecom_utility": {"en": [
        "Your {brand} postpaid bill of Rs {amt} is generated. Pay by {date} on the {brand} app to avoid late fee.",
        "Your gas cylinder booking is confirmed. Delivery expected in 2 days.",
        "Your DTH recharge of Rs {amt} was successful.",
        "Your broadband plan renews on {date}. Rs {amt} will be auto-debited from your registered account.",
        "Dear customer, your {brand} data pack of Rs {amt} has been activated. Validity 28 days."],
        "hi_en": ["Aapka {brand} bill Rs {amt} generate ho gaya hai. {date} tak app se pay karein.",
                  "Aapka gas cylinder booking confirm ho gaya hai."]},
    "everyday_chat": {"en": [
        "Bro are you coming tonight?", "Call me when you are free.", "Ok done, will transfer by evening.",
        "Reached home. Thanks for the ride!", "Please send the notes for chapter 4.",
        "Happy birthday! Have a great year ahead.", "Mom is asking when you will be home for dinner.",
        "Can you share the address? I will leave in 10 mins.", "Meeting moved to 4 PM. Please update your calendar.",
        "Great job on the presentation today!", "Don't forget to carry the documents tomorrow.",
        "I'll pay you back on Monday, hope that's okay.", "Where are you? We are waiting at the gate."],
        "hi_en": ["Bhai kal exam ke notes bhej dena.", "Theek hai, shaam tak paise bhej dunga.", "Pahunch gaya ghar, thanks!",
                  "Aaj raat khana ghar pe hai, aa jana.", "Kal subah 7 baje station pe milte hain.",
                  "Beta, dawai le li na? Time par kha lena.", "Meeting 4 baje shift ho gayi hai."]},
}


def _fill(template: str, slots: dict[str, str]) -> str:
    return template.format_map(slots)


def _noise(text: str, rng: random.Random) -> str:
    roll = rng.random()
    if roll < 0.06:
        text = text.upper()
    elif roll < 0.12:
        text = text.lower()
    if rng.random() < 0.08:
        text = text.replace(". ", " ")
    return text


def generate_compositional(n_per_concept: int = 60, seed: int = 7) -> pd.DataFrame:
    """Return a dataframe with columns text,label,is_scam,lang,concept,source."""
    rng = random.Random(seed)
    rows: list[dict] = []

    for label, concepts in SCAM.items():
        for concept, langs in concepts.items():
            for lang, pretexts in langs.items():
                for _ in range(n_per_concept):
                    slots = _slots(rng)
                    parts = [
                        rng.choice(OPENERS[lang]),
                        rng.choice(pretexts),
                        rng.choice(PRESSURE[lang]) if rng.random() < 0.5 else "",
                        rng.choice(ACTIONS[label][lang]),
                    ]
                    if rng.random() < 0.15:  # sometimes the call to action comes first
                        parts[1], parts[3] = parts[3], parts[1]
                    text = _noise(_fill(" ".join(p for p in parts if p), slots), rng)
                    rows.append({"text": text, "label": label, "is_scam": 1, "lang": lang,
                                 "concept": f"{label}/{concept}", "source": "synthetic-compositional"})

    for concept, langs in LEGIT.items():
        for lang, templates in langs.items():
            for _ in range(n_per_concept * 2):  # genuine messages are the majority in real life
                text = _noise(_fill(rng.choice(templates), _slots(rng)), rng)
                rows.append({"text": text, "label": "legit", "is_scam": 0, "lang": lang,
                             "concept": f"legit/{concept}", "source": "synthetic-compositional"})

    return pd.DataFrame(rows).drop_duplicates(subset="text").reset_index(drop=True)
