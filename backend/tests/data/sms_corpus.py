"""SMS parser test corpus (Phase 5 exit criterion: at least 50 real-format samples).

The *formats* follow the transaction alerts that Indian banks, card issuers and wallets send
(HDFC, SBI, ICICI, Axis, Kotak, PNB, Bank of Baroda, Canara, Union Bank, IDFC First, Yes,
IndusInd, AU, Federal, Paytm Payments Bank, Airtel Payments Bank, SBI Card, OneCard, slice,
Jupiter, Amazon Pay). Every amount, account number, reference and UPI id is made up.

`expect` is what a person reads from the message. Messages received on 6 Nov 2026 (used when the
SMS has no date). `merchant` is only checked for debits; None means "no shop in the message".
"""

from datetime import date

RECEIVED = date(2026, 11, 6)


def d(day: int, month: int = 11, year: int = 2026) -> date:
    return date(year, month, day)


DEBIT, CREDIT, SKIP = "debit", "credit", "not_transaction"

CORPUS: list[dict] = [
    # ---------- HDFC ----------
    dict(
        bank="HDFC UPI",
        text="Sent Rs.250.00\nFrom HDFC Bank A/C *1234\nTo SWIGGY\nOn 05/11/26\nRef 631012345678\n"
        "Not You?\nCall 18002586161/SMS BLOCK UPI to 7308080808",
        expect=dict(kind=DEBIT, amount=25_000, date=d(5), merchant="Swiggy", account="1234"),
    ),
    dict(
        bank="HDFC debit card",
        text="Spent Rs.1,299 On HDFC Bank Card 5678 At AMAZON PAY INDIA On 2026-11-04:14:32:10."
        "Not You? To Block+Reissue Call 18002586161/SMS BLOCK DC 5678 to 7308080808",
        expect=dict(kind=DEBIT, amount=129_900, date=d(4), merchant="Amazon Pay", account="5678"),
    ),
    dict(
        bank="HDFC NEFT",
        text="Rs. 5000.00 debited from A/c XX1234 on 03-11-26 to A/c XX9876 (NEFT). "
        "Avl bal Rs. 12,000.00",
        expect=dict(kind=DEBIT, amount=500_000, date=d(3), merchant=None, account="1234"),
    ),
    dict(
        bank="HDFC UPI received",
        text="Money Received - INR 500.00 in your HDFC Bank A/c xx1234 on 05-11-26 by VPA "
        "rahul@okicici (UPI Ref No 631098765432). Avl bal: INR 3,200.00",
        expect=dict(kind=CREDIT, amount=50_000, date=d(5)),
    ),
    dict(
        bank="HDFC credit card",
        text="Thank you for using your HDFC Bank Credit Card ending 4455 for Rs 3,499.00 at "
        "FLIPKART on 03-11-2026 18:45:12. Authorization code:- 123456",
        expect=dict(kind=DEBIT, amount=349_900, date=d(3), merchant="Flipkart", account="4455"),
    ),
    dict(
        bank="HDFC UPI metro",
        text="Sent Rs.500.00\nFrom HDFC Bank A/C *1234\nTo BMRCL\nOn 04/11/26\nRef 631090909090",
        expect=dict(kind=DEBIT, amount=50_000, date=d(4), merchant="Bmrcl", account="1234"),
    ),
    dict(
        bank="HDFC card fuel",
        text="Spent Rs.1,000 On HDFC Bank Card 5678 At INDIAN OIL PETROL PUMP On "
        "2026-11-02:08:12:45.Not You? Call 18002586161",
        expect=dict(kind=DEBIT, amount=100_000, date=d(2), merchant="Indian Oil Petrol Pump"),
    ),
    dict(
        bank="HDFC UPI dhaba",
        text="Paid Rs.180.00 to SHARMA DHABA from HDFC Bank A/C *1234 on 05-11-26. "
        "UPI Ref No. 631067676767",
        expect=dict(kind=DEBIT, amount=18_000, date=d(5), merchant="Sharma Dhaba", account="1234"),
    ),
    # ---------- SBI ----------
    dict(
        bank="SBI UPI",
        text="Dear UPI user A/C X1234 debited by 120.0 on date 05Nov26 trf to CHAI POINT "
        "Refno 631011112222. If not u? call 1800111109. -SBI",
        expect=dict(kind=DEBIT, amount=12_000, date=d(5), merchant="Chai Point", account="1234"),
    ),
    dict(
        bank="SBI UPI canteen",
        text="Dear UPI user A/C X1234 debited by 45.0 on date 04Nov26 trf to CAMPUS CANTEEN "
        "Refno 631012341234. If not u? call 1800111109. -SBI",
        expect=dict(kind=DEBIT, amount=4_500, date=d(4), merchant="Campus Canteen"),
    ),
    dict(
        bank="SBI UPI received",
        text="Dear SBI UPI User, ur A/cX1234 credited by Rs500 on 04Nov26 by (Ref no 631033334444)",
        expect=dict(kind=CREDIT, amount=50_000, date=d(4), account="1234"),
    ),
    dict(
        bank="SBI ATM",
        text="Dear Customer, Your A/C XXXXX1234 has a debit by ATM withdrawal of Rs 2,000.00 on "
        "03Nov26. Avl Bal Rs 8,450.00. -SBI",
        expect=dict(kind=DEBIT, amount=200_000, date=d(3), merchant="ATM cash", account="1234"),
    ),
    dict(
        bank="SBI Card",
        text="Rs.649.00 spent on your SBI Credit Card ending 4321 at BOOKMYSHOW on 02/11/26. "
        "Trxn. Ref No. 123456. If not done by you, report immediately at https://sbicard.com",
        expect=dict(kind=DEBIT, amount=64_900, date=d(2), merchant="Bookmyshow", account="4321"),
    ),
    dict(
        bank="SBI Card",
        text="Transaction of Rs.2,100.00 made on your SBI Card ending 9988 at RELIANCE DIGITAL "
        "on 01/11/26.",
        expect=dict(kind=DEBIT, amount=210_000, date=d(1), merchant="Reliance Digital"),
    ),
    dict(
        bank="SBI Card",
        text="Rs 1,355.45 spent on your SBI Credit Card ending 9988 at IRCTC on 03/11/26.",
        expect=dict(kind=DEBIT, amount=135_545, date=d(3), merchant="Irctc", account="9988"),
    ),
    dict(
        bank="SBI Card payment received",
        text="Payment of Rs 15,000.00 received towards your SBI Card ending 9988 on 02/11/26.",
        expect=dict(kind=CREDIT, amount=1_500_000, date=d(2)),
    ),
    dict(
        bank="SBI balance",
        text="Avl Bal in A/c XX1234 as on 05-11-26 is Rs 4,320.50. -SBI",
        expect=dict(kind=SKIP),
    ),
    # ---------- ICICI ----------
    dict(
        bank="ICICI UPI",
        text="ICICI Bank Acct XX123 debited for Rs 450.00 on 05-Nov-26; ZOMATO credited. "
        "UPI:631055556666. Call 18002662 for dispute. SMS BLOCK 123 to 9215676766.",
        expect=dict(kind=DEBIT, amount=45_000, date=d(5), merchant="Zomato", account="123"),
    ),
    dict(
        bank="ICICI card",
        text="INR 1,200.00 spent on ICICI Bank Card XX9012 on 04-Nov-26 at MYNTRA. "
        "Avl Lmt: INR 48,800.00. To dispute, call 18001080/SMS BLOCK 9012 to 9215676766",
        expect=dict(kind=DEBIT, amount=120_000, date=d(4), merchant="Myntra", account="9012"),
    ),
    dict(
        bank="ICICI card",
        text="INR 449.00 spent on ICICI Bank Card XX9012 on 01-Nov-26 at UDEMY. "
        "Avl Lmt: INR 48,351.00.",
        expect=dict(kind=DEBIT, amount=44_900, date=d(1), merchant="Udemy"),
    ),
    dict(
        bank="Amazon Pay ICICI card",
        text="INR 1,149.00 spent using ICICI Bank Card XX3003 on 02-Nov-26 on Amazon. "
        "Avl Limit: INR 1,23,456.78. If not you, call 1800 2662/SMS BLOCK 3003 to 9215676766.",
        expect=dict(kind=DEBIT, amount=114_900, date=d(2), merchant="Amazon", account="3003"),
    ),
    dict(
        bank="ICICI UPI towards",
        text="Your account XX123 has been debited with INR 210.00 on 05-Nov-26 towards "
        "UPI-631066778899-OLA CABS. Call 18002662 if not done by you.",
        expect=dict(kind=DEBIT, amount=21_000, date=d(5), merchant="Ola Cabs"),
    ),
    dict(
        bank="ICICI salary",
        text="Dear Customer, Acct XX123 is credited with Rs 25,000.00 on 01-Nov-26 from "
        "ACME TECH. Avl Bal Rs 31,200.00",
        expect=dict(kind=CREDIT, amount=2_500_000, date=d(1)),
    ),
    dict(
        bank="ICICI declined",
        text="Txn of INR 4,500 on your ICICI Card XX9012 at CROMA was declined due to "
        "incorrect PIN.",
        expect=dict(kind=SKIP, reason="failed"),
    ),
    # ---------- Axis ----------
    dict(
        bank="Axis UPI",
        text="INR 340.00 debited\nA/c no. XX1234\n05-11-26, 19:22:10\n"
        "UPI/P2M/631077778888/UBER INDIA\nNot you? SMS BLOCKUPI Cust ID to 919951860002\n"
        "Axis Bank",
        expect=dict(kind=DEBIT, amount=34_000, date=d(5), merchant="Uber", account="1234"),
    ),
    dict(
        bank="Axis card",
        text="Spent INR 799\nAxis Bank Card no. XX5678\n04-11-26 20:10:05 IST\nNetflix\n"
        "Avl Limit: INR 99,201\nNot you? SMS BLOCK 5678 to 919951860002",
        expect=dict(kind=DEBIT, amount=79_900, date=d(4), merchant="Netflix", account="5678"),
    ),
    dict(
        bank="Axis received",
        text="INR 2,000.00 credited\nA/c no. XX1234\n03-11-26, 10:02:44\n"
        "UPI/P2A/631011223300/AMIT\nNot you? Call 18004195577\nAxis Bank",
        expect=dict(kind=CREDIT, amount=200_000, date=d(3)),
    ),
    # ---------- Kotak ----------
    dict(
        bank="Kotak UPI",
        text="Sent Rs.80.00 from Kotak Bank AC X1234 to autoraja@ybl on 05-11-26.UPI Ref "
        "631099990000. Not you, https://kotak.com/KBANKT/Fraud",
        expect=dict(kind=DEBIT, amount=8_000, date=d(5), merchant="Autoraja", account="1234"),
    ),
    dict(
        bank="Kotak received",
        text="Received Rs.500.00 in your Kotak Bank AC X1234 from priya.s@okaxis on 04-11-26."
        "UPI Ref:631000001111.",
        expect=dict(kind=CREDIT, amount=50_000, date=d(4)),
    ),
    dict(
        bank="Kotak credit card",
        text="Your Kotak Bank Credit Card x7788 was used for Rs. 2,450.00 at DECATHLON SPORTS "
        "on 03-Nov-2026.",
        expect=dict(kind=DEBIT, amount=245_000, date=d(3), merchant="Decathlon Sports"),
    ),
    dict(
        bank="Kotak debit card",
        text="Your Kotak Bank Debit Card x2211 was used for Rs. 386.50 at APOLLO PHARMACY on "
        "04-Nov-2026.",
        expect=dict(
            kind=DEBIT, amount=38_650, date=d(4), merchant="Apollo Pharmacy", account="2211"
        ),
    ),
    # ---------- Other public-sector and private banks ----------
    dict(
        bank="PNB",
        text="Your A/c XX1234 is debited by Rs.150.00 on 05-11-2026 through UPI ref no "
        "631022223333 to RAPIDO. Avl Bal Rs.2,345.67 -PNB",
        expect=dict(kind=DEBIT, amount=15_000, date=d(5), merchant="Rapido", account="1234"),
    ),
    dict(
        bank="Bank of Baroda",
        text="Rs.300.00 Dr. from A/C XXXXXX1234 and Cr. to blinkit@ybl. Ref:631044445555. "
        "AvlBal:Rs1,200.00(2026:11:05 14:22:31). Not you? Call 18005700-BOB",
        expect=dict(kind=DEBIT, amount=30_000, date=d(5), merchant="Blinkit", account="1234"),
    ),
    dict(
        bank="Canara",
        text="An amount of INR 1,500.00 has been DEBITED to your account XXX123 on 04/11/2026 "
        "towards UPI/P2M/631066667777/DMART. Total Avail.bal INR 10,000.00 - Canara Bank",
        expect=dict(kind=DEBIT, amount=150_000, date=d(4), merchant="Dmart", account="123"),
    ),
    dict(
        bank="Union Bank",
        text="A/c *1234 Debited for Rs:220.00 on 05-11-2026 10:20:33 by Mob Bk ref no "
        "631088889999 Avl Bal Rs:5,000.00.If not you, Call 1800222243 -Union Bank of India",
        expect=dict(kind=DEBIT, amount=22_000, date=d(5), merchant=None, account="1234"),
    ),
    dict(
        bank="IDFC First",
        text="Your A/C XXXXXXX1234 has been debited with INR 99.00 on 05/11/2026 for UPI txn to "
        "Spotify India. Avl Bal: INR 4,567.89. Not you? Call 18004194332",
        expect=dict(kind=DEBIT, amount=9_900, date=d(5), merchant="Spotify", account="1234"),
    ),
    dict(
        bank="Yes Bank",
        text="INR 600.00 debited from A/c XX1234 on 04-NOV-26 Info: UPI-631012121212-PVR "
        "CINEMAS. Avl Bal INR 3,400.00",
        expect=dict(kind=DEBIT, amount=60_000, date=d(4), merchant="Pvr Cinemas", account="1234"),
    ),
    dict(
        bank="IndusInd",
        text="Your IndusInd Account 1234XXXX5678 is debited for INR 180.00 towards SWIGGY "
        "INSTAMART on 05/11/26. Avbl Bal INR 9,820.00",
        expect=dict(
            kind=DEBIT, amount=18_000, date=d(5), merchant="Swiggy Instamart", account="5678"
        ),
    ),
    dict(
        bank="AU Small Finance",
        text="Debit INR 75.00 from A/c XX1234 to CHAAYOS on 05-11-2026 via UPI Ref "
        "631034343434. Bal INR 1,925.00",
        expect=dict(kind=DEBIT, amount=7_500, date=d(5), merchant="Chaayos", account="1234"),
    ),
    dict(
        bank="Federal",
        text="Rs 320.00 debited from your A/c XX1234 to VPA zepto.payu@hdfcbank on 04-11-2026 "
        "Ref No 631045454545. Bal: Rs 2000.00 -Federal Bank",
        expect=dict(kind=DEBIT, amount=32_000, date=d(4), merchant="Zepto", account="1234"),
    ),
    dict(
        bank="Jupiter (Federal)",
        text="Rs.89 debited from your Jupiter account for Blue Tokai Coffee via UPI on 05-11-2026.",
        expect=dict(kind=DEBIT, amount=8_900, date=d(5), merchant="Blue Tokai Coffee"),
    ),
    dict(
        bank="Generic NEFT",
        text="INR 12,000.00 debited from A/c XX1234 on 01-Nov-26 for NEFT to NOBROKER TECH. "
        "Ref N1234567890.",
        expect=dict(kind=DEBIT, amount=1_200_000, date=d(1), merchant="Nobroker"),
    ),
    dict(
        bank="Generic IMPS",
        text="IMPS of Rs 1,000.00 debited from A/c XX1234 to A/c XX5566 on 05-11-26. "
        "Ref 631055667788.",
        expect=dict(kind=DEBIT, amount=100_000, date=d(5), merchant=None, account="1234"),
    ),
    dict(
        bank="Generic bill payment",
        text="Rs.1,240.00 debited from A/c XX1234 on 02-11-26 towards BESCOM BILL PAYMENT. "
        "Ref 631089898989.",
        expect=dict(kind=DEBIT, amount=124_000, date=d(2), merchant="Bescom Bill Payment"),
    ),
    dict(
        bank="Generic UPI to a person",
        text="Rs 70.00 sent to RAMESH KUMAR (ramesh.k@paytm) from A/c XX1234 on 05-11-26. "
        "UPI Ref 631011223344.",
        expect=dict(kind=DEBIT, amount=7_000, date=d(5), merchant="Ramesh Kumar", account="1234"),
    ),
    dict(
        bank="Loan EMI",
        text="EMI of Rs 2,499.00 for your loan account XX7766 has been debited on 05-11-2026.",
        expect=dict(kind=DEBIT, amount=249_900, date=d(5), merchant=None),
    ),
    dict(
        bank="Salary credit",
        text="Rs.55,000.00 credited to your A/c XX1234 on 31-10-26 by NEFT from ACME "
        "TECHNOLOGIES PVT LTD. Avl Bal Rs.58,200.00",
        expect=dict(kind=CREDIT, amount=5_500_000, date=d(31, 10)),
    ),
    dict(
        bank="Refund",
        text="Refund of Rs.499.00 from AMAZON has been credited to your A/c XX1234 on 03-11-26.",
        expect=dict(kind=CREDIT, amount=49_900, date=d(3)),
    ),
    dict(
        bank="Reversal",
        text="Rs 250 debited on 01-11-26 has been reversed to your A/c XX1234.",
        expect=dict(kind=CREDIT, amount=25_000, date=d(1)),
    ),
    # ---------- Wallets and card apps ----------
    dict(
        bank="Paytm Payments Bank",
        text="Paid Rs.60 to Raju Tea Stall from Paytm Balance. Updated Balance: Rs 1,240. "
        "More details: https://paytm.me/x-YzAbC",
        expect=dict(kind=DEBIT, amount=6_000, date=RECEIVED, merchant="Raju Tea Stall"),
    ),
    dict(
        bank="Airtel Payments Bank",
        text="Rs.199.00 paid to Airtel Prepaid 98XXXXXX12 from your Airtel Payments Bank a/c. "
        "Txn ID 631056565656.",
        expect=dict(kind=DEBIT, amount=19_900, date=RECEIVED, merchant="Airtel Prepaid"),
    ),
    dict(
        bank="Amazon Pay balance",
        text="You have paid Rs.299.00 to Jio Prepaid using Amazon Pay balance. "
        "Order ID: 404-1234567-1234567.",
        expect=dict(kind=DEBIT, amount=29_900, date=RECEIVED, merchant="Jio Prepaid"),
    ),
    dict(
        bank="OneCard",
        text="You've spent ₹540 on OneCard xx1122 at Starbucks on 05 Nov. Available limit: "
        "₹59,460.",
        expect=dict(kind=DEBIT, amount=54_000, date=d(5), merchant="Starbucks", account="1122"),
    ),
    dict(
        bank="slice",
        text="₹249 spent at Swiggy using your slice card. Txn ID: 12345678",
        expect=dict(kind=DEBIT, amount=24_900, date=RECEIVED, merchant="Swiggy"),
    ),
    # ---------- Not transactions ----------
    dict(
        bank="HDFC OTP",
        text="123456 is your OTP for txn of INR 1,299.00 at AMAZON on HDFC Bank card 5678. "
        "Valid for 3 mins. Do not share OTP with anyone.",
        expect=dict(kind=SKIP, reason="otp"),
    ),
    dict(
        bank="OTP",
        text="Dear Customer, 482910 is the One Time Password for your transaction of Rs 650 at "
        "ZOMATO. Do not share.",
        expect=dict(kind=SKIP, reason="otp"),
    ),
    dict(
        bank="UPI failed",
        text="Your UPI transaction of Rs.300 to swiggy@ybl failed due to insufficient balance. "
        "Ref 631078787878.",
        expect=dict(kind=SKIP, reason="failed"),
    ),
    dict(
        bank="Loan offer",
        text="Congratulations! You are pre-approved for a Personal Loan of Rs 5,00,000 at 10.5% "
        "p.a. Apply now: https://bit.ly/x T&C apply",
        expect=dict(kind=SKIP, reason="offer"),
    ),
    dict(
        bank="Cashback offer",
        text="Get flat Rs 100 cashback on your next recharge above Rs 299 via PhonePe. Offer "
        "valid till 10 Nov. T&C",
        expect=dict(kind=SKIP, reason="offer"),
    ),
    dict(
        bank="Card statement",
        text="Your HDFC Bank Credit Card XX4455 statement is generated. Total Amount Due: "
        "Rs 12,345.00. Minimum Amount Due: Rs 620.00. Due Date: 20-Nov-26.",
        expect=dict(kind=SKIP, reason="reminder"),
    ),
    dict(
        bank="UPI collect request",
        text="rahul@okicici has requested money from you on Google Pay. On approving, "
        "INR 500.00 will be debited from your account.",
        expect=dict(kind=SKIP, reason="request"),
    ),
    dict(
        bank="Autopay reminder",
        text="Your Netflix autopay mandate of Rs 199 will be debited on 07-Nov-26 from A/c XX1234.",
        expect=dict(kind=SKIP, reason="reminder"),
    ),
]
