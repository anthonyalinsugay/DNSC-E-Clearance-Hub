# API Specification
## DNSC e-Clearance Hub

## 1. Overview

The DNSC e-Clearance Hub provides API endpoints for retrieving student information, managing clearance records, checking clearance status, calculating deadlines, generating QR codes, and verifying clearance slips.

The API is built using Flask and communicates with the application's SQLite database.

### Base URL

```text
http://127.0.0.1:5000/api
```

### Authentication

Most endpoints require the user to be logged in. Access is controlled through role-based permissions.

The system uses the following user roles:

- `student`
- `library_staff`
- `accounting_staff`
- `registrar_staff`
- `eclearance_staff`

Unauthenticated requests to protected routes are redirected to the login page. Users who are logged in but do not have the required role receive a `403 Forbidden` response.

---

## 2. Public Endpoints

### 2.1 Check API Health

**Endpoint:** `GET /health`

**Access:** Public

**Description:** Checks whether the API is running.

**Example Response:**

```json
{
    "status": "ok"
}
```

### 2.2 Retrieve Holidays

**Endpoint:** `GET /holidays`

**Access:** Public

**Description:** Retrieves Philippine holidays for a specified year using the Nager.Date service.

**Query Parameter:**

| Parameter | Description |
|---|---|
| `year` | Optional year between 2000 and 2100 |

**Possible Responses:**

- `200 OK` – Holidays retrieved successfully.
- `400 Bad Request` – Invalid year.
- `502 Bad Gateway` – External holiday service error.

---

## 3. Account and Profile Endpoints

### 3.1 Retrieve Current User Information

**Endpoint:** `GET /me`

**Access:** Student, Library Staff, Accounting Staff, Registrar Staff

**Description:** Retrieves information about the currently logged-in user. For students, it also returns profile information and clearance statuses.

**Student Response Fields:**

- Username and role
- Masked student ID
- Full name
- Program and year level
- Email and profile picture
- Registrar status
- Library status
- Accounting status
- Overall clearance status

**Possible Responses:**

- `200 OK` – User information retrieved.
- `404 Not Found` – Student profile does not exist.

### 3.2 Retrieve Own Student ID

**Endpoint:** `GET /me/student-id`

**Access:** Student only

**Description:** Retrieves the currently logged-in student's own unmasked student ID.

**Possible Responses:**

- `200 OK` – Student ID retrieved.
- `404 Not Found` – Student profile does not exist.

### 3.3 Change Username

**Endpoint:** `POST /me/change-username`

**Access:** Student only

**Description:** Allows a student to change their username after providing their current password.

**Request Body:**

```json
{
    "username": "new_username",
    "current_password": "current_password"
}
```

**Validation:**

- Username is required.
- Username must contain 1 to 60 characters.
- Current password must be correct.
- Username must not already exist.

**Possible Responses:**

- `200 OK` – Username changed successfully.
- `400 Bad Request` – Invalid or incomplete input.
- `401 Unauthorized` – Incorrect current password.
- `409 Conflict` – Username already exists.

### 3.4 Change Password

**Endpoint:** `POST /me/change-password`

**Access:** Student only

**Description:** Allows a student to change their account password.

**Request Body:**

```json
{
    "current_password": "old_password",
    "new_password": "new_password123",
    "confirm_password": "new_password123"
}
```

**Validation:**

- All fields are required.
- Current password must be correct.
- New password must contain at least 8 characters.
- New password and confirmation must match.
- New password must be different from the current password.

**Possible Responses:**

- `200 OK` – Password changed successfully.
- `400 Bad Request` – Invalid or incomplete input.
- `401 Unauthorized` – Incorrect current password.

---

## 4. Student and Clearance Endpoints

### 4.1 Search Students

**Endpoint:** `GET /students`

**Access:** Library Staff, Accounting Staff, Registrar Staff, E-Clearance Staff

**Description:** Retrieves student records based on the user's assigned role. The endpoint also supports searching by student ID or full name.

**Query Parameter:**

| Parameter | Description |
|---|---|
| `q` | Optional search keyword for student ID or full name |

**Access Restrictions:**

- Library Staff can view Library-related clearance records.
- Accounting Staff can view Accounting-related clearance records.
- Registrar Staff and E-Clearance Staff can view all clearance records.

**Possible Response:**

- `200 OK` – Student records retrieved.

### 4.2 Retrieve Clearance Records

**Endpoint:** `GET /clearance`

**Access:** Student, Library Staff, Accounting Staff, Registrar Staff

**Description:** Retrieves clearance records based on the logged-in user's role.

**Query Parameter:**

| Parameter | Description |
|---|---|
| `student_id` | Required for staff users to identify the student |

**Access Restrictions:**

- Students can view their own clearance records.
- Library Staff can view Library clearance records.
- Accounting Staff can view Accounting clearance records.
- Registrar Staff can view both office clearance records.

Student access also records clearance activity.

**Possible Responses:**

- `200 OK` – Clearance records retrieved.
- `400 Bad Request` – Missing or invalid student ID.

### 4.3 Update Clearance Status

**Endpoint:** `POST /clearance/<student_id>/<office>`

**Access:** Library Staff, Accounting Staff

**Description:** Allows authorized office staff to update the clearance status of a student.

**Request Body:**

```json
{
    "status": "CLEARED",
    "reason": null
}
```

**Accepted Status Values:**

- `CLEARED`
- `HOLD`

**Validation:**

- Staff can only update their assigned office.
- A reason is required when the status is `HOLD`.
- The reason must be text and must not exceed 255 characters.

**Possible Responses:**

- `200 OK` – Clearance status updated.
- `400 Bad Request` – Invalid input or missing required reason.
- `403 Forbidden` – Staff attempted to update another office's clearance.
- `404 Not Found` – Student does not exist.

---

## 5. Clearance Status Definitions

The system uses three office clearance statuses:

| Status | Description |
|---|---|
| `CLEARED` | The office confirms that the student has no outstanding obligations. |
| `HOLD` | The office confirms that the student has an outstanding obligation. |
| `PENDING` | No office clearance record is available or verification is still pending. |

### Overall Clearance Status

The overall clearance status is determined by the Library and Accounting statuses.

- `CLEARED` – Both Library and Accounting statuses are CLEARED.
- `HOLD` – At least one office is not CLEARED, including when an office status is PENDING.

A missing office record is treated as PENDING and is not automatically considered CLEARED.

---

## 6. Library Endpoints

### 6.1 Retrieve Library Student Details

**Endpoint:** `GET /library/student/<student_id>/details`

**Access:** Library Staff only

**Description:** Retrieves the student's Library clearance information.

**Returned Information:**

- Student name and student ID
- Library clearance status
- Imported record descriptions
- Borrowed books
- Unpaid fines

If no Library clearance record exists, the status defaults to `PENDING`.

**Possible Responses:**

- `200 OK` – Student Library details retrieved.
- `404 Not Found` – Student does not exist.

### 6.2 Clear Imported Library Record

**Endpoint:** `POST /library/student/<student_id>/clear-imported`

**Access:** Library Staff only

**Description:** Removes a selected item from the imported Library record descriptions.

**Request Body:**

```json
{
    "index": 0
}
```

The index must be a nonnegative integer.

**Possible Responses:**

- `200 OK` – Imported record cleared.
- `400 Bad Request` – Invalid index.
- `404 Not Found` – Student or selected record does not exist.

### 6.3 Update Library Status

**Endpoint:** `POST /library/student/<student_id>/status`

**Access:** Library Staff only

**Description:** Updates the Library clearance status of a student.

**Request Body:**

```json
{
    "status": "CLEARED"
}
```

**Accepted Status Values:**

- `CLEARED`
- `HOLD`

The system does not allow a student to be marked as CLEARED while imported records, borrowed books, or unpaid fines remain.

**Possible Responses:**

- `200 OK` – Library status updated.
- `400 Bad Request` – Invalid status.
- `404 Not Found` – Student does not exist.
- `409 Conflict` – Outstanding Library records prevent clearance.

---

## 7. Reports Endpoints

### 7.1 Export Student Clearance Report as CSV

**Endpoint:** `GET /reports/students.csv`

**Access:** Registrar Staff only

**Description:** Generates a downloadable CSV report containing student clearance information.

**Included Fields:**

- Student ID (masked)
- Full name
- Program
- Library status
- Accounting status
- Overall status

**Response:** CSV file download.

### 7.2 Retrieve Student Clearance Report as JSON

**Endpoint:** `GET /reports/students.json`

**Access:** Registrar Staff only

**Description:** Retrieves student clearance information in JSON format.

**Included Fields:**

- Student ID (masked)
- Full name
- Program
- Library status
- Accounting status
- Overall status

**Response:** JSON array containing student clearance records.

---

## 8. Deadline Calculation Endpoint

### 8.1 Calculate Clearance Deadline

**Endpoint:** `GET /deadlines/calculate`

**Access:** Student, Library Staff, Accounting Staff, Registrar Staff

**Description:** Calculates a clearance deadline based on a starting date and the number of working days. The calculation uses Philippine holidays from the Nager.Date service.

**Query Parameters:**

| Parameter | Description |
|---|---|
| `start_date` | Required starting date in YYYY-MM-DD format |
| `working_days` | Optional number of working days; defaults to the configured value |

**Validation:**

- Starting date is required.
- Working days must be between 1 and 365.
- Invalid date formats are rejected.

**Possible Responses:**

- `200 OK` – Deadline calculated successfully.
- `400 Bad Request` – Invalid date or working-day value.
- `502 Bad Gateway` – Holiday service error.

**Example Response Fields:**

```json
{
    "start_date": "2026-12-01",
    "working_days": 10,
    "deadline": "2026-12-15",
    "country": "PH"
}
```

---

## 9. QR Code Endpoints

### 9.1 Generate Student QR Code

**Endpoint:** `GET /qr/generate`

**Access:** Student only

**Description:** Generates a downloadable PNG QR code for the logged-in student. QR generation is allowed only when both Library and Accounting statuses are CLEARED.

**Possible Responses:**

- `200 OK` – QR code generated and downloaded.
- `403 Forbidden` – Student has not completed all required clearances.
- `404 Not Found` – Student profile does not exist.

### 9.2 Public QR Verification

**Endpoint:** `GET /qr/verify/<token>`

**Access:** Public

**Description:** Verifies a signed QR token and displays the student's clearance information through an HTML verification page.

The page displays the student's name, masked student ID, and office clearance statuses.

**Possible Responses:**

- `200 OK` – Verification page displayed.
- `401 Unauthorized` – Invalid or expired QR token.
- `404 Not Found` – Student record does not exist.

### 9.3 Staff QR Scanner Verification

**Endpoint:** `GET /qr/scan/<token>`

**Access:** E-Clearance Staff only

**Description:** Verifies a QR token and returns student information for authorized E-Clearance staff.

**Returned Information:**

- Full student ID
- Full name
- Program
- Year level
- Registrar status
- Clearance details

**Possible Responses:**

- `200 OK` – QR token verified successfully.
- `401 Unauthorized` – Invalid or expired QR token.
- `404 Not Found` – Student record does not exist.

### 9.4 Print Student QR Clearance Page

**Endpoint:** `GET /qr/print`

**Access:** Student only

**Description:** Displays a printable clearance page for the logged-in student. The QR code is displayed only when both Library and Accounting statuses are CLEARED.

If the student is not fully cleared, the page is still displayed without a QR code.

**Possible Responses:**

- `200 OK` – Printable page displayed.
- `404 Not Found` – Student profile does not exist.

### 9.5 Print Student Clearance Slip

**Endpoint:** `GET /clearance/<student_id>/print`

**Access:** Registrar Staff only

**Description:** Displays a printable clearance slip for a student. Printing is allowed only when both Library and Accounting statuses are CLEARED.

**Possible Responses:**

- `200 OK` – Clearance slip displayed.
- `404 Not Found` – Student does not exist.
- `409 Conflict` – Student has not completed all required clearances.

---

## 10. HTTP Status Codes

The API uses the following HTTP status codes:

| Status Code | Description |
|---|---|
| `200 OK` | Request completed successfully. |
| `302 Found` | Browser redirected to the login page for an unauthenticated request. |
| `400 Bad Request` | Request contains invalid or incomplete information. |
| `401 Unauthorized` | Authentication or QR token verification failed. |
| `403 Forbidden` | User does not have permission or is not eligible to perform the action. |
| `404 Not Found` | Requested student or record does not exist. |
| `409 Conflict` | Request conflicts with the current clearance status or existing data. |
| `502 Bad Gateway` | An external service request failed. |

---

## 11. Access Control Summary

| Endpoint | Student | Library Staff | Accounting Staff | Registrar Staff | E-Clearance Staff |
|---|---|---|---|---|---|
| `GET /health` | Public | Public | Public | Public | Public |
| `GET /holidays` | Public | Public | Public | Public | Public |
| `GET /me` | Yes | Yes | Yes | Yes | No |
| `GET /me/student-id` | Yes | No | No | No | No |
| `POST /me/change-username` | Yes | No | No | No | No |
| `POST /me/change-password` | Yes | No | No | No | No |
| `GET /students` | No | Yes | Yes | Yes | Yes |
| `GET /clearance` | Own records | Library records | Accounting records | Both offices | No |
| `POST /clearance/...` | No | Own office | Own office | No | No |
| `GET /library/student/.../details` | No | Yes | No | No | No |
| `POST /library/student/.../clear-imported` | No | Yes | No | No | No |
| `POST /library/student/.../status` | No | Yes | No | No | No |
| `GET /reports/students.csv` | No | No | No | Yes | No |
| `GET /reports/students.json` | No | No | No | Yes | No |
| `GET /deadlines/calculate` | Yes | Yes | Yes | Yes | No |
| `GET /qr/generate` | Yes | No | No | No | No |
| `GET /qr/verify/...` | Public | Public | Public | Public | Public |
| `GET /qr/scan/...` | No | No | No | No | Yes |
| `GET /qr/print` | Yes | No | No | No | No |
| `GET /clearance/.../print` | No | No | No | Yes | No |

---

## 12. Notes and Limitations

1. The DNSC e-Clearance Hub uses SQLite as its application database.
2. The API is developed using the Flask framework.
3. Access to protected endpoints depends on the user's authenticated role.
4. QR tokens are digitally signed and verified before student information is returned.
5. Public QR verification displays a masked student ID, while the authorized staff scanning endpoint provides full student information.
6. The deadline calculation depends on the availability of the external Nager.Date holiday service.
7. The Registrar API used during development is a mock service for testing and demonstration.
8. The API documentation describes the implemented routes and their current access restrictions.
