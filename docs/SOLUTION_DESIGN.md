# DNSC e-Clearance Hub — Solution Design

## 1. Problem and Objective

The traditional end-of-semester clearance process requires students to visit different offices to check their records and obtain clearance. This process can take time, especially when students need to visit several offices separately.

The DNSC e-Clearance Hub aims to simplify this process by providing a centralized web application where students can view their clearance status from the Library and Accounting offices in one place.

The Hub serves as an integration layer between the existing office systems. It collects and processes information from the Registrar API, Library XML exports, and Accounting CSV exports. It does not replace the original office systems or independently settle a student's financial or other obligations.

The main objective is to make clearance information easier to access, manage, and verify through a centralized system.

## 2. Stakeholders

The system involves the following stakeholders:

- **Students:** View their student information and clearance status from the Library and Accounting offices.
- **Library Staff:** Review student records and update Library clearance statuses and remarks.
- **Accounting Staff:** Review student records and update Accounting clearance statuses and remarks.
- **Registrar Staff:** Review the student masterlist and download clearance reports.
- **E-Clearance Staff:** Verify student information through the student verification and QR scanning functions.

The individual project focuses on the Registrar, Library, and Accounting sources. Student Affairs integration is outside the scope of this implementation.

## 3. Source Systems and Data Formats

The Hub integrates information from the following sources:

| Source | Data | Interface / Format | Hub Handling |
|---|---|---|---|
| Registrar | Student ID, name, program, year level, email, and enrollment status | Read-only REST API / JSON | Retrieves and synchronizes student records into the Hub masterlist. |
| Library | Borrower records, unreturned books, and unpaid fines | XML export file | Verifies the signed manifest, validates XML records, and maps accepted records into the common clearance structure. |
| Accounting/Cashier | Student number, assessed amount, paid amount, balance, and payment date | CSV export file | Verifies the signed manifest, validates CSV records, and maps accepted records into the common clearance structure. |
| Nager.Date | Philippine public holidays | REST API / JSON | Retrieves public holidays used in calculating working-day deadlines. |

The Registrar serves as the main reference for student information. Library and Accounting records are matched against the student masterlist before they are accepted into the Hub.

## 4. System Architecture and Data Flow

The DNSC e-Clearance Hub uses Python Flask for the web application and REST API, with SQLite as its database.

The Registrar provides student information through a read-only API. Library and Accounting provide files that are processed by the automation script and their respective import adapters. The Hub also consumes the Nager.Date API to retrieve Philippine public holidays for working-day deadline calculations.

### System Architecture Diagram

```mermaid
flowchart LR
    R[Registrar Mock API<br/>JSON] --> S[Registrar Synchronization]

    L[Library Export<br/>XML] --> A[Automation Script]
    C[Accounting Export<br/>CSV] --> A

    A --> V[Manifest Verification<br/>and Import Adapters]
    S --> DB[(SQLite Hub Database)]
    V --> DB

    N[Nager.Date API<br/>Public Holidays] --> D[Working-Day Deadline Service]

    DB --> API[Hub REST API]
    D --> API

    API --> ST[Student Web Client]
    API --> LS[Library Staff Client]
    API --> AS[Accounting Staff Client]
    API --> RS[Registrar Staff Client]
    API --> ES[E-Clearance Staff Client]
```

### Data Flow Description

1. The Hub retrieves student information from the Registrar API through the Registrar synchronization process.
2. Library XML and Accounting CSV files are placed in the drop folder.
3. The automation script processes the available files using the corresponding import functions.
4. The import process checks the signed manifests and validates the source records before accepting them.
5. Valid records are mapped into the common clearance structure and stored in the SQLite database.
6. Rejected records are recorded in the import rejection records with reasons for rejection.
7. Successfully processed source files and their corresponding manifests are moved to the archive folder.
8. The Hub REST API provides endpoints for student and staff operations.
9. The web application presents the information and allows authorized staff to manage their respective clearance records.
10. The deadline service uses Philippine public holidays and weekends when calculating working-day deadlines.

## 5. Common Clearance Data Structure

The Hub uses a common structure to organize clearance records from the different offices.

Each clearance record contains the following fields:

| Field | Description |
|---|---|
| `student_id` | Identifies the student associated with the clearance record. |
| `office` | Identifies the office responsible for the record, such as Library or Accounting. |
| `status` | Indicates whether the student is CLEARED or HOLD. |
| `reason` | Contains the explanation or remarks associated with the clearance status. |
| `updated_at` | Records when the clearance information was last updated. |

The allowed office values are `library` and `accounting`. The stored clearance status values are `CLEARED` and `HOLD`.

If an office has no clearance record for a student, the system displays its status as `PENDING`.

### Overall Clearance Status

The overall clearance status is determined by the Library and Accounting records.

- `CLEARED` – Both Library and Accounting statuses are `CLEARED`.
- `HOLD` – At least one office is not `CLEARED`, including when an office has a `PENDING` status.

A missing office record is not automatically considered cleared. It is displayed as `PENDING`, while the overall status remains `HOLD` until both offices are cleared.

## 6. Emerging Technology Choice: QR Clearance Slip

The project uses a QR clearance slip as its emerging technology component. The QR code provides a convenient way to verify a student's clearance information through the Hub's verification endpoint.

The QR code contains a signed token generated using HMAC. When the QR code is scanned, the verification process checks the token's authenticity and validity before retrieving the corresponding clearance information from the Hub.

The token has a limited validity period of 24 hours. The verification process also checks the token's issue time to reject tokens with issue times that are too far in the future.

The public verification page can be accessed by anyone who possesses a valid QR token. The page displays the verification result while masking sensitive student information. A separate staff scanning function is restricted to authorized E-Clearance staff.

The QR clearance slip is generated for students whose Library and Accounting clearance records are both marked as `CLEARED`.

This technology was selected because it provides a convenient way to verify clearance information without requiring staff to manually search through paper records. It supports faster verification and reduces dependence on physical clearance documents.

The QR clearance slip does not replace official Registrar, Library, or Accounting records. It only verifies the clearance information currently stored in the Hub.

## 7. Security Controls

The system applies security measures to protect student information and prevent unauthorized access.

- **Password Protection:** User passwords are stored using salted password hashing.
- **Authentication:** Flask login sessions are used to maintain authenticated user access.
- **Role-Based Access Control:** Access to private pages and protected endpoints is restricted according to user roles.
- **Database Security:** SQLAlchemy ORM is used for database operations to support parameterized queries.
- **Environment Variables:** Application secrets and sensitive configuration values are loaded through environment variables and the `.env` file.
- **Signed Import Files:** HMAC verification is performed on import manifests before source files are processed.
- **File Integrity:** SHA-256 file hashes are checked to detect changes to signed source files.
- **Replay Protection:** Previously used manifest nonces are rejected to prevent replayed imports.
- **Student Information Masking:** Student IDs are masked in public verification views and reports where required.
- **HTTPS Consideration:** The current project runs in a local development environment. HTTPS must be configured before deployment in a public production environment.

## 8. Digital Transformation Impact

The DNSC e-Clearance Hub demonstrates how the traditional clearance process can be improved through system integration and automation.

Students can view their Library and Accounting clearance results in one portal instead of checking each office separately. Office staff can update their respective clearance records through the web application, while Registrar staff can review the combined student records and download reports.

Automated data importing reduces repeated manual encoding of information from different office files. The use of validation and rejection records also helps identify incorrect or unmatched source data.

The QR clearance slip provides another way to verify clearance information without relying entirely on printed clearance documents.

Overall, the system demonstrates how existing office information can be integrated into a centralized application while allowing the original source systems to remain separate.

## 9. Scope and Limitations

The DNSC e-Clearance Hub is a prototype developed for the IT312 final project.

The project uses synthetic student and office records supplied through the starter materials. The Registrar service is a mock API and does not represent a live connection to the actual DNSC Registrar system.

The system integrates only the Registrar, Library, and Accounting sources required for the individual project scope. Student Affairs integration is not included.

The application does not process actual tuition payments, modify the original office systems, or independently confirm transactions outside the information supplied to the Hub.

The QR clearance slip verifies the status stored in the Hub and should not be treated as a replacement for official office records.

The application is currently intended for local development and demonstration. Additional deployment configuration, including HTTPS and production server settings, would be needed before public use.

User evaluation and final demonstration results must be documented separately using the actual evaluation forms and test evidence.
```

## 2. `docs/USER_GUIDE.md`

Replace the existing contents with this updated version:

<CodeBlock language="markdown" editable>
# DNSC e-Clearance Hub — User Guide

## 1. Introduction

The DNSC e-Clearance Hub is a web-based application that centralizes student clearance information from the Library and Accounting offices.

This guide explains how to set up and run the application locally, use its different user roles, process imported records, and access the QR verification feature.

## 2. Local Setup (Windows / VS Code)

### 2.1 Extract and Open the Project

1. Extract the project folder.
2. Open Visual Studio Code.
3. Select **File > Open Folder**.
4. Choose the DNSC e-Clearance Hub project folder.
5. Open the VS Code terminal inside the project folder.

### 2.2 Create a Virtual Environment

Run:

```bash
python -m venv venv
```

Activate the virtual environment.

**PowerShell:**

```powershell
venv\Scripts\Activate.ps1
```

**Command Prompt (CMD):**

```cmd
venv\Scripts\activate.bat
```

If PowerShell blocks script execution, use CMD or configure the appropriate PowerShell execution policy.

### 2.3 Install Dependencies

Run:

```bash
pip install -r requirements.txt
```

Wait until the required packages have finished installing.

### 2.4 Configure Environment Variables

1. Locate the `.env.example` file.
2. Create a copy named `.env`.
3. Open `.env`.
4. Configure the required application settings and unique secret values.

Do not share or commit the `.env` file because it contains sensitive configuration values.

### 2.5 Start the Registrar Mock API

Open a separate terminal in the project folder and activate the virtual environment.

Start the mock Registrar service:

```bash
python registrar_mock_api.py
```

Use the same API key configured in the application's environment settings.

Keep this terminal running while using the application.

### 2.6 Synchronize and Import Records

Open another terminal, activate the virtual environment, and run:

```bash
python automation/run_imports.py
```

This process synchronizes student information from the Registrar mock API and processes available Library and Accounting import files.

### 2.7 Create Staff Accounts

Run:

```bash
python create_staff.py
```

This script creates the configured staff accounts for the application.

### 2.8 Start the Web Application

Run:

```bash
python app.py
```

Open the application in your browser:

```text
http://127.0.0.1:5000
```

The Registrar mock API and Flask application must remain running when their services are needed.

---

## 3. User Roles and Functions

The system uses role-based access control. Each user can access only the functions permitted for their assigned role.

### 3.1 Student

Students can:

- Register using a student ID available in the Registrar masterlist.
- Sign in to their accounts.
- View their personal student information.
- Check their Library and Accounting clearance statuses.
- View their overall clearance status.
- Calculate clearance deadlines.
- Generate and print a QR clearance slip when both offices are cleared.
- Change their username and password.

### 3.2 Library Staff

Library Staff can:

- Sign in using their staff account.
- Search for students.
- View Library-related student records.
- Review imported Library information.
- Review borrowed books and unpaid fines.
- Clear eligible imported Library records.
- Update Library clearance statuses and reasons.

Library Staff can only manage Library clearance information.

### 3.3 Accounting Staff

Accounting Staff can:

- Sign in using their staff account.
- Search for students.
- View Accounting-related clearance records.
- Review student balances and imported financial information.
- Update Accounting clearance statuses and reasons.

Accounting Staff can only manage Accounting clearance information.

### 3.4 Registrar Staff

Registrar Staff can:

- Sign in using their staff account.
- View the student masterlist.
- Search student records.
- Review Library and Accounting clearance statuses.
- View combined clearance information.
- Download student clearance reports in CSV and JSON formats.
- Print a student's clearance slip when both offices are cleared.

### 3.5 E-Clearance Staff

E-Clearance Staff can:

- Sign in using their authorized staff account.
- Search for student records.
- Access the Verify Student page.
- Scan and verify student QR clearance slips.
- View the corresponding student information and clearance details after successful verification.

---

## 4. Clearance Status Guide

The system uses three statuses when displaying office clearance information.

| Status | Meaning |
|---|---|
| `CLEARED` | The office confirms that the student has no outstanding obligations. |
| `HOLD` | The office confirms that the student has an outstanding obligation. |
| `PENDING` | No office clearance record is available or verification is still pending. |

### Overall Clearance Status

The overall status is determined by the Library and Accounting clearance records.

- `CLEARED` means both offices have marked the student as cleared.
- `HOLD` means at least one office is not cleared, including when an office status is still pending.

A student must have both Library and Accounting statuses marked as `CLEARED` before generating a QR clearance slip.

---

## 5. Import Process

The Hub processes Library and Accounting records through an automated import process.

### 5.1 Prepare the Import Files

Place the following files inside the `drop_folder/` directory:

- Signed Library XML file and its corresponding `.manifest.json` file.
- Signed Accounting CSV file and its corresponding `.manifest.json` file.

The files must follow the required source formats and validation rules.

### 5.2 Run the Import Process

Open the terminal in the project folder, activate the virtual environment, and run:

```bash
python automation/run_imports.py
```

The script performs the following operations:

1. Synchronizes student information from the Registrar mock API.
2. Checks the available import files.
3. Verifies the signed manifests.
4. Checks file integrity.
5. Validates the imported records.
6. Matches student IDs against the Registrar masterlist.
7. Processes valid records.
8. Records rejected rows and their rejection reasons.
9. Archives successfully processed files.

### 5.3 Check Import Results

After running the import process:

- Check the timestamped log files inside `logs/`.
- Check successfully processed files inside `archive/`.
- Review rejected records in the database's `import_rejects` table.
- Check the application to confirm that the imported clearance information is reflected correctly.

Successfully processed files are moved to the archive folder. Failed files remain in the drop folder for correction and reprocessing.

---

## 6. QR Clearance Slip and Verification

The QR clearance slip allows authorized personnel and other users with a valid token to verify clearance information through the Hub.

### 6.1 Generate a QR Clearance Slip

1. Sign in using a student account.
2. Open the student's clearance dashboard.
3. Confirm that both Library and Accounting statuses are `CLEARED`.
4. Open the QR clearance slip or print page.
5. Generate or print the available QR clearance slip.

If either office is not cleared, the system does not generate a QR code.

### 6.2 Public QR Verification

A valid QR code can be opened using a QR scanner or compatible mobile device.

The public verification page displays the verification result and masked student information.

### 6.3 Staff QR Scanning

1. Sign in using an E-Clearance Staff account.
2. Open the Verify Student page.
3. Allow camera access when prompted.
4. Position the QR code within the scanner area.
5. Wait for the system to verify the token.
6. Review the displayed student information and clearance details.

The staff scanning function is restricted to authorized E-Clearance Staff accounts.

### 6.4 QR Token Validity

QR tokens are digitally signed using HMAC and have a limited validity period of 24 hours.

Expired or invalid tokens are rejected by the verification process.

---

## 7. Accessing the Application on a Phone

A phone can access the application when it can connect to the computer running the Flask application.

### 7.1 Connect to the Same Network

Connect the phone and computer to the same Wi-Fi network or mobile hotspot.

### 7.2 Configure the Application Address

Set the `PUBLIC_BASE_URL` value in `.env` to the computer's current local network address and application port.

Example:

```env
PUBLIC_BASE_URL=http://192.168.1.100:5000
```

Replace the example address with the computer's actual LAN IP address.

### 7.3 Run the Application for Network Access

The Flask application must listen on the network interface rather than only on localhost.

The computer's firewall must also allow the application port.

Open the computer's LAN address on the phone's browser:

```text
http://192.168.1.100:5000
```

Replace the example address with the computer's actual LAN IP address.

A LAN address can change when reconnecting to Wi-Fi or a hotspot. Update the configuration if the address changes, and restart the application.

---

## 8. Database Information

The application uses SQLite as its database.

The database file is named:

```text
dnsc_clearance.db
```

The database stores application information such as:

- Student records
- User accounts
- Clearance records
- Import rejection records
- Other application-related records

SQLite is a file-based database and does not require a separate MySQL or XAMPP database server.

---

## 9. Important Limitations

1. The Registrar data used in the project is synthetic.
2. The Registrar service is a mock API and does not connect to the live DNSC Registrar system.
3. The application is a classroom prototype and does not connect to live DNSC office systems.
4. The Hub does not process actual tuition payments or modify original office records.
5. The QR verification page checks the information currently stored in the Hub.
6. The application is intended for local development and demonstration.
7. Before public deployment, configure HTTPS, production secrets, database backups, and a production server.

---

## 10. Troubleshooting

| Problem | Possible Solution |
|---|---|
| Python command is not recognized | Check the Python installation and PATH configuration. |
| Virtual environment activation fails | Use CMD activation or configure the PowerShell execution policy. |
| Missing Python packages | Activate the virtual environment and run `pip install -r requirements.txt`. |
| Registrar API connection error | Confirm that the mock Registrar API is running and that the configured API key matches. |
| Application cannot connect to the database | Check the database configuration and confirm that the application has access to its database file. |
| Import files are rejected | Review the import logs, manifest, source file format, and rejection reasons. |
| QR code cannot be verified | Check whether the token is valid and has not expired. |
| Phone cannot access the application | Check the LAN address, network connection, Flask host configuration, and firewall settings. |

---

## 11. Conclusion

The DNSC e-Clearance Hub provides a centralized way to view and manage student clearance information from the Library and Accounting offices.

By following this guide, students and authorized staff can use the application's available functions, while administrators can run the application and process the required source records.
