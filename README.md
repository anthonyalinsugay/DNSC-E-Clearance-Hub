# DNSC e-Clearance Hub

A Flask and SQLite-based web application prototype developed for the IT312 Individual Track A project at Davao del Norte State College.

The system centralizes student clearance monitoring, integrates with a mock Registrar API, processes Library XML and Accounting CSV data imports, and provides QR code verification.

## Project Information

- **Project:** DNSC e-Clearance Hub
- **Track:** Individual Track A
- **Course:** IT312
- **Institution:** Davao del Norte State College
- **Technology:** Python, Flask, SQLite, HTML, CSS, JavaScript, and REST API

## 1. Project Overview

The DNSC e-Clearance Hub is a web-based student clearance management system designed to organize and monitor student clearance requirements from different offices.

It retrieves student information through a mock Registrar REST API and processes Library XML and Accounting CSV files. The system validates imported records and consolidates the resulting clearance information in one central application.

It also provides role-based access, clearance monitoring, student search, reports, and QR code verification.

**Project status:** This is an academic prototype that uses synthetic sample data. It is not an officially deployed DNSC system.

## 2. Main Features

- Registrar API integration
- Library XML and Accounting CSV imports
- Data mapping and validation
- HMAC manifest verification and SHA-256 file integrity checking
- Duplicate detection and replay protection
- Import activity and rejected-record logging
- Role-based access control
- Student clearance monitoring
- Student search and verification
- Signed QR clearance slips
- QR token verification
- Holiday-based working-day deadline calculation
- CSV and JSON reports
- Automated testing using Pytest

## 3. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| Flask | Web application framework |
| SQLite | Database |
| Flask-SQLAlchemy | Database management |
| Flask-Login | User authentication |
| Flask-Bcrypt | Password hashing |
| HTML and CSS | User interface |
| JavaScript | Frontend interactions |
| REST API | System communication |
| JSON, XML, CSV | Data exchange |
| HMAC-SHA256 | Signature verification |
| SHA-256 | File integrity checking |
| Nager.Date API | Holiday information |
| Pytest | Automated testing |

## 4. Project Structure

```text
DNSC_EClearance_Hub_Complete/
│
├── app/
│   ├── models/
│   ├── routes/
│   ├── static/
│   ├── templates/
│   ├── qr_service.py
│   ├── services.py
│   └── __init__.py
│
├── automation/
│   └── run_imports.py
│
├── docs/
│   ├── API_SPEC.md
│   ├── MAPPING_SPEC.md
│   ├── SOLUTION_DESIGN.md
│   ├── USER_GUIDE.md
│   └── other project documentation
│
├── tests/
├── data/
├── drop_folder/
├── archive/
├── logs/
│
├── app.py
├── config.py
├── database.py
├── registrar_mock_api.py
├── registrar_students.json
├── create_eclearance_staff.py
├── create_staff.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

The virtual environment, actual `.env` file, SQLite databases, logs, and private uploaded files should remain local and should not be committed to GitHub.

## 5. Installation and Setup

### Requirements

- Python 3
- Git
- Visual Studio Code (recommended)

### Step 1: Clone the repository

```powershell
git clone https://github.com/anthonyalinsugay/DNSC-E-Clearance-Hub.git
```

Open the downloaded project folder in Visual Studio Code.

### Step 2: Create a virtual environment

```powershell
python -m venv venv
```

### Step 3: Activate the virtual environment

For PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

Then activate the environment again.

Alternatively, use Command Prompt:

```cmd
venv\Scripts\activate.bat
```

### Step 4: Install dependencies

```powershell
pip install -r requirements.txt
```

### Step 5: Configure environment variables

Create a local `.env` file by copying `.env.example`.

```powershell
Copy-Item .env.example .env
```

Configure the required values locally.

The environment variable names used by the application are:

- `FLASK_SECRET_KEY`
- `DATABASE_URL`
- `REGISTRAR_BASE_URL`
- `REGISTRAR_API_KEY`
- `TEMP_STUDENT_PASSWORD`
- `IMPORT_HMAC_KEY`
- `NAGER_COUNTRY`
- `PUBLIC_BASE_URL`
- `CLEARANCE_WORKING_DAYS`
- `FLASK_DEBUG`
- `PORT`

Do not upload your actual `.env` file or real secret values to GitHub.

The `.env.example` file should remain in the repository with placeholder values.

### Step 6: Database initialization

The application uses SQLite and Flask-SQLAlchemy.

Missing database tables are created automatically when the Flask application initializes.

A newly created database does not automatically contain the existing student records, clearance records, or user accounts.

## 6. Running the System

The project has three main execution components: the mock Registrar API, the data importer, and the Flask web application.

Keep the required terminals running during testing.

### A. Start the Mock Registrar API

Open a separate terminal and activate the virtual environment.

Set the `REGISTRAR_API_KEY` environment variable to the same local key configured for the application.

Then run:

```powershell
python registrar_mock_api.py
```

The mock Registrar API runs locally on port 8001 by default.

### B. Run the Data Importer

Open another terminal and activate the virtual environment.

Run:

```powershell
python automation/run_imports.py
```

The importer:

1. Synchronizes student information from the mock Registrar API.
2. Processes supported Library XML files.
3. Processes supported Accounting CSV files.
4. Validates imported records and manifests.
5. Records rejected records and import results.
6. Archives successfully processed files.

Place the required XML and CSV files, together with their corresponding manifests, in the configured `drop_folder/`.

### C. Start the Flask Server and Browser Client

Open another terminal and activate the virtual environment.

Run:

```powershell
python app.py
```

Open the application in your browser:

```text
http://127.0.0.1:5000
```

The browser-based interface is served by the Flask application. No separate frontend development server is required.

Keep the Registrar API and Flask server running while testing features that depend on them.

## 7. Creating Staff Accounts

The project includes scripts for creating staff accounts.

**E-Clearance Staff:**

```powershell
python create_eclearance_staff.py
```

**Office Staff:**

```powershell
python create_staff.py
```

The office staff script supports Library, Accounting, and Registrar staff accounts.

Follow the terminal prompts to create the accounts.

Passwords are stored as hashes rather than plain-text passwords.

## 8. User Roles

The system provides the following roles:

- **Student:** Views personal information, clearance statuses, and available QR clearance slips.
- **E-Clearance Staff:** Monitors centralized clearance records and overall clearance progress.
- **Library Staff:** Manages Library clearance information and remarks.
- **Accounting Staff:** Manages Accounting clearance information and remarks.
- **Registrar Staff:** Reviews student information and accesses available reports.

Role-based permissions restrict access to authorized functions.

## 9. API Integration

The Hub provides REST API endpoints for supported application operations.

The mock Registrar API provides student information through REST API requests.

The system also supports endpoints for student records, clearance information, QR verification, holidays, and reports.

Refer to `docs/API_SPEC.md` for the API specifications.

## 10. Data Import and Validation

The system processes two main office data formats:

**Library**
- XML data import
- Required-field validation
- Duplicate and invalid-record checking

**Accounting**
- CSV data import
- Approved-column validation
- Payment-related information validation

The import process also uses:

- HMAC manifest signature verification
- SHA-256 file integrity checking
- Replay protection
- Rejected-record logging
- Import activity logging
- Archiving of successfully processed files

Refer to `docs/MAPPING_SPEC.md` for the data mapping and validation rules.

## 11. QR Code Verification

The system generates signed QR clearance slips for students who meet the required clearance conditions.

QR tokens use HMAC-SHA256 signing and include a validity period.

When scanned, the system verifies the token and retrieves the student's current stored clearance information.

QR verification is intended for prototype clearance checking and does not replace official office records.

## 12. Automated Testing

The project uses Pytest for automated testing.

To run the test suite:

```powershell
python -m pytest -v
```

Or:

```powershell
pytest -q
```

The tests cover application startup, authentication, role-based permissions, clearance operations, API handling, reports, QR verification, and import validation.

Use the actual test results from your machine when reporting the final testing outcome.

## 13. Project Documentation

Additional technical documentation is available in the `docs/` folder.

| Document | Description |
|---|---|
| `API_SPEC.md` | API endpoint specifications |
| `SOLUTION_DESIGN.md` | System architecture and design |
| `MAPPING_SPEC.md` | Data mapping and validation rules |
| `USER_GUIDE.md` | Application usage instructions |

## 14. Security and Data Protection

The project includes password hashing, role-based access control, environment-based configuration, signed QR tokens, manifest verification, file integrity checking, and input validation.

The following files and folders must not be uploaded to GitHub:

- `.env`
- Virtual environment folders
- SQLite database files
- Private uploaded files
- Logs containing sensitive information
- Personal credentials and secret keys

Keep `.env.example` in the repository with placeholder values.

## 15. Project Limitations

- The Registrar API uses synthetic sample data and is not connected to the official DNSC Registrar system.
- Library and Accounting data are received through XML and CSV imports.
- The application is an academic prototype intended for local development and demonstration.
- QR verification checks the Hub's stored clearance information.
- Production deployment requires additional security configuration, HTTPS, backups, and a production server.
- SQLite is used for local database storage.

## 16. Project Information

**Project Title:** DNSC e-Clearance Hub  
**Project Track:** Individual Track A  
**Course:** IT312  
**Institution:** Davao del Norte State College  
**Program:** Bachelor of Science in Information Technology

Developed as an academic project for the IT312 course requirements.

---

**Academic Project Notice:** This application is a prototype developed for educational and demonstration purposes. Sample student information and mock API records are not official DNSC student records.
