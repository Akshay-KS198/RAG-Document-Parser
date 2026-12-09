# Admissions Lifecycle Data Model

This document outlines the validated data model for the `admissions_lifecycle` catalog. Everything below was validated against live data—primary keys (PKs) were confirmed by uniqueness checks, and all 43 inferred foreign key (FK) relationships were verified with zero orphan keys.

---

## 1. Data Model Summary

### Silver Layer — Curated (23 Tables, Normalized)

#### Organizational Hierarchy (Strict FK Chain)

| Level | Table | Count |
| :--- | :--- | :--- |
| 1 | `university` | 1 |
| 2 | `campus` | 4 |
| 3 | `college` | 5 |
| 4 | `department` | 15 |
| 5 | `academic_program` | 15 |
| 6 | `program_specialization` | 38 |

#### People Entities

| Table | Count | Role |
| :--- | :--- | :--- |
| `applicant` | 10,000 | The core person entity |
| `applicant_guardian` | 12.5k | Hangs off `applicant` via `applicant_id` (1:N) |
| `applicant_academic_record` | 22.5k | Hangs off `applicant` via `applicant_id` (1:N) |
| `admissions_counselor` | 70 | Independent role entity |
| `reviewer` | 35 | Independent role entity |

#### Application Hub
* **`application` (15,000 rows):** The transactional hub, keyed on `application_id`, with FKs to `applicant` (N:1 — one applicant can submit multiple applications), `program_specialization`, `admission_intake`, and `admissions_counselor`.

#### Lifecycle & Event Tables
All tables below carry an FK to `application` via `application_id`:

| Table | Count | Relationship | Notes |
| :--- | :--- | :--- | :--- |
| `application_status_history` | 72.3k | 1:N | ~4.8 status changes per application |
| `payment_transaction` | 18.2k | 1:N | |
| `document_submission` | 113.6k | 1:N | Pairs 1:1 with `document_verification` |
| `communication_activity` | 100k | 1:N | |
| `admission_decision` | 7.5k | 1:1 with `application` | |
| `seat_allocation` | 4.5k | 1:1 with `application` | |
| `counselling_round` | 4.5k | 1:1 with `application` | |
| `enrollment` | 3k | 1:1 with `application` | The final funnel stage |

---

### Gold Layer — Analytics (14 Tables, Star Schema)

A classic star schema centered around `fact_application` (15,000 rows), which carries FKs to all seven dimensions:

| Type | Table | Notes |
| :--- | :--- | :--- |
| **Dimension** | `dim_applicant` | |
| **Dimension** | `dim_campus` | |
| **Dimension** | `dim_counselor` | |
| **Dimension** | `dim_intake` | |
| **Dimension** | `dim_program` | |
| **Dimension** | `dim_reviewer` | |
| **Dimension** | `dim_specialization` | Itself FKs to `dim_program` |
| **Fact** | `fact_application_status` | N:1 to `application` |
| **Fact** | `fact_communication` | N:1 to `application` |
| **Fact** | `fact_payment` | N:1 to `application` |
| **Fact** | `fact_review` | N:1 to `application` |
| **Fact** | `fact_seat_allocation` | N:1 to `application` |
| **Fact** | `fact_enrollment` | 1:1 |

**Funnel Lineage in Gold:**
`application` → `status` / `payment` / `review` / `seat-allocation` events → `enrollment`

---

### Views (39, in Analytics)

| Topic | Details |
| :--- | :--- |
| **360 Views** | `vw_admission_360` is the widest (joins all 7 dims + 5 facts, one row per application); `vw_applicant_360` is applicant-centric; `vw_genie_admissions` is built on top of `vw_admission_360` — one row per application, with `application_id` count and `enrolled_flag` sum as the verified application/enrollment measures. |
| **Theme Groups** | Funnel/stage analysis (from `fact_application_status`), program & specialization demand/conversion, counselor performance, reviewer productivity, revenue/payments, geography (city/state from `dim_applicant`), and single-row aggregates like `vw_executive_kpis`. |
| **Layering Quirk Worth Knowing** | 5 views (`vw_monthly_trend`, `vw_program_performance`, `vw_intake_trend`, `vw_revenue_waterfall`, `vw_admissions_funnel`) query the curated (Silver) tables directly rather than the Gold facts — a minor inconsistency if you ever refactor Silver. |

> **⚠️ Analytical Caution:** The `application` → `applicant` relationship is many-to-one (15k applications from 10k applicants), so application-level counts must never be read as distinct-person counts.

---

## 2. Relationship Matrix

Below is the complete relationship matrix, derived from the validated model (all joins verified with zero orphan keys against live data). There are no M:M relationships in either layer—every edge is `1:1` or `1:M`, and the star/hub design eliminates the need for bridge tables.

### Silver Layer — Curated (Normalized)

| Parent Table | Child Table | Join Columns | Cardinality | Business Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `university` | `campus` | `university_id` | 1:M | The university operates multiple campuses |
| `university` | `college` | `university_id` | 1:M | Colleges belong to the university |
| `campus` | `college` | `campus_id` | 1:M | Each college is housed at a campus |
| `college` | `department` | `college_id` | 1:M | Academic departments within each college |
| `department` | `academic_program` | `department_id` | 1:M | Programs offered by each department |
| `academic_program` | `program_specialization` | `program_id` | 1:M | Specializations available under each program |
| `campus` | `admission_intake` | `campus_id` | 1:M | Admission cycles/intakes defined per campus |
| `applicant` | `applicant_academic_record` | `applicant_id` | 1:M | Applicant's prior academic history (multiple records per applicant) |
| `applicant` | `applicant_guardian` | `applicant_id` | 1:M | Guardian contacts of each applicant |
| `applicant` | `application` | `applicant_id` | 1:M | An applicant may submit multiple applications |
| `program_specialization` | `application` | `specialization_id` | 1:M | Which specialization each application targets |
| `admission_intake` | `application` | `intake_id` | 1:M | Which intake cycle the application belongs to |
| `admissions_counselor` | `application` | `counselor_id` | 1:M | Counselor assigned to guide each application |
| `application` | `application_status_history` | `application_id` | 1:M | Full stage-progression audit trail of each application |
| `application` | `application_review` | `application_id` | 1:1 | Each reviewed application gets exactly one review entry |
| `reviewer` | `application_review` | `reviewer_id` | 1:M | Reviewer's caseload of assigned applications |
| `application` | `admission_decision` | `application_id` | 1:1 | One admission decision per shortlisted application |
| `applicant` | `communication_activity` | `applicant_id` | 1:M | Communications sent to the applicant |
| `application` | `communication_activity` | `application_id` | 1:M | Communications tied to a specific application |
| `admissions_counselor` | `communication_activity` | `counselor_id` | 1:M | Communications sent by each counselor |
| `application` | `document_submission` | `application_id` | 1:M | Multiple documents submitted per application (~7.6 each) |
| `document_submission` | `document_verification` | `document_submission_id` | 1:1 | Each submitted document is verified exactly once |
| `application` | `payment_transaction` | `application_id` | 1:M | Application fee and/or admission fee payments per application |
| `application` | `seat_allocation` | `application_id` | 1:1 | A seat is allocated to at most one application |
| `program_specialization` | `seat_allocation` | `specialization_id` | 1:M | Seats allocated within each specialization's capacity |
| `application` | `counselling_round` | `application_id` | 1:1 | One counselling-round entry per allocated application |
| `application` | `enrollment` | `application_id` | 1:1 | Final funnel stage: one enrollment per application |

### Gold Layer — Analytics (Star Schema)

| Parent Table | Child Table | Join Columns | Cardinality | Business Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `dim_program` | `dim_specialization` | `program_id` | 1:M | Specializations offered under each program |
| `dim_applicant` | `fact_application` | `applicant_id` | 1:M | Applications submitted per applicant |
| `dim_specialization` | `fact_application` | `specialization_id` | 1:M | Application demand per specialization |
| `dim_intake` | `fact_application` | `intake_id` | 1:M | Applications per admission cycle |
| `dim_counselor` | `fact_application` | `counselor_id` | 1:M | Counselor's application portfolio |
| `fact_application` | `fact_application_status` | `application_id` | 1:M | Stage-progression events per application |
| `fact_application` | `fact_communication` | `application_id` | 1:M | Communications per application |
| `dim_counselor` | `fact_communication` | `counselor_id` | 1:M | Counselor's communication volume |
| `fact_application` | `fact_payment` | `application_id` | 1:M | Payment records per application |
| `fact_application` | `fact_review` | `application_id` | 1:1 | One review outcome per reviewed application |
| `dim_reviewer` | `fact_review` | `reviewer_id` | 1:M | Applications handled per reviewer |
| `fact_application` | `fact_seat_allocation` | `application_id` | 1:1 | One seat allocation per successful application |
| `dim_specialization` | `fact_seat_allocation` | `specialization_id` | 1:M | Capacity utilization per specialization |
| `fact_application` | `fact_enrollment` | `application_id` | 1:1 | Terminal outcome: one enrollment per application |

### Key Modeling Takeaways
* `application` / `fact_application` is the hub of both layers — every lifecycle event (status, payment, review, documents, seat, decision, enrollment) joins back to it via `application_id`.
* The only `N:1` person relationships are `applicant` → `application` and the counselor/reviewer assignments; everything else is either `1:1` outcome tables or `1:M` event history.
* `vw_genie_admissions`, `vw_admission_360`, and `vw_applicant_360` inherit this same spine — always join them on `application_id`, and aggregate distinct `applicant_id` if you need person-level counts.

---

## 3. Entity-Relationship Diagram (ERD)

```mermaid
erDiagram
    %% ==================== SILVER LAYER (curated) ====================
    university {
        string university_id PK
        string university_code
    }
    campus {
        string campus_id PK
        string university_id FK
    }
    college {
        string college_id PK
        string university_id FK
        string campus_id FK
    }
    department {
        string department_id PK
        string college_id FK
    }
    academic_program {
        string program_id PK
        string department_id FK
    }
    program_specialization {
        string specialization_id PK
        string program_id FK
    }
    admission_intake {
        string intake_id PK
        string campus_id FK
    }
    applicant {
        string applicant_id PK
    }
    applicant_academic_record {
        string academic_record_id PK
        string applicant_id FK
    }
    applicant_guardian {
        string guardian_id PK
        string applicant_id FK
    }
    admissions_counselor {
        string counselor_id PK
    }
    reviewer {
        string reviewer_id PK
    }
    application {
        string application_id PK
        string applicant_id FK
        string specialization_id FK
        string intake_id FK
        string counselor_id FK
    }
    application_status_history {
        string status_history_id PK
        string application_id FK
    }
    application_review {
        string review_id PK
        string application_id FK
        string reviewer_id FK
    }
    admission_decision {
        string decision_id PK
        string application_id FK
    }
    communication_activity {
        string communication_id PK
        string applicant_id FK
        string application_id FK
        string counselor_id FK
    }
    document_submission {
        string document_submission_id PK
        string application_id FK
    }
    document_verification {
        string verification_id PK
        string document_submission_id FK
    }
    payment_transaction {
        string payment_id PK
        string application_id FK
    }
    seat_allocation {
        string seat_allocation_id PK
        string application_id FK
        string specialization_id FK
    }
    counselling_round {
        string counselling_round_id PK
        string application_id FK
        string specialization_id FK
    }
    enrollment {
        string enrollment_id PK
        string application_id FK
    }

    university ||--o{ campus : operates
    university ||--o{ college : charters
    campus ||--o{ college : houses
    college ||--o{ department : contains
    department ||--o{ academic_program : offers
    academic_program ||--o{ program_specialization : includes
    campus ||--o{ admission_intake : defines
    applicant ||--o{ applicant_academic_record : has
    applicant ||--o{ applicant_guardian : has
    applicant ||--o{ application : submits
    program_specialization ||--o{ application : receives
    admission_intake ||--o{ application : groups
    admissions_counselor ||--o{ application : guides
    application ||--o{ application_status_history : progresses
    application ||--o| application_review : reviewed_in
    reviewer ||--o{ application_review : assesses
    application ||--o| admission_decision : decided_in
    applicant ||--o{ communication_activity : contacted_via
    application ||--o{ communication_activity : tracked_in
    admissions_counselor ||--o{ communication_activity : sends
    application ||--o{ document_submission : requires
    document_submission ||--o| document_verification : verified_by
    application ||--o{ payment_transaction : paid_via
    application ||--o| seat_allocation : allocated
    program_specialization ||--o{ seat_allocation : reserves
    program_specialization ||--o{ counselling_round : seats_in
    application ||--o| counselling_round : counselled_in
    application ||--o| enrollment : enrolls

    %% ==================== GOLD LAYER (analytics) ====================
    dim_program {
        string program_id PK
    }
    dim_campus {
        string campus_id PK
    }
    dim_applicant {
        string applicant_id PK
    }
    dim_counselor {
        string counselor_id PK
    }
    dim_reviewer {
        string reviewer_id PK
    }
    dim_intake {
        string intake_id PK
    }
    dim_specialization {
        string specialization_id PK
        string program_id FK
    }
    fact_application {
        string application_id PK
        string applicant_id FK
        string specialization_id FK
        string intake_id FK
        string counselor_id FK
    }
    fact_application_status {
        string status_history_id PK
        string application_id FK
    }
    fact_communication {
        string communication_id PK
        string application_id FK
        string counselor_id FK
    }
    fact_payment {
        string payment_id PK
        string application_id FK
    }
    fact_review {
        string review_id PK
        string application_id FK
        string reviewer_id FK
    }
    fact_seat_allocation {
        string seat_allocation_id PK
        string application_id FK
        string specialization_id FK
    }
    fact_enrollment {
        string enrollment_id PK
        string application_id FK
    }

    dim_program ||--o{ dim_specialization : includes
    dim_applicant ||--o{ fact_application : submits
    dim_specialization ||--o{ fact_application : receives
    dim_intake ||--o{ fact_application : groups
    dim_counselor ||--o{ fact_application : guides
    fact_application ||--o{ fact_application_status : progresses
    fact_application ||--o{ fact_communication : exchanges
    dim_counselor ||--o{ fact_communication : sends
    fact_application ||--o{ fact_payment : collects
    fact_application ||--o| fact_review : reviewed_in
    dim_reviewer ||--o{ fact_review : assesses
    fact_application ||--o| fact_seat_allocation : allocated
    dim_specialization ||--o{ fact_seat_allocation : reserves
    fact_application ||--o| fact_enrollment : yields
```

### Notes on the Diagram
* Each entity shows only its PK/FK columns to keep the relationship structure readable; all 43 edges were referentially validated against live data in the earlier scan.
* The funnel's terminal `1:1` outcomes (`admission_decision`, `seat_allocation`, `counselling_round`, `enrollment`, and their Gold counterparts) are drawn as optional (`o|`) children because they exist only for applications that reached those stages.
* The Silver hub `application` and Gold hub `fact_application` mirror each other structurally, making the layer-to-layer lineage easy to trace.

---

## 4. Likely Bronze Layer Design

> **Grounding Note:** The `admissions_lifecycle` catalog currently has no Bronze schema (data is notebook-generated straight into curated). This is a recommended design inferred from the 23 Silver tables' actual structure across all 239 Silver columns.

### Standard Bronze Audit Envelope
Add these required audit fields to every raw table (only deviations are noted in the matrix below):

| Scope | Audit Fields |
| :--- | :--- |
| **Standard** | `_ingested_at` (load time) · `_source_system` · `_source_file` (path/topic/partition) · `_batch_id` (ingestion run) · `_record_hash` (SHA-256 over business fields, for change detection/dedup) |
| **CDC Feeds Add** | `_cdc_operation` (I/U/D), `_source_committed_at` |
| **Snapshot Feeds Add** | `_snapshot_date` |

### Bronze → Silver Design Matrix

| Silver Table | Bronze Table | Raw Source Fields | Audit Fields | Ingestion Pattern | Bronze → Silver Mapping |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `university` | `raw_university` | Silver cols minus created/updated_timestamp (`id`, `codes`, `name`, `type`, `accreditation`, `website_url`, `active_flag`) | Standard + `_snapshot_date` | Full snapshot (1 row — daily diff) | Latest snapshot per `university_id`; cast `active_flag` to boolean; overwrite Silver |
| `campus` | `raw_campus` | All business cols (`id`, `university_id`, `code`, `name`, `city`, `state`, `country`, `active_flag`) | Standard + `_snapshot_date` | Full snapshot | Latest per `campus_id`; FK check to `university` (orphan quarantine) |
| `college` | `raw_college` | All business cols incl. both parent FKs | Standard + `_snapshot_date` | Full snapshot | Latest per `college_id`; dual FK check (`university`, `campus`) |
| `department` | `raw_department` | All business cols (incl. `college_id`, `head`) | Standard + `_snapshot_date` | Full snapshot | Latest per `department_id`; FK check to `college` |
| `academic_program` | `raw_academic_program` | All business cols (`degree_level`, `duration_years`, `seat_capacity`, `entrance_exam_required`…) | Standard + `_snapshot_date` | Full snapshot | Latest per `program_id`; INT casts for duration/seats |
| `program_specialization` | `raw_program_specialization` | All business cols (`codes`, `capacity`, `active_flag`) | Standard + `_snapshot_date` | Full snapshot | Latest per `specialization_id`; FK to `academic_program` |
| `admission_intake` | `raw_admission_intake` | All business cols (`academic_year`, all 3 dates, `active_flag`) | Standard + `_snapshot_date` | Full snapshot | Latest per `intake_id`; DATE casts |
| `admissions_counselor` | `raw_counselor` | All business cols (`status`, `region_assigned`, `hire_date` change over time) | Standard + `_cdc_operation` | CDC merge | Apply I/U/D in commit order; `counselor_id` = merge key |
| `reviewer` | `raw_reviewer` | All business cols (`reviewer_type`, `active_flag`) | Standard + `_snapshot_date` | Full snapshot | Latest per `reviewer_id` |
| `applicant` | `raw_applicant` | Silver cols minus audit, with `aadhaar_number` (raw, unmasked) instead of `aadhaar_masked` | Standard + `_cdc_operation` | CDC merge | Merge on `applicant_id`; mask `aadhaar` → `aadhaar_masked` (PII stays raw only in Bronze); validate email/mobile |
| `applicant_guardian` | `raw_applicant_guardian` | All business cols (`relationship`, `income`, `primary_contact_flag`) | Standard + `_cdc_operation` | CDC merge | Merge on `guardian_id`; DECIMAL cast on income; FK check |
| `applicant_academic_record` | `raw_applicant_academic_record` | All business cols (`qualification`, `scores`, `entrance_exam` fields) | Standard + `_cdc_operation` | CDC merge | Merge on `academic_record_id`; DECIMAL/INT casts on scores |
| `application` | `raw_application` | All business cols incl. `current_status` (mutates), `channel`, `exam`/`rank` | Standard + `_cdc_operation` | CDC merge | Merge on `application_id`; status transitions applied in order; 4 FK integrity checks (`applicant`, `specialization`, `intake`, `counselor`) |
| `application_status_history` | `raw_application_status_event` | Silver cols minus `duration_days` and `created_timestamp` (`status_name`, `sequence`, entered/exited timestamps, `outcome`, `remarks`) | Standard | Append-only stream | Insert-only (Silver has `created_timestamp` only — no `updated_timestamp` — confirming immutable events); derive `duration_days = datediff(exited, entered)` |
| `application_review` | `raw_application_review` | All business cols (`scores`, `recommendation`, start/end dates, `comments`) | Standard + `_cdc_operation` | CDC merge | Merge on `review_id` (`review_end_date` arrives on completion); FK checks to `application`, `reviewer` |
| `admission_decision` | `raw_admission_decision` | All business cols (`decision_status`, `date`, `reason`, `valid_until`) | Standard + `_cdc_operation` | CDC merge | Merge on `decision_id`; `valid_until` drives offer expiry |
| `communication_activity` | `raw_communication_activity` | All business cols (`type`, `direction`, `subject`, `status`, `timestamp`, `notes`) | Standard | Append-only stream (highest volume — 100k) | Insert-only; TIMESTAMP cast; FK checks to `applicant`/`application`/`counselor` |
| `document_submission` | `raw_document_submission` | All business cols (`type`, `name`, `file_reference`, `submitted_date`, `submission_status`) | Standard + `_cdc_operation` | CDC merge | Merge on `document_submission_id` (status: pending→submitted); FK to `application` |
| `document_verification` | `raw_document_verification` | All business cols (`status`, `verified_by`, `date`, `comments`) | Standard | Append-only stream | Insert-only verification event; 1:1 link to `document_submission_id` |
| `payment_transaction` | `raw_payment_transaction` | All business cols (`type`, `reference`, `amount`, `method`, `status`, `gateway`, `payment_date`) | Standard + `_cdc_operation` | CDC merge | Merge on `payment_id` (status updates via gateway callbacks); dedup on `transaction_reference`; DECIMAL on amount |
| `seat_allocation` | `raw_seat_allocation` | All business cols (`allocation_date`, `seat_status`, `expiry_date`, `accepted_date`) | Standard + `_cdc_operation` | CDC merge | Merge on `seat_allocation_id` (status: allocated→accepted/expired; `accepted_date` arrives later); FK checks |
| `counselling_round` | `raw_counselling_round` | All business cols (`round_number`, `rank`, `allotted_specialization`, `status`, `allotment_date`) | Standard + `_cdc_operation` | CDC merge | Merge on `counselling_round_id`; FK checks to `application`, `specialization` |
| `enrollment` | `raw_enrollment` | All business cols (`enrollment_number`, `enrollment_date`, `status`, `student_identifier`) | Standard + `_cdc_operation` | CDC merge | Merge on `enrollment_id` (status: active→withdrawn); final-stage FK check to `application` |

### Common Silver-Side Transformations
Inferred from the current Silver structure for the Bronze → Silver pipeline:

| Area | Details |
| :--- | :--- |
| **Dedup / Change Resolution** | For CDC tables, apply operations ordered by `_source_committed_at`; for snapshots, latest `_snapshot_date` wins; `_record_hash` lets the pipeline skip unchanged rows. |
| **PII Handling** | Silver's `aadhaar_masked` proves a masking step exists; Bronze would hold raw `aadhaar_number`, so Bronze tables need restricted ACLs and the mask must be applied in flight. |
| **Derived Fields** | `duration_days` (status history), `aadhaar_masked`, and the `created_timestamp`/`updated_timestamp` pair on every Silver table is pipeline-written lineage, not source data (all 43 FK relationships currently validate with zero orphans, so Silver already enforces — or at least receives — clean references). |

> **Streaming Note:** The three append-only streams (`raw_application_status_event`, `raw_communication_activity`, `raw_document_verification`) are the Auto Loader / streaming candidates; the rest are batch CDC or snapshot feeds.
