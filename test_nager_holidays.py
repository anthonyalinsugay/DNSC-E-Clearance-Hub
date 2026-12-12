from app import create_app
from app.services import get_public_holidays

app = create_app()

with app.app_context():
    print("TESTING NAGER.DATE API...")

    try:
        holidays = get_public_holidays(2026)

        print("API CONNECTION: SUCCESS")
        print("Country: Philippines")
        print("Year: 2026")
        print("Total holidays:", len(holidays))

        print("\nFIRST 5 HOLIDAYS:")
        for holiday in holidays[:5]:
            print(holiday["date"], "-", holiday["localName"])

    except RuntimeError as e:
        print("API TEST FAILED:", e)