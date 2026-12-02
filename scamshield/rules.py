"""Explainable rule layer.

Rules do two jobs: (1) produce human-readable reasons shown to the user, and
(2) act as a safety net for very high-risk patterns (e.g. "enter your UPI PIN to receive money"),
which can never be legitimate because a PIN is only ever needed to SEND money.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

MAX_TEXT_LEN = 2000

# Tokens for sensitive credentials, in English, Hindi, Kannada.
_CREDENTIAL = r"(\botp\b|\bpin\b|\bcvv\b|\bpassword\b|ओटीपी|पिन|ಒಟಿಪಿ|ಪಿನ್)"
# Verbs asking the victim to hand over / enter a credential.
_SHARE_VERBS = (
    r"(share|send|tell|enter|provide|give|daal|daalein|daalkar|batao|bataiye|"
    r"बताएं|बताओ|डालकर|डालें|दर्ज|ಹಾಕಿ|ತಿಳಿಸಿ|ನೀಡಿ)"
)
# Phrases that signal a genuine "do NOT share" warning (typical of real bank OTP messages).
_DO_NOT_SHARE = (
    r"(do not share|don't share|never (ask|share)|never asks|na karein|mat share|"
    r"न करें|साझा न|ಹಂಚಿಕೊಳ್ಳಬೇಡಿ|ಬೇಡಿ)"
)
_RECEIVE = (
    r"(receive|accept|cashback|refund|credited|return it|wapas|lene ke liye|paisa lene|"
    r"पाने|वापस|स्वीकार|कैशबैक|ಪಡೆಯಲು|ಹಿಂತಿರುಗಿ|ಒಪ್ಪಿಕೊಳ್ಳಿ|ಕ್ಯಾಶ್‌ಬ್ಯಾಕ್)"
)


# "123456 is your OTP ..." / "Your ride OTP is 4721": the message DELIVERS an OTP, it does not ask for one.
_OTP_DELIVERY = (
    r"(\b\d{4,8}\b\s+(is|are)\s+(your|the)\s+.{0,40}\b(otp|code|password)\b"
    r"|\b(otp|code)\b.{0,25}(\bis\b|:)\s*\d{4,8}\b)"
)


@dataclass(frozen=True)
class Rule:
    id: str
    weight: float  # how strongly this rule alone indicates a scam (0-1)
    scam_type: str
    reason: str
    pattern: str  # regex, matched case-insensitively against normalised text
    highlight: str | None = None  # narrower regex used only to choose which words to mark in the UI


SIMPLE_RULES: list[Rule] = [
    Rule(
        "digital_arrest",
        0.95,
        "digital_arrest",
        "Mentions 'digital arrest' or being arrested over a video call. No Indian agency arrests anyone online.",
        r"(digital arrest|डिजिटल अरेस्ट|ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್|giraftari|गिरफ्तारी|ಬಂಧನ|under arrest|will be arrested)",
    ),
    Rule(
        "money_laundering_threat",
        0.7,
        "digital_arrest",
        "Claims your Aadhaar, SIM or parcel is linked to a crime and asks for money or a call back.",
        r"(money laundering|मनी लॉन्ड्रिंग|ಹಣ ವರ್ಗಾವಣೆ ಪ್ರಕರಣ|illegal items|अवैध सामान|ಅಕ್ರಮ|sim will be disconnected)",
    ),
    Rule(
        "suspicious_link",
        0.45,
        "fake_kyc",
        "Contains a shortened or unusual link. Real banks do not send links to update KYC.",
        r"(bit\.ly|tinyurl\.com|wa\.me|t\.me/|\.(xyz|top|click|buzz|icu|online|live)\b)",
        highlight=r"\S*(bit\.ly|tinyurl\.com|wa\.me|t\.me/|\.(xyz|top|click|buzz|icu|online|live)\b)\S*",
    ),
    Rule(
        "kyc_pressure",
        0.6,
        "fake_kyc",
        "Threatens to block your account unless you 'update KYC' or PAN right now.",
        r"((kyc|\bpan\b).{0,60}(block|suspend|deactivat|band ho|बंद|निलंबित|ಬಂದ್|ಸ್ಥಗಿತ)|"
        r"(block|suspend|deactivat|band ho|बंद|निलंबित|ಬಂದ್|ಸ್ಥಗಿತ).{0,60}(kyc|\bpan\b|केवाईसी|पैन|ಕೆವೈಸಿ|ಪ್ಯಾನ್))",
        highlight=r"(\w*(block|suspend|deactivat)\w*|band ho jayega|बंद हो जाएगा|निलंबित|ಬಂದ್ ಆಗುತ್ತದೆ|ಸ್ಥಗಿತವಾಗುತ್ತದೆ|(?<![\w/.-])kyc(?![\w/.-])|(?<![\w/.-])pan(?![\w/.-])|केवाईसी|पैन|ಕೆವೈಸಿ|ಪ್ಯಾನ್)",
    ),
    Rule(
        "guaranteed_returns",
        0.8,
        "investment",
        "Promises guaranteed or doubled returns. Genuine investments never guarantee profit.",
        r"(guaranteed? (return|profit)|returns? guaranteed|300%|double your money|money doubled|doubled their money|"
        r"fixed (daily )?profit|paisa double|पैसा दोगुना|मुनाफा|गारंटी|ದ್ವಿಗುಣ|ಲಾಭ ಖಚಿತ|ನಿಶ್ಚಿತ ಲಾಭ|ipo allotment guaranteed)",
    ),
    Rule(
        "task_job",
        0.6,
        "job_task",
        "Offers easy daily pay for simple online tasks (liking videos, rating products), a common task scam.",
        r"(earn .{0,20}(daily|per day|a day)|per day rating|ghar baithe|roz kamayein|घर बैठे|रोज़ ₹|"
        r"liking youtube|videos like|वीडियो लाइक|ವಿಡಿಯೋ ಲೈಕ್|ದಿನಕ್ಕೆ ₹)",
    ),
    Rule(
        "advance_fee",
        0.5,
        "courier",
        "Asks you to pay a small fee or deposit first (redelivery, customs, 'unlock tasks').",
        r"(redelivery fee|customs charge|processing fee|registration fee|claim fee|release fee|security deposit|"
        r"pay rs .{0,12}(fee|charge)|deposit rs|unlock higher|"
        r"कस्टम शुल्क|शुल्क जमा|पार्सल रुका|ಕಸ್ಟಮ್ಸ್ ಶುಲ್ಕ|ಶುಲ್ಕ ಪಾವತಿಸಿ|ಜಮಾ ಮಾಡಿ|jama karein|fee bharein)",
    ),
    Rule(
        "prize_lottery",
        0.65,
        "other_scam",
        "Says you have won a lottery or prize. Real prizes never ask for a fee or your bank details first.",
        r"(lottery|lucky draw|jackpot|\bkbc\b|lottery jeet|inaam|लॉटरी|ಲಾಟರಿ|"
        r"you (have )?won\b.{0,40}(\brs\b|₹|lakh|crore|prize|gift|cash|iphone|reward|draw)|"
        r"you are the winner|selected for a (prize|gift))",
    ),
    Rule(
        "loan_app",
        0.75,
        "other_scam",
        "Offers an instant loan or asks you to install an app file. Loan apps like this are a common trap.",
        r"(instant loan|loan up to|loan.{0,40}(no cibil|no documents|in \d+ minutes)|turant loan|\w+\.apk\b)",
    ),
    Rule(
        "fine_or_refund_link",
        0.6,
        "other_scam",
        "Claims a pending fine or tax refund and wants you to act on a link. Check the official government site yourself.",
        r"((e-?challan|traffic fine).{0,80}(pending|overdue|pay|due)|"
        r"(income[- ]tax|\bitr\b).{0,40}refund.{0,60}(approved|credited|pending|submit))",
    ),
    Rule(
        "electricity_threat",
        0.75,
        "other_scam",
        "Threatens to cut your electricity tonight unless you act. Utilities do not warn like this by text.",
        r"((electricity|power|bijli).{0,80}(disconnect|will be cut|kat jayega|cut tonight).{0,80}(bill|update)|"
        r"(bill|update).{0,60}(not updated|unpaid|pending).{0,80}(disconnect|will be cut|kat jayega))",
    ),
    Rule(
        "callback_urgency",
        0.45,
        "other_scam",
        "Pushes you to phone an unknown number immediately.",
        r"(call .{0,25}\b\d{10}\b.{0,30}(immediately|now|turant|asap)|\b\d{10}\b.{0,15}par .{0,15}turant call)",
    ),
    Rule(
        "parcel_held",
        0.45,
        "courier",
        "Says a parcel is held or undelivered and wants an action on a link.",
        r"(package is held|parcel .{0,30}(held|could not be delivered|nahi ho paya)|returned to sender|reschedule delivery)",
    ),
]


def normalise(text: str) -> str:
    """Unicode-normalise, collapse whitespace and cap length."""
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:MAX_TEXT_LEN]


@dataclass(frozen=True)
class RuleHit:
    id: str
    weight: float
    scam_type: str
    reason: str
    spans: tuple[tuple[int, int], ...] = ()  # (start, end) offsets into the normalised text


def _spans(pattern: str, text: str, limit: int = 4) -> tuple[tuple[int, int], ...]:
    """Character spans of up to `limit` matches, merged if overlapping."""
    found = [m.span() for m in re.finditer(pattern, text, flags=re.IGNORECASE) if m.end() > m.start()]
    merged: list[list[int]] = []
    for start, end in sorted(found):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return tuple((a, b) for a, b in merged[:limit])


def evaluate(text: str) -> list[RuleHit]:
    """Return every rule that fires. Spans index into rules.normalise(text)."""
    t = normalise(text)
    hits: list[RuleHit] = []

    for rule in SIMPLE_RULES:
        if re.search(rule.pattern, t, flags=re.IGNORECASE):
            spans = _spans(rule.highlight or rule.pattern, t) or _spans(rule.pattern, t)
            hits.append(RuleHit(rule.id, rule.weight, rule.scam_type, rule.reason, spans))

    has_credential = re.search(_CREDENTIAL, t, flags=re.IGNORECASE) is not None
    do_not_share = re.search(_DO_NOT_SHARE, t, flags=re.IGNORECASE) is not None
    otp_delivery = re.search(_OTP_DELIVERY, t, flags=re.IGNORECASE) is not None
    otp_token = r"(\botp\b|ओटीपी|ಒಟಿಪಿ|\bcvv\b)"
    pin_token = r"(\bpin\b|पिन|ಪಿನ್)"

    # A message that warns "do not share" is the bank protecting you, not asking for the OTP.
    if has_credential and not do_not_share:
        if not otp_delivery and re.search(_SHARE_VERBS, t, flags=re.IGNORECASE) and _spans(otp_token, t):
            hits.append(
                RuleHit(
                    "asks_for_otp",
                    0.85,
                    "fake_kyc",
                    "Asks you to share or enter an OTP/CVV. Banks never ask for these.",
                    _spans(otp_token, t) + _spans(_SHARE_VERBS, t, limit=1),
                )
            )
        if _spans(pin_token, t) and re.search(_RECEIVE, t, flags=re.IGNORECASE):
            hits.append(
                RuleHit(
                    "pin_to_receive",
                    0.95,
                    "upi_collect",
                    "Asks for your UPI PIN to 'receive' money. A PIN is only needed to SEND money.",
                    _spans(pin_token, t) + _spans(_RECEIVE, t, limit=2),
                )
            )
    return hits


def combined_score(hits: list[RuleHit]) -> float:
    """Noisy-OR of rule weights: independent weak signals add up, one strong signal dominates."""
    p_safe = 1.0
    for h in hits:
        p_safe *= 1.0 - h.weight
    return 1.0 - p_safe


def top_scam_type(hits: list[RuleHit]) -> str | None:
    return max(hits, key=lambda h: h.weight).scam_type if hits else None
