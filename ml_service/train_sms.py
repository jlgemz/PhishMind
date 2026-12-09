import pandas as pd
import numpy as np
import os
import sys
import traceback
import csv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from model import PhishingMLModel
from feature_extractor import FeatureExtractor

def get_sms_representative_samples():
    """
    Returns balanced English + Taglish SMS samples across all 4 quadrants:
      1) Phishing WITHOUT links (English & Taglish asking info/fees/verification)
      2) Phishing WITH malicious links (English & Taglish)
      3) Legitimate WITH safe links (English & Taglish — must NOT auto-flag just for having a link)
      4) Legitimate WITHOUT links (English & Taglish)
    """
    samples = []

    phish_no_link = [
        # English wording-only phishing without URLs
        "Your GCash account has been temporarily restricted due to suspicious activity. Verify your account immediately through our account recovery page to avoid permanent suspension.",
        "Your package delivery is currently on hold due to an incomplete delivery address. Pay a small redelivery fee and submit your personal information to continue receiving your parcel",
        "BDO Advisory: Your online banking profile has been locked due to unauthorized login attempts. Confirm your account number, PIN, and OTP immediately to avoid permanent closure.",
        "Maya Alert: Suspicious activity detected on your wallet. Verify your identity and submit your personal details right away so your funds will not be frozen.",
        "DHL Notice: Your parcel is on hold at customs. Pay a small clearance fee and update your delivery address and card details to release shipment.",
        "Bank Security Alert: Your debit card is temporarily restricted. Reply with your card number and security code to reactivate your account.",
        # Taglish wording-only phishing without URLs
        "GCash Advisory: Ang iyong GCash account ay pansamantalang na-restrict dahil sa kahina-hinalang activity. I-verify agad ang iyong account sa account recovery page para maiwasan ang permanent suspension.",
        "Naka-hold ang iyong package delivery dahil kulang ang delivery address. Magbayad ng maliit na redelivery fee at i-submit ang iyong personal na impormasyon para matanggap ang parcel.",
        "BDO Alert: Na-block ang iyong account dahil sa di-awtorisadong pag-login. Kumpirmahin agad ang iyong impormasyon, PIN, at OTP para hindi tuluyang ma-suspend.",
        "Maya Notice: Pansamantalang sinuspinde ang iyong wallet. I-update ang iyong personal na detalye at magbayad ng verification fee para ma-unlock ito agad.",
        "LBC Advisory: Ang iyong padala ay naka-hold sa hub dahil maling address. I-submit ang iyong buong detalye at magbayad ng redelivery fee ngayon din.",
        "Babala: May kahina-hinalang transaksyon sa iyong account. Ibigay ang iyong OTP at password agad upang maiwasan ang permanent suspension.",
    ]
    for s in phish_no_link * 25:
        samples.append((s, 1))

    phish_with_link = [
        "ALERT: Your bank account has been suspended. Verify your identity now: https://secure-bank.xyz/verify",
        "BDO Alert: Your online banking account has been temporarily blocked due to irregular login attempts. Unlock now: https://bdo-security-online.xyz/reactivate",
        "GCash Notice: Your wallet has been placed on hold due to SIM card unverified status. Verify your details within 12 hours: https://gcash-verify-user.top/wallet",
        "Maya Advisory: Your account requires mandatory security update. Failure to update will result in account closure. Click here: https://maya-auth-update.club",
        "DHL Express: Your delivery parcel is detained at customs clearance. Settle fee or update address: https://dhl-express-track.info/fee",
        "GCash Alert: Na-restrict ang iyong account. I-verify agad ang iyong MPIN at OTP sa https://gcash-recovery-help.xyz/login para hindi ma-suspend.",
        "Naka-hold ang parcel mo! Magbayad ng maliit na redelivery fee at i-submit ang personal info sa https://phlpost-redeliver.top/track",
        "Congratulations! Nanalo ka ng P50,000 sa promo. Pindutin ang link at ilagay ang iyong detalye: http://claim-prize-ph.xyz/win",
    ]
    for s in phish_with_link * 20:
        samples.append((s, 1))

    legit_with_link = [
        # Legitimate SMS with links MUST NOT be flagged just because a link is present
        "Hi! Here is the YouTube video we talked about earlier: https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "Good morning! Check out the updated class project repository here: https://github.com/student/phishmind",
        "Hey, here is the official library study schedule page: https://library.university.edu/hours",
        "Check out this helpful cybersecurity article on Wikipedia: https://en.wikipedia.org/wiki/Phishing",
        "Here is the Google Docs link for our group presentation slides: https://docs.google.com/document/d/sample",
        "Never run out of data. Always check your load balance and subscriptions with just a tap on smrt.ph/CheckUsage",
        "Tuloy ang Saya! Load SAYA ALL 99 sa smrt.ph/SmartApp para UNLI ang fave apps mo!",
        "Hi pre, paki-check na lang yung notes natin dito sa Google Drive: https://drive.google.com/file/d/sample",
        "Magandang araw! Buksan ang ating schedule ng klase sa official portal: https://portal.edu.ph/schedule",
        "Thank you for ordering! Track your legitimate delivery status anytime via https://shopee.ph/orders",
    ]
    for s in legit_with_link * 25:
        samples.append((s, 0))

    legit_no_link = [
        "Hey mom, I will be home around 6pm for dinner. Do you need me to buy groceries on the way?",
        "Your university library book 'Introduction to Computer Science' is due tomorrow at 5:00 PM. Reply RENEW to extend or return to desk.",
        "Magandang umaga! Nasa campus na ako, saan tayo magkikita para sa lunch?",
        "Your payment of P149.00 to Netflix has been successfully processed on 04-06-25. Ref. No. 067285940",
        "NEVER SHARE YOUR OTP OR USE IT IN ANY LINK. You are about to pay PHP 265.56 to Seamoney Credit. Your OTP is 180803. If you DID NOT make this request, please ignore this message.",
        "Did you request to do BANK TRANSFER to BDO Unibank? If not, DON'T ENTER YOUR OTP ON ANY SITE OR SEND IT TO ANYONE because IT'S A SCAM! Your OTP is 672482.",
        "Huwag ibigay ang iyong OTP kaninuman. Ang iyong verification code ay 492811.",
    ]
    for s in legit_no_link * 25:
        samples.append((s, 0))

    return samples


def train_sms_model():
    print(f"\n{'='*60}\n📂 TRAINING SMS MODEL (English + Taglish + Balanced Link/No-Link)\n{'='*60}")

    data, labels = [], []
    extractor = FeatureExtractor()

    # 1. Load primary sms_dataset.csv
    filename = os.path.join(BASE_DIR, "sms_dataset.csv")
    if os.path.exists(filename):
        with open(filename, 'r', encoding='utf-8-sig', newline='') as f:
            sample = f.read(2048)
            f.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample)
                delimiter = dialect.delimiter
            except Exception:
                delimiter = ','

            reader = csv.reader(f, delimiter=delimiter)
            headers = next(reader, [])
            headers = [str(c).strip().lower() for c in headers]

            text_idx = None
            label_idx = None

            for i, col in enumerate(headers):
                if col in ['cleaned_message', 'original_message', 'text', 'message', 'sms', 'body', 'input_text']:
                    text_idx = i
                if col in ['final_label', 'verified_label', 'original_label', 'label', 'class', 'target']:
                    label_idx = i

            if text_idx is not None and label_idx is not None:
                phish_count, legit_count = 0, 0
                max_samples_per_class = 2000

                for row in reader:
                    if not row or len(row) <= max(text_idx, label_idx):
                        continue

                    text = str(row[text_idx]).strip()
                    label_str = str(row[label_idx]).strip().lower()

                    if not text or text.lower() == 'original_message':
                        continue

                    if label_str in ('1', 'phishing', 'spam', 'smishing', 'malicious'):
                        if phish_count >= max_samples_per_class:
                            continue
                        label = 1
                    elif label_str in ('0', 'legitimate', 'ham', 'benign'):
                        if legit_count >= max_samples_per_class:
                            continue
                        label = 0
                    else:
                        continue

                    try:
                        feats = extractor.extract_features(text, is_sms=True)
                        data.append([feats.get(f, 0) for f in extractor.get_feature_names()])
                        labels.append(label)
                        if label == 1:
                            phish_count += 1
                        else:
                            legit_count += 1
                    except Exception:
                        continue

                    if phish_count >= max_samples_per_class and legit_count >= max_samples_per_class:
                        break
                print(f"  + Loaded {phish_count} phish, {legit_count} legit from sms_dataset.csv")

    # 2. Load PhishMind_SMS_dict.csv (includes Filipino/Taglish smishing samples)
    dict_sms = os.path.join(BASE_DIR, "PhishMind_SMS_dict.csv")
    if os.path.exists(dict_sms):
        try:
            df_dict = pd.read_csv(dict_sms, on_bad_lines='skip')
            df_dict.columns = [str(c).strip().lower() for c in df_dict.columns]
            msg_col = 'input_text' if 'input_text' in df_dict.columns else 'text'
            if msg_col in df_dict.columns and 'label' in df_dict.columns:
                df_dict = df_dict.dropna(subset=[msg_col, 'label'])
                for row in df_dict[[msg_col, 'label']].itertuples(index=False):
                    label = 1 if str(row[1]).strip().lower() in ('1', 'phishing', 'smishing') else 0
                    feats = extractor.extract_features(str(row[0]), is_sms=True)
                    data.append([feats.get(f, 0) for f in extractor.get_feature_names()])
                    labels.append(label)
                print(f"  + Loaded {len(df_dict)} rows from PhishMind_SMS_dict.csv")
        except Exception as e:
            print(f"  ⚠️ Error reading PhishMind_SMS_dict.csv: {e}")

    # 3. Load tagalog-sms.csv (verified legitimate Filipino/Taglish SMS, balanced sample)
    tagalog_sms = os.path.join(BASE_DIR, "tagalog-sms.csv")
    if os.path.exists(tagalog_sms):
        try:
            df_tl = pd.read_csv(tagalog_sms, on_bad_lines='skip')
            df_tl.columns = [str(c).strip().lower() for c in df_tl.columns]
            msg_col = 'input_text' if 'input_text' in df_tl.columns else ('text' if 'text' in df_tl.columns else None)
            if msg_col:
                df_tl = df_tl.dropna(subset=[msg_col])
                if len(df_tl) > 1200:
                    df_tl = df_tl.sample(n=1200, random_state=42)
                for text in df_tl[msg_col]:
                    feats = extractor.extract_features(str(text), is_sms=True)
                    data.append([feats.get(f, 0) for f in extractor.get_feature_names()])
                    labels.append(0)
                print(f"  + Loaded {len(df_tl)} legitimate Taglish SMS from tagalog-sms.csv")
        except Exception as e:
            print(f"  ⚠️ Error reading tagalog-sms.csv: {e}")

    # 4. Add balanced 4-quadrant English + Taglish SMS samples
    for text, label in get_sms_representative_samples():
        feats = extractor.extract_features(text, is_sms=True)
        data.append([feats.get(f, 0) for f in extractor.get_feature_names()])
        labels.append(label)

    if not data:
        raise ValueError("No valid SMS samples extracted.")

    X = np.array(data)
    y = np.array(labels)
    print(f"📊 Generated {len(X)} SMS samples (Phishing: {int(y.sum())}, Legitimate: {len(y) - int(y.sum())})")

    if len(set(y.tolist())) < 2:
        raise ValueError("Need both classes to train.")

    print("🧠 Training SMS Random Forest...")
    model = PhishingMLModel()
    model.feature_names = extractor.get_feature_names()
    metrics = model.train(X, y)
    print(f"📈 SMS Accuracy: {metrics['accuracy']:.4f}")

    out_path = os.path.join(BASE_DIR, "phishing_sms_model.pkl")
    model.save_model(out_path)
    print(f"✅ SMS Model saved to: {out_path}")
    return out_path

if __name__ == "__main__":
    try:
        train_sms_model()
    except Exception:
        traceback.print_exc()
        sys.exit(1)