from scamshield import rules


def ids(text):
    return {h.id for h in rules.evaluate(text)}


def test_bank_otp_with_warning_is_not_an_otp_request():
    assert "asks_for_otp" not in ids("482913 is your OTP for login to SBI. Do not share it with anyone.")


def test_otp_delivery_message_is_not_an_otp_request():
    assert "asks_for_otp" not in ids("Your Ola ride OTP is 4721. Share it with the driver only when you start the ride.")


def test_asking_for_otp_is_flagged():
    assert "asks_for_otp" in ids("Your account is blocked. Share your OTP with our executive to reactivate.")


def test_pin_to_receive_money_is_flagged_in_english_and_hindi():
    assert "pin_to_receive" in ids("Cashback waiting. Enter your UPI PIN to receive it.")
    assert "pin_to_receive" in ids("बधाई हो! कैशबैक पाने के लिए यूपीआई पिन डालकर रिक्वेस्ट स्वीकार करें।")


def test_digital_arrest_is_high_confidence():
    hits = rules.evaluate("You are under digital arrest. Stay on the video call.")
    assert rules.combined_score(hits) >= 0.9


def test_ordinary_message_triggers_nothing():
    assert rules.evaluate("Hey, are we still meeting for lunch tomorrow?") == []


def test_words_containing_pin_or_pan_do_not_match():
    assert ids("Shipping to Japan will be delayed; we will block the slot until you confirm.") == set()


def test_normalise_caps_length_and_collapses_whitespace():
    assert len(rules.normalise("a " * 5000)) <= rules.MAX_TEXT_LEN
    assert rules.normalise("a   b\n\nc") == "a b c"


def test_spans_cover_the_flagged_words():
    text = "Dear customer, your SBI account will be blocked today. Update your KYC at sbi-kyc-update.xyz/login"
    marked = {text[a:b] for h in rules.evaluate(text) for a, b in h.spans}
    assert "sbi-kyc-update.xyz/login" in marked
    assert "KYC" in marked


def test_kyc_inside_a_url_is_not_marked_separately():
    text = "Update now at sbi-kyc-update.xyz/login or your account is blocked"
    kyc_hits = [h for h in rules.evaluate(text) if h.id == "kyc_pressure"]
    for h in kyc_hits:
        assert all("sbi-kyc" not in text[a:b] or text[a:b].startswith("sbi") for a, b in h.spans)


def test_otp_delivery_in_other_formats_is_not_an_otp_request():
    for text in (
        "Delivery OTP: 7712. Share it only with the delivery executive at your door.",
        "<#> 482913 is your Swiggy verification code. aB3dE5gH7jK",
        "Your verification code is 8821. Tell it to the driver after boarding.",
    ):
        assert "asks_for_otp" not in ids(text), text


def test_new_scam_kinds_are_flagged():
    cases = {
        "prize_lottery": "Congratulations! You have won Rs 25 lakh in the lucky draw. Pay Rs 4,500 processing fee to claim.",
        "loan_app": "Instant loan up to 5 lakh, no CIBIL check. Install loanquick.apk now.",
        "fine_or_refund_link": "E-challan of Rs 500 pending for your vehicle. Pay at echallan-pay.top",
        "electricity_threat": "Your electricity connection will be disconnected tonight as your previous bill is not updated.",
        "callback_urgency": "Your parcel is held. Call 9810045512 immediately.",
    }
    for rule_id, text in cases.items():
        assert rule_id in ids(text), (rule_id, text)


def test_new_rules_leave_ordinary_messages_alone():
    for text in (
        "Society notice: water supply will be off tomorrow from 10 AM to 1 PM for tank cleaning.",
        "Your electricity bill for September is Rs 1,845. Due date 20 Oct. Pay on the official app.",
        "Your refund of Rs 499 for the cancelled order has been processed to your original payment method.",
        "I wonder if you won the match yesterday?",
        "Hey, you won the bet! Dinner is on me.",
    ):
        assert not ids(text) & {"prize_lottery", "loan_app", "fine_or_refund_link", "electricity_threat"}, text
