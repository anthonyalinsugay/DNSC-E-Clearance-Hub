# Data Mapping and Validation Specification

## DNSC e-Clearance Hub

## 1. Overview

This document describes how student and clearance information from the Registrar, Library, and Accounting sources is mapped, validated, and processed by the DNSC e-Clearance Hub.

The system uses the Registrar masterlist as the reference for validating student identities. Imported Library and Accounting records are matched against this masterlist before clearance records are processed.

---

## 2. Common Record Structure

The following fields represent the common data structure used by the Hub when handling student clearance records.

| Common Field | Type | Allowed Values / Validation |
|---|---|---|
| `student_id` | String | Must follow the `YYYY-NNNNN` format and exist in the Registrar masterlist. |
| `office` | String | `library` or `accounting`. |
| `status` | String | `CLEARED` or `HOLD`. Missing clearance records are displayed as `PENDING`. |
| `reason` | String / null | Maximum of 255 characters. Required by the staff interface when manually setting a status to `HOLD`. |
| `updated_at` | Date-time | Set by the Hub whenever the clearance record is updated. |

### Clearance Status Interpretation

| Status | Description |
|---|---|
| `CLEARED` | The office confirms that the student has no outstanding obligations. |
| `HOLD` | The office confirms that the student has an outstanding obligation. |
| `PENDING` | No office clearance record is available or verification is still pending. |

A missing clearance record is not automatically considered cleared. The Hub uses `PENDING` to represent an office record that has not yet been provided or verified.

---

## 3. Registrar JSON Adapter

The Registrar JSON adapter retrieves student information from the Registrar source API and maps it into the Hub's `Student` records.

### 3.1 Field Mapping

| Source Field | Common Destination | Mapping Rule | Reject / Skip Condition |
|---|---|---|---|
| `student_id` | `Student.student_id` | Validate the `YYYY-NNNNN` format. | Invalid ID is skipped. |
| `last_name`, `first_name`, `middle_initial` | `Student.full_name` | Combine as `Last, First M.` | Empty or invalid source values should be reviewed in the source API. |
| `program_name` / `program_code` | `Student.program` | Prefer the program name; use the program code if the name is unavailable. | Missing program should be reviewed. |
| `year_level` | `Student.year_level` | Convert the value to a string. | Missing value should be reviewed. |
| `email` | `Student.email` | Store the source email address. | Missing email is allowed. |
| `status` | `Student.registrar_status` | Store the source status. Default to `ENROLLED` when no status is provided. | Source status is not inferred by the Hub. |

### 3.2 Mapping Rules

1. The student ID must follow the required format.
2. The student ID serves as the reference identifier for student records.
3. Student names are combined into the Hub's full-name format.
4. The program name is preferred over the program code.
5. The year level is stored as a string.
6. The source Registrar status is retained rather than being inferred by the Hub.

---

## 4. Library XML Adapter

The Library XML adapter processes imported Library records and determines whether a student has outstanding Library obligations.

### 4.1 Field Mapping

| XML Field | Common Destination / Use | Mapping Rule | Reject Condition |
|---|---|---|---|
| `studentNo` | `student_id` | Trim whitespace, validate the ID, and match it against the Registrar masterlist. | Invalid ID or no masterlist match. |
| `unreturnedBooks` | `library.status` / reason | Must be an integer greater than or equal to zero. | Non-integer or negative value. |
| `unpaidFines` | `library.status` / reason | Must be a valid decimal greater than or equal to zero. | Invalid decimal or negative value. |
| `name`, `program` | Validation context | Values must not be blank. | Missing required value. |
| `lastBorrowed` | Validation context | If present, parse using `MM/DD/YYYY`. | Invalid date. |
| All child tags | Allow-list validation | Only approved XML tags are accepted. | Unexpected XML field. |

### 4.2 Mapping Rules

The Library clearance status is determined using the number of unreturned books and unpaid fines.

| Condition | Library Status |
|---|---|
| Unreturned books = 0 and unpaid fines = 0 | `CLEARED` |
| Unreturned books greater than 0 or unpaid fines greater than 0 | `HOLD` |

When the student has outstanding obligations, the Hub generates a reason containing both the unreturned book count and unpaid fine amount.

### 4.3 Validation Rules

1. The `studentNo` value must follow the required student ID format.
2. The student must exist in the Registrar masterlist.
3. The `unreturnedBooks` value must be a nonnegative integer.
4. The `unpaidFines` value must be a valid nonnegative decimal.
5. The `name` and `program` fields must not be blank.
6. If `lastBorrowed` is provided, it must follow the `MM/DD/YYYY` date format.
7. XML elements must follow the approved field allow-list.

---

## 5. Accounting CSV Adapter

The Accounting CSV adapter processes imported financial records and determines whether a student has an outstanding balance.

### 5.1 Approved CSV Header

The CSV file must contain the following approved headers:

```text
StudentNo,Name,Term,Assessed,Paid,Balance,LastPaymentDate
```

The approved header set must match exactly.

### 5.2 Field Mapping

| CSV Field | Common Destination / Use | Mapping Rule | Reject Condition |
|---|---|---|---|
| `StudentNo` | `student_id` | Trim whitespace, validate the ID, and match it against the Registrar masterlist. | Invalid ID or no masterlist match. |
| `Assessed` | Validation | Must be a valid nonnegative decimal. | Invalid or negative amount. |
| `Paid` | Validation | Must be a valid nonnegative decimal and must not exceed the assessed amount. | Invalid, negative, or greater than assessed. |
| `Balance` | `accounting.status` / reason | Must be a valid decimal equal to assessed minus paid. | Invalid, negative, or inconsistent balance. |
| `LastPaymentDate` | Validation context | If present, parse using `YYYY-MM-DD`. | Invalid date. |
| `Name`, `Term` | Source context | Retained in the source file and not used as the master student identity. | Approved header set must be exact. |

### 5.3 Mapping Rules

The Accounting clearance status is determined using the student's outstanding balance.

| Condition | Accounting Status |
|---|---|
| Balance = 0 | `CLEARED` |
| Balance greater than 0 | `HOLD` |

When the student has an outstanding balance, the Hub generates a reason containing the remaining balance.

### 5.4 Validation Rules

1. The `StudentNo` value must follow the required student ID format.
2. The student must exist in the Registrar masterlist.
3. The `Assessed` amount must be a valid nonnegative decimal.
4. The `Paid` amount must be a valid nonnegative decimal.
5. The `Paid` amount must not exceed the `Assessed` amount.
6. The `Balance` must equal `Assessed - Paid`.
7. The `Balance` must not be negative.
8. If `LastPaymentDate` is provided, it must follow the `YYYY-MM-DD` date format.
9. The CSV headers must match the approved header set exactly.

---

## 6. Rejection Handling

The Hub records rejected imported rows so that invalid or unmatched records can be reviewed.

### 6.1 Import Rejection Records

Each rejected row is recorded in the `import_rejects` table.

The rejection record contains:

| Field | Description |
|---|---|
| Source filename | Name of the imported file. |
| Row number | Row containing the rejected record. |
| Reason | Explanation of why the record was rejected. |

Common rejection reasons include:

- Invalid student ID format.
- Student ID not found in the Registrar masterlist.
- Invalid numeric values.
- Negative amounts or counts.
- Inconsistent Accounting balance.
- Invalid date values.
- Missing required fields.
- Unexpected XML fields.
- Invalid or unsupported CSV headers.

### 6.2 Manifest Validation and Replay Protection

The import process uses signed manifests to validate imported files.

The Hub also applies nonce replay protection to prevent the same manifest from being processed more than once.

A manifest is consumed only after its import completes. Reusing a previously consumed nonce is rejected.

### 6.3 Failed Import Handling

When an import fails validation or processing:

1. The failed file remains in the `drop_folder` for correction and reprocessing.
2. Rejected rows are recorded in the `import_rejects` table.
3. The rejection reason is retained for review.
4. The file can be corrected and submitted again through the import process.

---

## 7. Data Validation Summary

The following table summarizes the main validation requirements applied to imported records.

| Validation Area | Requirement |
|---|---|
| Student identification | Student ID must follow `YYYY-NNNNN`. |
| Registrar matching | Imported student must exist in the Registrar masterlist. |
| Student information | Required source fields must contain valid values. |
| Library book records | Unreturned book count must be a nonnegative integer. |
| Library fines | Unpaid fines must be a nonnegative decimal. |
| Accounting assessed amount | Must be a nonnegative decimal. |
| Accounting paid amount | Must be nonnegative and must not exceed assessed amount. |
| Accounting balance | Must equal assessed minus paid and must not be negative. |
| Date validation | Dates must follow the specified source format. |
| XML validation | Only approved XML fields are accepted. |
| CSV validation | Headers must match the approved header set. |
| Manifest validation | Signed manifest must pass validation. |
| Replay protection | A previously consumed nonce cannot be reused. |

---

## 8. Conclusion

The data mapping and validation process ensures that student information from the Registrar, Library, and Accounting sources follows a consistent structure before being used by the DNSC e-Clearance Hub.

The Registrar masterlist serves as the reference for student identity matching. Library and Accounting records are validated using their respective rules before clearance statuses are determined.

Through field validation, rejection logging, manifest verification, and nonce replay protection, the Hub helps maintain the consistency and reliability of imported clearance information.
