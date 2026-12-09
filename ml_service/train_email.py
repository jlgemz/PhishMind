import pandas as pd
import numpy as np
import os
import sys
import traceback
import csv

# Increase CSV field size limit
max_int = sys.maxsize
while True:
    try:
        csv.field_size_limit(max_int)
        break
    except OverflowError:
        max_int = int(max_int / 10)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from model import PhishingMLModel
from feature_extractor import FeatureExtractor

def get_email_representative_samples():
    """
    Returns balanced English-only Email samples across all 4 quadrants:
      1) Phishing WITHOUT links (account restriction, info/credential requests, fee/redelivery lures)
      2) Phishing WITH malicious links
      3) Legitimate WITH safe/official links (must NOT auto-flag just for containing a link)
      4) Legitimate WITHOUT links
    Note: Taglish is intentionally excluded from Email modality.
    """
    samples = []

    phish_no_link = [
        "Subject: Account Security Alert - Temporarily Restricted\n\nYour GCash account has been temporarily restricted due to suspicious activity. Verify your account immediately through our account recovery page to avoid permanent suspension.",
        "Subject: Parcel Delivery On Hold\n\nYour package delivery is currently on hold due to an incomplete delivery address. Pay a small redelivery fee and submit your personal information to continue receiving your parcel.",
        "Subject: Immediate Action Required: Account Verification\n\nDear User,\n\nWe detected unusual activity on your account. Please reply with your full name, password, and security code to avoid permanent suspension.",
        "Subject: Final Warning: Payroll Direct Deposit Update\n\nYour payroll account has been locked pending verification. Submit your bank details and personal information right away to prevent payment termination.",
        "Subject: Customs Clearance Notice\n\nYour shipment is detained at customs due to unpaid duties. Pay a small clearance fee and confirm your personal details to release your package.",
        "Subject: Urgent IT Helpdesk Reset\n\nYour campus email account is scheduled for deactivation today. Confirm your login credentials and password immediately to keep your mailbox active.",
        "Subject: Congratulations! You Won ₱50,000\n\nFrom: rewards@claim-prize.example.net\n\nMessage:\n\nCongratulations!\n\nYou have been randomly selected as the winner of our ₱50,000 promotional giveaway.\n\nTo receive your prize, send your complete name, mobile number, bank account details, and a copy of your valid ID.\n\nClaim your reward before the offer expires!",
        "Subject: Promotional Giveaway Winner Notification\n\nFrom: promo@prize-winner-notice.net\n\nCongratulations! You were randomly selected to receive a cash prize. Reply with your full name, valid ID, and bank account details to claim your reward before the offer expires.",
    ]
    for s in phish_no_link * 25:
        samples.append((s, 1))

    phish_with_link = [
        "Urgent: Your account will be closed within 24 hours. Verify your password and login credentials now: https://fake-bank-auth.com",
        "Subject: Urgent Security Notice - Account Suspension\n\nDear Customer,\n\nYour account has been flagged for unauthorized activity and will be deactivated immediately. To prevent account closure, verify your password and identity here: https://security-update-portal.com/verify\n\nIT Support",
        "Subject: Password Expiry Notification\n\nYour Microsoft 365 password expires today. Keep your current password by verifying your credentials at: https://outlook-auth-verify.xyz/login\n\nSystem Administrator",
        "Subject: Immediate Action Required: Payroll Discrepancy\n\nWe detected an issue processing your monthly salary direct deposit. Please update your banking credentials and card details immediately: https://payroll-update-support.online/auth",
        "Subject: Account Warning: Unusual Sign-In Detected\n\nSomeone attempted to access your online banking from an unknown device. Verify your credentials and confirm your account now: https://bank-verify-alert.net/security",
        "Subject: Delivery Exception Notification\n\nYour parcel could not be delivered. Pay the redelivery fee and submit your billing details here: https://parcel-redelivery-fee.top/pay",
    ]
    for s in phish_with_link * 20:
        samples.append((s, 1))

    legit_with_link = [
        "Subject: University Library Extended Hours for Finals Week\n\nDear Campus Community,\n\nThe University Main Library will extend study hours next week. For guidelines and room booking, please visit https://library.university.edu.\n\nBest regards,\nUniversity Library Services",
        "Subject: Weekly Engineering Sync & Documentation\n\nHi Team,\n\nI have updated the sprint documentation and release notes. You can review everything on GitHub here: https://github.com/org/project-docs\n\nThanks,\nAlex",
        "Subject: Monthly Newsletter & Research Highlights\n\nHello Subscribers,\n\nRead our latest research articles and open-source guides on our official portal: https://www.google.com/search?q=cybersecurity+research\n\nWarm regards,\nEditorial Team",
        "Subject: Course Syllabus and Reading List\n\nDear Students,\n\nWelcome to the semester! You can download the complete syllabus and lecture slides from the university learning portal at https://portal.edu.ph/courses/cs101.\n\nBest,\nProf. Reyes",
        "Subject: Recorded Lecture Available\n\nHi everyone,\n\nToday's lecture recording is now uploaded. Watch it anytime here: https://www.youtube.com/watch?v=dQw4w9WgXcQ\n\nRegards,\nDepartment Office",
        "Subject: Order Shipped Receipt #88412\n\nHello Customer,\n\nThank you for your order. Your receipt is confirmed and no action is required. Track standard shipping details on our help center: https://www.wikipedia.org/wiki/Package_delivery\n\nCustomer Care",
    ]
    for s in legit_with_link * 25:
        samples.append((s, 0))

    legit_no_link = [
        "Dear Students,\n\nPlease be informed that the midterm examinations will begin on November 25, 2026. Review your respective schedules and bring your student ID.\n\nOffice of Academic Affairs",
        "Subject: Faculty Consultation Hours Update\n\nDear Students,\n\nConsultation hours will be held every Tuesday and Thursday from 2:00 PM to 5:00 PM in Room 304.\n\nDepartment of Information Technology",
        "Dear Team,\n\nOur weekly project check-in has been moved to Thursday at 10:00 AM in Conference Room B. Please bring your progress notes.\n\nBest regards,\nManager",
        "Subject: Campus Health and Wellness Week\n\nDear All,\n\nWe invite all students and staff to participate in the upcoming seminar series starting Monday at the gymnasium.\n\nUniversity Health Services",
        "Hi Maria,\n\nJust checking in to see if you finished reviewing the quarterly budget report. Let's catch up after lunch.\n\nThanks,\nDavid",
        "Hi, can you share the lecture notes for class later today?",
        "Good morning! Are we still meeting at 2:00 PM to review the slides?",
        "Thanks for sending over the updated report. Everything looks good on my end.",
    ]
    for s in legit_no_link * 25:
        samples.append((s, 0))

    return samples


def train_email_model():
    print(f"\n{'='*60}\n📂 TRAINING EMAIL MODEL (English-only + Balanced Link/No-Link)\n{'='*60}")

    data, labels = [], []
    extractor = FeatureExtractor()

    # 1. Load PhishMind_Email_dict.csv (primary verified English Email corpus)
    dict_email = os.path.join(BASE_DIR, "PhishMind_Email_dict.csv")
    if os.path.exists(dict_email):
        try:
            df_dict = pd.read_csv(dict_email, on_bad_lines='skip')
            df_dict.columns = [str(c).strip().lower() for c in df_dict.columns]
            msg_col = 'input_text' if 'input_text' in df_dict.columns else ('body' if 'body' in df_dict.columns else None)
            lbl_col = 'final_label' if 'final_label' in df_dict.columns else ('label' if 'label' in df_dict.columns else None)
            if msg_col and lbl_col:
                df_dict = df_dict.dropna(subset=[msg_col, lbl_col])
                for row in df_dict[[msg_col, lbl_col]].itertuples(index=False):
                    text = str(row[0]).strip()
                    lbl_str = str(row[1]).strip().lower()
                    label = 1 if lbl_str in ('1', 'phishing', 'malicious', 'spam') else 0
                    if text:
                        feats = extractor.extract_features(text, is_email=True)
                        data.append([feats.get(f, 0) for f in extractor.get_feature_names()])
                        labels.append(label)
                print(f"  + Loaded {len(df_dict)} rows from PhishMind_Email_dict.csv")
        except Exception as e:
            print(f"  ⚠️ Error reading PhishMind_Email_dict.csv: {e}")

    # 2. Load email_dataset.csv ONLY for non-SMS email rows (or admin-uploaded CSVs)
    filename = os.path.join(BASE_DIR, "email_dataset.csv")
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
            id_idx = 0 if headers and headers[0] == 'record_id' else None

            for i, col in enumerate(headers):
                if col in ['cleaned_message', 'original_message', 'text', 'body', 'email text', 'input_text']:
                    text_idx = i
                if col in ['final_label', 'verified_label', 'original_label', 'label', 'email type']:
                    label_idx = i

            if text_idx is not None and label_idx is not None:
                phish_count, legit_count = 0, 0
                max_samples_per_class = 3000

                for row in reader:
                    if not row or len(row) <= max(text_idx, label_idx):
                        continue
                    # Skip duplicate SMS records mistakenly shipped in default email_dataset.csv
                    if id_idx is not None and str(row[id_idx]).startswith('PM_SMS_'):
                        continue

                    text = str(row[text_idx]).strip()
                    label_str = str(row[label_idx]).strip().lower()

                    if not text or text.lower() == 'original_message':
                        continue

                    if label_str in ('1', 'phishing', 'malicious', 'spam'):
                        if phish_count >= max_samples_per_class:
                            continue
                        label = 1
                    elif label_str in ('0', 'legitimate', 'benign', 'ham'):
                        if legit_count >= max_samples_per_class:
                            continue
                        label = 0
                    else:
                        continue

                    try:
                        feats = extractor.extract_features(text, is_email=True)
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

    # 3. Add balanced 4-quadrant English Email samples
    for text, label in get_email_representative_samples():
        feats = extractor.extract_features(text, is_email=True)
        data.append([feats.get(f, 0) for f in extractor.get_feature_names()])
        labels.append(label)

    if not data:
        raise ValueError("No valid Email samples extracted.")

    X = np.array(data)
    y = np.array(labels)
    print(f"📊 Generated {len(X)} Email samples (Phishing: {int(y.sum())}, Legitimate: {len(y) - int(y.sum())})")

    if len(set(y.tolist())) < 2:
        raise ValueError("Need both classes to train.")

    print("🧠 Training Email Random Forest...")
    model = PhishingMLModel()
    model.feature_names = extractor.get_feature_names()
    metrics = model.train(X, y)
    print(f"📈 Email Accuracy: {metrics['accuracy']:.4f}")

    out_path = os.path.join(BASE_DIR, "phishing_email_model.pkl")
    model.save_model(out_path)
    print(f"✅ Email Model saved to: {out_path}")
    return out_path

if __name__ == "__main__":
    try:
        train_email_model()
    except Exception:
        traceback.print_exc()
        sys.exit(1)