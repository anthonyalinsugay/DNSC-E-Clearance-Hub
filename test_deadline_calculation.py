from app import create_app
from app.services import calculate_working_day_deadline
from datetime import date

app = create_app()

with app.app_context():
    print("TESTING CLEARANCE DEADLINE CALCULATION...")

    start_date = date(2026, 2, 16)
    working_days = 10

    try:
        deadline = calculate_working_day_deadline(
            start_date,
            working_days
        )

        expected_deadline = date(2026, 3, 3)

        print("Start date:", start_date)
        print("Working days:", working_days)
        print("Calculated deadline:", deadline)
        print("Expected deadline:", expected_deadline)

        if deadline == expected_deadline:
            print("\nRESULT: PASSED")
            print("Weekends and Philippine holidays were skipped.")
        else:
            print("\nRESULT: FAILED")
            print("The calculated deadline does not match.")

    except RuntimeError as e:
        print("API ERROR:", e)