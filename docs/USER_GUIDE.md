# DNSC e-Clearance Hub — User Guide

## Local Setup (Windows / VS Code)

1. Extract the project folder and open it in VS Code.
2. Open the VS Code terminal in the project folder.
3. Create a virtual environment:

   ```bash
   python -m venv venv
   ```

4. Activate the virtual environment.

   **PowerShell:**
   ```powershell
   venv\Scripts\Activate.ps1
   ```

   **CMD:**
   ```cmd
   venv\Scripts\activate.bat
   ```

5. Install the required dependencies:

   ```bash
   pip install -r requirements.txt
   ```

6. Copy `.env.example` to `.env` and configure the required settings and unique secret values. Do not share or commit the `.env` file.
7. In Terminal 1, start the mock Registrar API using the same API key configured in `.env`.
8. In Terminal 2, run the import and synchronization process:

   ```bash
   python automation/run_imports.py
   ```

9. Run the staff account creation script:

   ```bash
   python create_staff.py
   ```

10. Start the Flask application:

    ```bash
    python app.py
    ```

11. Open the application in your browser:

    ```text
    http://127.0.0.1:5000
    ```

## Roles

- **Student:** Register using a student ID present in the Registrar masterlist, sign in, view personal information and clearance status, change account credentials, calculate clearance deadlines, and generate or print a QR clearance slip when both offices are cleared.
- **Library Staff:** Search the student list, review Library records, borrowed books and unpaid fines, and update only Library clearance status and reason.
- **Accounting Staff:** Search the student list, review Accounting records, and update only Accounting clearance status and reason.
- **Registrar Staff:** View the student masterlist and combined clearance status, download CSV and JSON reports, and print eligible clearance slips.
- **E-Clearance Staff:** Search student records, access the Verify Student page, scan QR clearance slips, and view student information after successful verification.

## Clearance Status

The system uses the following clearance statuses:

| Status | Description |
|---|---|
| `CLEARED` | The office confirms that the student has no outstanding obligations. |
| `HOLD` | The office confirms that the student has an outstanding obligation. |
| `PENDING` | No office clearance record is available or verification is still pending. |

The overall clearance status becomes `CLEARED` only when both Library and Accounting statuses are `CLEARED`. Otherwise, the overall status is `HOLD`.

## Import Process

1. Place a signed Library XML or Accounting CSV file and its corresponding `.manifest.json` file in `drop_folder/`.
2. Open the project terminal and activate the virtual environment.
3. Run the import process:

   ```bash
   python automation/run_imports.py
   ```

4. Check the timestamped logs in `logs/`.
5. Successfully processed files are moved to `archive/`.
6. Failed files remain in `drop_folder/` for correction and reprocessing.
7. Review rejected rows in the database's `import_rejects` table.

The import process also synchronizes student information from the Registrar mock API, validates source records, verifies manifests, checks file integrity, and prevents previously used manifest nonces from being replayed.

## QR Clearance Slip and Verification

1. Sign in using a student account.
2. Check that both Library and Accounting statuses are `CLEARED`.
3. Open the QR clearance slip or print page.
4. Generate or print the available QR code.
5. The QR code can be scanned using a compatible mobile device or the E-Clearance Staff scanner.
6. The public verification page displays the verification result with masked student information.
7. The authorized E-Clearance Staff scanner displays the corresponding student information and clearance details.

QR tokens are digitally signed using HMAC and have a validity period of 24 hours. Invalid or expired tokens are rejected.

## QR Slip on a Phone

For a phone to open a QR verification URL, the phone and computer must be connected to the same local network or mobile hotspot.

1. Check the computer's current LAN IP address.
2. Set `PUBLIC_BASE_URL` in `.env` to the computer's LAN address and application port.

   Example:

   ```env
   PUBLIC_BASE_URL=http://192.168.1.100:5000
   ```

3. Replace the example IP address with the computer's actual LAN IP address.
4. Configure Flask to listen on the network interface and allow the application port through the computer's firewall.
5. Restart Flask and regenerate the QR code if necessary.
6. Open the computer's LAN address on the phone's browser.

A LAN address can change when reconnecting to Wi-Fi or a hotspot. Update the configuration when the address changes.

## Database

The application uses SQLite as its database. The database file is named:

```text
dnsc_clearance.db
```

It stores student records, user accounts, clearance records, import rejection records, and other application data.

SQLite is file-based and does not require a separate MySQL or XAMPP database server.

## Important Limitations

1. The mock Registrar data is synthetic.
2. The system is a classroom prototype and does not connect to live DNSC systems.
3. The Hub does not process actual tuition payments or modify the original office records.
4. The QR verification page verifies the Hub's current records only.
5. The application is intended for local development and demonstration.
6. Before public deployment, configure HTTPS, production secrets, database backups, and a production server.
