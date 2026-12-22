# Business Requirements Document (BRD)
## Enterprise AI Capabilities Suite for SocietySync
**Document Version:** 1.0.0  
**Status:** Approved for Implementation  
**Product:** SocietySync Multi-Tenant Gated Community Management Platform  
**Target Audience:** Engineering, Product Management, RWA Committees, Security & Operations  

---

## 1. Executive Summary & Strategic Objectives

Modern gated community and residential cooperative housing society (RWA/CHS) operations face significant friction:
- **Support & Query Load:** Society management committees are inundated with repetitive resident inquiries regarding maintenance dues, clubhouse guidelines, parking bylaws, and service ticket updates.
- **Payment Verification Bottlenecks & Fraud Risks:** Up to 70% of maintenance payments in residential societies are completed via off-gateway channels (Google Pay, PhonePe, Paytm, IMPS, NEFT, Cheques, and Cash). Treasurers manually inspect transaction screenshots, opening vulnerabilities to recycled UTRs, manipulated receipt screenshots, and billing reconciliation delays.
- **Linguistic Inclusivity:** Communities house residents from diverse linguistic backgrounds across India. Important circulars regarding emergency water shutdowns, elevator repairs, or AGMs published solely in English suffer from low comprehension and poor compliance.

To address these core pain points, this document outlines the end-to-end business requirements, technical architectures, role-based security boundaries, workflows, and edge case treatments for **Three Enterprise AI Capabilities**:
1. **Multi-Tenant RAG & Safe SQL-to-Text Conversational Assistant** (Resident Self-Service & Admin Analytics)
2. **Smart UTR & Payment Screenshot Anti-Fraud Verification Engine** (Computer Vision OCR, UTR Deduplication, and 1-Click Reconciliation)
3. **Multi-Language AI Notice Drafter & Omnichannel Broadcast Engine** (Generative Circular Drafting & Multi-Lingual Translation)

---

## 2. Business Value, Goals & Success Metrics

| Strategic Goal | Target KPI | Baseline (Current) | Target with AI Suite |
| :--- | :--- | :--- | :--- |
| **Payment Reconciliation Speed** | Time to verify offline UPI/NEFT proofs | 24 - 48 hours | **< 30 seconds** (instant OCR auto-fill & 1-click admin approval) |
| **Fraud Prevention** | Zero duplicate or forged UTR submissions | ~3-5% undetected duplicate or erroneous claims | **100% duplicate UTR detection** with cryptographic uniqueness checks |
| **Support Overhead Reduction** | Routine resident query deflection | 100% manual answering via WhatsApp/phone | **> 75% automated deflection** via RAG Bylaws & safe SQL queries |
| **Circular Compliance & Reach** | Resident read & acknowledgment rate | ~40% (monolingual English notices) | **> 85% engagement** across 8 Indian languages |
| **Data Privacy & Multi-Tenancy** | Tenant data leakage incidents | Zero tolerance | **Zero cross-tenant leakage** with hard parameterized scoping |

---

## 3. User Personas & Role-Based Scopes (RBAC)

```mermaid
flowchart TD
    subgraph Users["SocietySync User Personas"]
        SA["Society Admin / Treasurer / Secretary"]
        NR["Normal Resident (Owner / Tenant)"]
        SO["Security & Facility Staff"]
    end

    subgraph Boundaries["Role-Scoped AI Access Layer"]
        AD_AI["Admin AI Scope: Society Aggregates, Collection KPIs, Defaulters, Bylaws, Circular Drafting"]
        RES_AI["Resident AI Scope: Personal Flat Dues, Unit Invoices, Personal Tickets, Unit Gate Logs, Bylaws"]
    end

    SA --> AD_AI
    NR --> RES_AI
    SO --> RES_AI
```

### 3.1. Society Admin / Treasurer / Secretary
- **Authority:** Full society-level administrative oversight.
- **AI Capabilities:**
  - Natural language querying of aggregate financials (collection totals, pending dues, defaulter summaries).
  - Cross-department operations queries (open complaints by category, vendor SLA breaches, visitor counts).
  - 1-click AI anti-fraud verification of resident payment receipts.
  - Generative circular/notice drafting with single-prompt multi-language broadcasts.

### 3.2. Normal Resident (Flat Owner / Tenant)
- **Authority:** Strictly restricted to their allocated unit(s) and public community information.
- **AI Capabilities:**
  - Natural language querying of personal bills, pending dues, payment history, and downloadable receipts.
  - Status inquiries on personal complaints and service tickets.
  - Community rules and bylaws exploration (clubhouse hours, pet guidelines, renovation permissions).
  - Instant screenshot upload for offline payment proofs with automated OCR extraction.
  - Multi-language toggle to read society announcements in their preferred regional language.

---

## 4. Feature 1: Multi-Tenant RAG & Safe SQL-to-Text Conversational Assistant

### 4.1. Business Problem
Residents constantly message society committee members with routine questions ("What is my maintenance due this month?", "Can I use the clubhouse after 9 PM?", "Is moving furniture allowed on Sunday?"). Conversely, committee members must navigate multiple complex dashboards to get high-level operational counts ("How much maintenance is pending for Tower B?", "How many high-priority plumbing tickets are open?").

### 4.2. Solution Architecture
A unified conversational assistant—**SocietySync AI Assistant**—integrated as a responsive drawer in both Resident and Admin dashboards, featuring a dual-engine architecture:
1. **Unstructured Knowledge Engine (RAG):** Answers bylaws, policies, code of conduct, and amenity queries with exact citations.
2. **Structured Query Engine (Safe SQL-to-Text):** Translates natural language questions into secure, tenant-isolated, parameterized queries against transactional tables.

```mermaid
sequenceDiagram
    autonumber
    actor User as Resident / Admin
    participant UI as AI Chat Drawer UI
    participant Gateway as AI API Gateway (/ai/chat)
    participant RBAC as Tenant & RBAC Guard
    participant Classifier as Intent Classifier & Query Router
    participant RAG as Bylaws & Notices Vector Retriever
    participant SQL as Safe Parameterized SQL Engine
    participant DB as PostgreSQL DB
    participant LLM as LLM Synthesis (Gemini / OpenAI / Fallback)

    User->>UI: "What are my pending dues and when is late fee applied?"
    UI->>Gateway: POST /societies/{society_id}/ai/chat (JWT, prompt, history)
    Gateway->>RBAC: Validate Society ID & Extract Role, User ID, Unit ID
    RBAC->>Classifier: Route Intent (Hybrid: Financial + Bylaws)
    par Structured Data Query
        Classifier->>SQL: Build Parameterized Query (Filter: unit_id & society_id)
        SQL->>DB: SELECT amount, due_date, status FROM invoices WHERE ...
        DB-->>SQL: Invoices data
    and Unstructured Bylaws RAG
        Classifier->>RAG: Semantic search on "late fee rules"
        RAG-->>Classifier: Top Bylaws chunks (Section 4.1: Late Penalties)
    end
    Classifier->>LLM: Synthesize Natural Language Response with Citations
    LLM-->>Gateway: Markdown Reply + Source Citations + Action Chips
    Gateway-->>UI: Render Streamed Message with interactive buttons
```

### 4.3. Knowledge Base (RAG) Specifications
The RAG pipeline indexes community documents and dynamic notices:
- **Standard Cooperative Housing Society Bylaws:**
  - **Amenities & Clubhouse:** Operating hours (6 AM - 10 PM), booking fees, guest limits, deposit refund timelines.
  - **Quiet Hours & Noise Policy:** Quiet hours enforcement (10 PM - 7 AM), terrace party guidelines, sound decibel limits.
  - **Parking & EV Infrastructure:** Allocation policies (1 covered slot/flat), visitor parking 4-hour caps, EV charging socket safety protocols.
  - **Renovation & Interior NOC:** Work windows (Monday - Saturday 9 AM - 6 PM; strictly no Sunday drilling), debris disposal deposit rules.
  - **Pet Policies:** Leash mandates in elevators, designated walking areas, waste disposal bylaws.
  - **Move-In / Move-Out:** Society clearance certificates, elevator protective padding requirements, security deposits.
- **Dynamic Society Announcements:**
  - Active society circulars, festival schedules, and water/power maintenance schedules are dynamically chunked and included in the retriever context.
- **Source Citation Transparency:** Every answer generated from the knowledge base must append an explicit citation badge (e.g., `Source: Society Bylaws - Section 6.2 (Interior Renovation Guidelines)`).

### 4.4. Safe SQL-to-Text Execution (Strict Security Boundaries)
To eliminate any possibility of SQL injection or cross-tenant data leakage:
1. **Parameterized Execution Only:** Direct raw SQL execution generated from LLMs is strictly forbidden. The engine maps recognized intents to pre-compiled SQLAlchemy parameterized domain queries.
2. **Mandatory Tenant & Unit Scoping:**
   - Every query automatically injects `society_id == current_user_society_id`.
   - For **Residents**: Mandatory injection of `unit_id == current_user_unit_id` or `created_by_user_id == current_user_id`. Residents can never query other flats or unaggregated society accounts.
   - For **Admins**: Queries support society-wide aggregation (e.g., `SUM(amount)`, `COUNT(tickets)`), but access to other tenant societies is cryptographically prevented.
3. **Read-Only Enforced:** The conversational agent can only execute `SELECT` queries. Any mutating actions (e.g., "pay my bill", "create a ticket") are returned as interactive action buttons that open the verified operational modal.

### 4.5. Intent Categorization & Sample Queries

| Role | Sample User Query | Engine Used | Data Scope / Boundary | Generated UI Response |
| :--- | :--- | :--- | :--- | :--- |
| **Resident** | "How much do I owe for October?" | SQL Engine | `invoices` for `current_user_unit_id` | "Your October 2026 invoice of ₹3,500 is pending with due date Oct 25. [Pay Now Button]" |
| **Resident** | "What is the status of my plumbing ticket?" | SQL Engine | `complaint_tickets` where `created_by = user_id` | "Ticket #TKT-2026-CDC07B is currently **IN PROGRESS**, assigned to plumber Ramesh. [View Ticket]" |
| **Resident** | "Can I book the clubhouse for a birthday party?" | RAG Engine | `bylaws_kb.json` (Clubhouse rules) | "Yes, clubhouse bookings are allowed for residents with a refundable deposit of ₹2,000. Operating hours: 10 AM - 10 PM. [Apply for Booking]" |
| **Admin** | "Give me this month's collection summary." | SQL Engine | Aggregate `payments` & `invoices` for `society_id` | "Total Invoiced: ₹1,05,000 across 30 flats. Collected: ₹78,500 (74.7%). Pending: ₹26,500. Pending offline approvals: 3." |
| **Admin** | "How many open SLA breached complaints exist?" | SQL Engine | `complaint_tickets` for `society_id` | "There are 2 open complaints with SLA breaches in Tower A electrical services. [Review Tickets]" |

---

## 5. Feature 2: Smart UTR & Payment Screenshot Anti-Fraud Verification (Computer Vision OCR)

### 5.1. Business Problem
In Indian gated communities, residents frequently pay maintenance dues via UPI apps (Google Pay, PhonePe, Paytm, BHIM) or direct bank transfers (IMPS/NEFT) and submit a transaction reference number or screenshot.
This leads to severe operational vulnerabilities:
1. **Recycled UTR Fraud:** Residents mistakenly or intentionally re-submit a previous month's UTR or another flat's UTR.
2. **Amount Mismatch:** Invoices for ₹3,850 (including late fees) paid with ₹3,500 without committee noticing the discrepancy.
3. **Manual Verification Drag:** Society treasurers spend hours manually cross-referencing bank statements against submitted screenshots.

### 5.2. Solution Architecture
An automated multi-modal Anti-Fraud OCR Verification Pipeline that verifies payment proofs at submission time for residents and provides 1-click verified approvals for administrators.

```mermaid
flowchart TD
    A["Resident uploads Payment Screenshot (PNG/JPG/Base64)"] --> B["AI OCR & Computer Vision Pipeline"]
    B --> C["Extract Metadata: UTR, Amount, App, Date, Payee"]
    
    subgraph AntiFraud["4-Tier Anti-Fraud Verification Engine"]
        D{"Tier 1: UTR Uniqueness Check"}
        E{"Tier 2: Amount Reconciliation"}
        F{"Tier 3: Payee & App Validation"}
        G{"Tier 4: Visual Artifact & Confidence Check"}
    end

    C --> D
    D -- "Duplicate Found in DB" --> H["Status: DUPLICATE_FLAGGED (Red Alert)"]
    D -- "Unique UTR" --> E
    E -- "Amount != Invoice Due" --> I["Status: AMOUNT_MISMATCH (Amber Alert)"]
    E -- "Amount Matches" --> F
    F --> G
    G -- "Confidence >= 90%" --> J["Status: AI_VERIFIED (Green Badge)"]
    G -- "Confidence < 90%" --> K["Status: MANUAL_REVIEW (Amber Badge)"]

    H --> L["Admin Approval Queue with Detailed Fraud Warnings"]
    I --> L
    J --> M["Admin 1-Click Fast Approval Enabled"]
    K --> L

    M --> N["Auto-Update Invoice to PAID & Issue Official PDF Receipt"]
```

### 5.3. Computer Vision & OCR Extraction Specifications
The OCR engine ingests receipt images (base64 data URI or binary upload) and parses:
1. **UTR / Transaction Reference Number:**
   - 12-digit numeric UPI reference numbers (e.g., `428912345678`).
   - Alphanumeric IMPS / NEFT / RTGS reference numbers (e.g., `HDFCR5202610120192`).
   - Wallet transaction IDs (Paytm Txn ID, PhonePe Order ID).
2. **Transaction Amount:**
   - Detects currency symbols (`₹`, `INR`, `Rs.`) and extracts the exact numeric transaction value.
3. **Transaction Date & Time:**
   - Parses timestamp and validates that payment was executed within the acceptable billing cycle window.
4. **Beneficiary / Payee VPA:**
   - Matches payee VPA against the society's registered bank VPA (e.g., `shashikantapt@icici`).
5. **Originating Application Recognition:**
   - Identifies source app UI markers: Google Pay, PhonePe, Paytm, BHIM, Cred, Amazon Pay, or Mobile Banking portals.

### 5.4. 4-Tier Anti-Fraud Engine Rules

| Verification Tier | Rule Description | System Action on Failure | System Action on Pass |
| :--- | :--- | :--- | :--- |
| **Tier 1: UTR Uniqueness** | Verifies `transaction_reference` does not already exist in `payments` table across any invoice or unit. | **Flag: DUPLICATE_FLAGGED**<br>Red badge: "Duplicate UTR detected. Previously submitted for Unit 201 on Sep 14." | Passes to Tier 2. |
| **Tier 2: Amount Match** | Compares `detected_amount` with `invoice.amount + penalty_amount`. | **Flag: AMOUNT_MISMATCH**<br>Amber badge: "Paid ₹3,000 does not match invoice total ₹3,500." | Passes to Tier 3. |
| **Tier 3: Payee Verification** | Compares detected recipient name / UPI VPA with society name or society VPA. | **Flag: UNVERIFIED_BENEFICIARY**<br>Notes: "Beneficiary could not be matched to Society bank account." | Increases confidence score by +20%. |
| **Tier 4: Confidence Score** | Evaluates OCR text sharpness, bounding box alignment, and field completeness (0.0 to 1.0). | Scores < 0.85 require human verification checklist in admin modal. | **Flag: AI_VERIFIED**<br>Green badge: "High Confidence (96%). All fields matched." |

### 5.5. Admin Verification Console UX
In the Society Admin Maintenance console (`/admin/maintenance`):
- **Pending Approvals Table:** Each offline payment proof includes an AI Status Pill:
  - 🟢 **AI Verified (₹3,500 Matched, Unique UTR)**: Enables 1-Click "Quick Approve".
  - 🔴 **Fraud Alert (Duplicate UTR)**: Highlights the conflicting previous payment record and disables instant approval.
  - 🟡 **Mismatch Warning (₹3,000 vs ₹3,500)**: Displays exact difference for partial payment adjustment.
- **Side-by-Side Review Modal:**
  - Left pane: Uploaded screenshot image with zoom and pan controls.
  - Right pane: AI-extracted fields highlighted against actual invoice ledger data.
  - 1-Click "Approve & Issue Receipt" button or "Reject with Reason" dispatching an instant notification to the resident.

---

## 6. Feature 3: Multi-Language AI Notice Drafter & Omnichannel Broadcast

### 6.1. Business Problem
Writing professional, grammatically sound, and legally clear society circulars takes considerable time for honorary management committee members. Furthermore, in cosmopolitan housing societies, elderly residents and non-English-speaking families often miss critical instructions when circulars are published exclusively in English.

### 6.2. Solution Architecture
A two-stage generative AI pipeline:
1. **Generative Circular Drafter:** Takes brief shorthand bullet points or voice transcriptions from the admin and generates a formatted, executive notice.
2. **Indian Multi-Lingual Translation Pipeline:** Translates circulars into major Indian languages while preserving real-estate and society-specific terminology.
3. **Resident Multi-Lingual Viewer:** Resident portal displays instant language toggle pills for effortless reading.

```mermaid
flowchart LR
    A["Admin Enters Prompt & Parameters<br>(e.g. 'lift repair tower B tomorrow 2-5pm')"] --> B["AI Notice Drafter (Gemini / OpenAI)"]
    B --> C["Structured Draft Generated<br>• Executive Title<br>• Formal Body<br>• Category & Priority<br>• Target Audience"]
    C --> D["Admin Reviews & Edits Draft"]
    D --> E["Multi-Lingual Translation Engine"]
    
    subgraph IndianLangs["Regional Translations"]
        HI["Hindi (हिंदी)"]
        MR["Marathi (मराठी)"]
        GU["Gujarati (ગુજરાતી)"]
        TA["Tamil (தமிழ்)"]
        TE["Telugu (తెలుగు)"]
        KN["Kannada (ಕನ್ನಡ)"]
        BN["Bengali (বাংলা)"]
    end

    E --> IndianLangs
    IndianLangs --> F["Saved in NoticeModel.translations JSON"]
    F --> G["Omnichannel Broadcast: Portal, Email, WhatsApp"]
```

### 6.3. Generative Drafter Input / Output Specifications

#### Input Parameters:
- `prompt`: Shorthand description (e.g., *"Elevator 2 in Tower A undergoing urgent rope replacement on Oct 14 from 1 PM to 5 PM. Use stairs. In emergency call security 9876543210"*).
- `tone`: `formal` (default), `urgent`, `festive`, or `informative`.
- `target_audience`: `all`, `building`, `owners_only`, or `tenants_only`.
- `selected_languages`: Array of language codes (e.g., `["hi", "mr", "gu", "ta"]`).

#### Output Schema:
```json
{
  "title": "Scheduled Elevator Maintenance - Tower A (Elevator 2)",
  "category": "maintenance",
  "priority": "high",
  "target_audience": "building",
  "content": "Dear Residents of Tower A,\n\nPlease be advised that Elevator 2 will be temporarily out of service on Wednesday, October 14, 2026, between 1:00 PM and 5:00 PM for mandatory safety rope replacement.\n\nKey Guidelines:\n• Please use Elevator 1 or the staircase during this period.\n• Elderly residents requiring mobility assistance may contact the security desk.\n• Emergency Contact: Security Control Room at +91 9876543210.\n\nWe regret the temporary inconvenience and appreciate your cooperation.",
  "translations": {
    "hi": {
      "title": "टावर ए में लिफ्ट रखरखाव सूचना (लिफ्ट 2)",
      "content": "टावर ए के सभी निवासियों को सूचित किया जाता है कि..."
    },
    "mr": {
      "title": "टॉवर ए लिफ्ट देखभाल सूचना (लिफ्ट 2)",
      "content": "टॉवर ए मधील सर्व रहिवाशांना सूचित करण्यात येते की..."
    }
  }
}
```

### 6.4. Supported Indian Regional Languages

| Language Code | Language Name | Native Script | Target Demographics |
| :--- | :--- | :--- | :--- |
| `en` | English | English (Default) | Pan-India / Working Professionals |
| `hi` | Hindi | हिन्दी | North & Central India |
| `mr` | Marathi | मराठी | Maharashtra (Mumbai, Pune CHS) |
| `gu` | Gujarati | ગુજરાતી | Gujarat, Mumbai & Western India |
| `ta` | Tamil | தமிழ் | Tamil Nadu (Chennai, Coimbatore) |
| `te` | Telugu | తెలుగు | Telangana & Andhra Pradesh (Hyderabad) |
| `kn` | Kannada | ಕನ್ನಡ | Karnataka (Bengaluru gated communities) |
| `bn` | Bengali | বাংলা | West Bengal (Kolkata) |

### 6.5. Resident Experience & UI Toggles
- **Notice Board Header:** Displays language selector pills:  
  `[ English ]` `[ हिन्दी ]` `[ मराठी ]` `[ ગુજરાતી ]` `[ தமிழ் ]` `[ తెలుగు ]`
- **Instant Rendering:** Toggling a language updates the notice cards and full-view modals without reloading or losing scroll position.
- **Persistent Preference:** Resident's selected language preference is saved to local storage / profile settings and becomes their default view.

---

## 7. Data Model & Database Schema Enhancements

To support these features cleanly without disrupting existing operational tables, the following schema additions are specified:

```mermaid
erDiagram
    societies ||--o{ notices : publishes
    societies ||--o{ maintenance_invoices : generates
    societies ||--o{ payments : collects
    units ||--o{ maintenance_invoices : billed_to
    maintenance_invoices ||--o{ payments : settled_by

    notices {
        uuid id PK
        uuid society_id FK
        uuid created_by_user_id FK
        string title
        text content
        string category
        string priority
        string target_audience
        jsonb attachments
        jsonb translations "NEW: Stored multi-lingual translations"
        timestamp published_at
    }

    payments {
        uuid id PK
        uuid society_id FK
        uuid invoice_id FK
        uuid unit_id FK
        uuid user_id FK
        float amount
        string payment_method
        string status
        string transaction_reference
        string receipt_url "NEW: S3/Storage URL of screenshot"
        string ai_verification_status "NEW: verified, mismatch, duplicate_flagged"
        jsonb ai_extracted_data "NEW: OCR confidence, detected UTR, payer"
        timestamp created_at
    }
```

### 7.1. Database Migration Details
1. **`notices` Table Enhancement:**
   - Add column `translations` (`JSONB`, nullable).
   - Structure: `{"<lang_code>": {"title": "...", "content": "..."}}`.
2. **`payments` Table Enhancement:**
   - Add column `receipt_url` (`VARCHAR(500)`, nullable).
   - Add column `ai_verification_status` (`VARCHAR(50)`, nullable, values: `verified`, `mismatch`, `duplicate_flagged`, `manual_review`).
   - Add column `ai_extracted_data` (`JSONB`, nullable).
   - Create index on `payments(transaction_reference)` for $O(1)$ duplicate UTR checks across society records.

---

## 8. API Specifications & REST Endpoints

### 8.1. Conversational AI Assistant Endpoints

#### `POST /api/v1/societies/{society_id}/ai/chat`
- **Access:** Authenticated Society Resident or Admin.
- **Request Body:**
  ```json
  {
    "message": "What are the rules for organizing a terrace party?",
    "conversation_history": [
      {"role": "user", "content": "Hi"},
      {"role": "assistant", "content": "Hello! How can I help you today?"}
    ]
  }
  ```
- **Response Body:**
  ```json
  {
    "reply": "According to Society Bylaws Section 5.3, terrace parties require prior written permission from the Secretary 48 hours in advance. Music must be switched off by 10:00 PM due to community quiet hours. A cleaning deposit of ₹1,000 applies.",
    "intent": "bylaws_inquiry",
    "sources": [
      "Society Bylaws - Section 5.3 (Terrace & Common Amenities)"
    ],
    "suggested_followups": [
      "Download Terrace Permission Form",
      "Check clubhouse availability",
      "What are the quiet hour timings?"
    ]
  }
  ```

#### `GET /api/v1/societies/{society_id}/ai/faq-topics`
- **Access:** Authenticated User.
- **Response:** List of categorized quick chips suited to the caller's role (e.g., Billing dues, Amenity timings, Visitor passes for residents; Collections, Defaulters, Open tickets for admins).

---

### 8.2. Anti-Fraud Payment Verification Endpoints

#### `POST /api/v1/societies/{society_id}/payments/verify-receipt`
- **Access:** Authenticated Resident or Admin.
- **Request Body:**
  ```json
  {
    "image_data": "data:image/jpeg;base64,/9j/4AAQSkZJRgABA...",
    "invoice_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
    "expected_amount": 3500.0
  }
  ```
- **Response Body:**
  ```json
  {
    "utr_number": "428912345678",
    "detected_amount": 3500.0,
    "payer_name": "Aarav Sharma",
    "payment_date": "2026-10-12T14:22:10Z",
    "payment_app": "Google Pay",
    "confidence_score": 0.96,
    "is_duplicate_utr": false,
    "duplicate_details": null,
    "amount_matches": true,
    "verification_status": "verified",
    "notes": "Verified match: UTR is unique and amount matches invoice total of ₹3,500.00."
  }
  ```

#### `POST /api/v1/societies/{society_id}/payments/submit-offline`
- **Access:** Authenticated Resident.
- **Request Payload:** Enhanced with `receipt_url`, `ai_verification_status`, and `ai_extracted_data`.

#### `POST /api/v1/societies/{society_id}/payments/{payment_id}/review`
- **Access:** Society Admin / Treasurer.
- **Payload:** `{"approved": true, "rejection_reason": null}`.

---

### 8.3. Notice Drafter & Multi-Language Endpoints

#### `POST /api/v1/societies/{society_id}/notices/ai-draft`
- **Access:** Society Admin.
- **Request Body:**
  ```json
  {
    "prompt": "Water supply shutdown tomorrow from 10 AM to 2 PM for overhead tank cleaning. Store water in advance.",
    "tone": "urgent",
    "target_audience": "all",
    "target_languages": ["hi", "mr", "gu"]
  }
  ```
- **Response Body:**
  ```json
  {
    "title": "Notice: Temporary Water Supply Interruption for Overhead Tank Cleaning",
    "category": "maintenance",
    "priority": "high",
    "target_audience": "all",
    "content": "Dear Residents,\n\nPlease be informed that water supply will be suspended on [Date] between 10:00 AM and 2:00 PM due to scheduled cleaning and disinfection of overhead water tanks...\n\nAction Required:\n• Please store adequate water for morning and afternoon use.\n• Keep main taps closed during the cleaning hours.",
    "translations": {
      "hi": {
        "title": "सूचना: ओवरहेड पानी की टंकी की सफाई के कारण जलापूर्ति में रुकावट",
        "content": "प्रिय निवासियों, सूचित किया जाता है कि..."
      },
      "mr": {
        "title": "सूचना: पाण्याच्या टाकीच्या स्वच्छतेमुळे पाणीपुरवठा बंद राहील",
        "content": "सर्व रहिवाशांना कळविण्यात येते की..."
      },
      "gu": {
        "title": "નોટિસ: પાણીની ટાંકીની સફાઈ માટે પાણી પુરવઠો બંધ રહેશે",
        "content": "તમામ રહીશોને જણાવવામાં આવે છે કે..."
      }
    }
  }
  ```

#### `POST /api/v1/societies/{society_id}/notices/{notice_id}/translate`
- **Access:** Society Admin.
- **Request Body:** `{"target_languages": ["hi", "mr", "gu", "ta", "kn"]}`.
- **Response Body:** Updated `translations` object persisted to the database.

---

## 9. Non-Functional Requirements (NFR) & Compliance

### 9.1. Security, Multi-Tenancy & Data Privacy
1. **Tenant Isolation:** Every AI operation, vector retrieval, and database lookup is bound by `society_id`. Cross-tenant data retrieval is impossible by design.
2. **PII Redaction & DPDP Act Compliance:**
   - Transaction screenshots uploaded by residents may contain bank account numbers or IFSC codes.
   - The OCR pipeline extracts only the necessary payment metadata (UTR, amount, timestamp, payee VPA).
   - Full bank account numbers and customer mobile numbers outside the payee metadata are automatically masked before any storage or external LLM parsing.
3. **Storage Security:** Payment screenshot artifacts are stored with signed time-limited access URLs (or secure private object storage) accessible solely by the society's authorized committee and the resident who uploaded it.

### 9.2. Performance & SLA Benchmarks

| Component | Target P95 Latency | Availability Target |
| :--- | :--- | :--- |
| **OCR Verification Endpoint** | < 2.5 seconds | 99.9% uptime |
| **Conversational Assistant Reply** | < 1.8 seconds (streamed) | 99.9% uptime |
| **Notice Drafter & Translations** | < 4.0 seconds (for 4 languages) | 99.9% uptime |
| **SQL-to-Text Parameter Validation** | < 200 ms | 99.99% uptime |

### 9.3. High-Availability & LLM Provider Fallbacks
To guarantee zero system downtime during external AI provider outages:
1. **Multi-Model Provider Adapter:** The backend supports Gemini 1.5 Flash (default) and OpenAI GPT-4o-mini interchangeably via configuration (`AI_PROVIDER`).
2. **Deterministic Heuristic Fallback Engine:** If external API keys are unavailable or if third-party providers experience latency/errors:
   - **Assistant:** Operates on regex intent classification and direct parameterized SQL queries + local bylaws keyword matching.
   - **OCR:** Uses localized regex pattern extraction for 12-digit UTRs and standard currency formatting.
   - **Notice Drafter:** Employs pre-configured executive circular templates with rule-based slot filling.

---

## 10. Phased Implementation & Delivery Roadmap

```mermaid
gantt
    title AI Capabilities Suite Delivery Plan
    dateFormat  YYYY-MM-DD
    section Phase 1: Core Engine & DB
    Schema migrations & Payment/Notice models :a1, 2026-10-14, 2d
    Unified AI Service Adapter & Fallback Engine :a2, after a1, 3d
    section Phase 2: Anti-Fraud OCR
    Receipt OCR parser & UTR deduplication :b1, after a2, 3d
    Resident upload UI & Admin 1-click modal :b2, after b1, 3d
    section Phase 3: Conversational RAG & SQL
    Bylaws Knowledge Base & Vector Chunking :c1, after a2, 2d
    Role-scoped SQL query generator :c2, after c1, 3d
    Floating SocietySync AI Drawer UI :c3, after c2, 3d
    section Phase 4: Notice Drafter & Translation
    Generative notice drafter & Indian languages :d1, after b2, 3d
    Resident language toggle & broadcast UI :d2, after d1, 2d
    section Phase 5: Verification & Audit
    End-to-end integration tests & audit verification :e1, after d2, 3d
```

### Phase 1: Foundations & Architecture
- Update `PaymentModel` and `NoticeModel` schemas with `translations`, `receipt_url`, `ai_verification_status`, and `ai_extracted_data`.
- Implement `backend/app/core/ai/` abstraction layer supporting Gemini, OpenAI, and deterministic heuristic fallbacks.

### Phase 2: Anti-Fraud OCR Engine (Feature 2)
- Implement `POST /payments/verify-receipt` with OCR parsing, 12-digit UTR detection, and DB deduplication.
- Upgrade resident offline payment modal (`/resident/payments`) with auto-scanning and preview.
- Upgrade admin maintenance console (`/admin/maintenance`) with AI verification badges and side-by-side review modal.

### Phase 3: RAG & SQL Conversational Assistant (Feature 1)
- Build structured bylaws knowledge base (`bylaws_kb.py`) and retrieval mechanism.
- Implement parameterized safe query engine with role-based scoping (Resident vs. Admin).
- Deploy responsive `SocietySync AI Assistant` drawer widget across both portals.

### Phase 4: Multi-Language Notice Drafter & Broadcast (Feature 3)
- Implement `POST /notices/ai-draft` and `POST /notices/translate` with support for 8 Indian languages.
- Integrate "Draft with AI" button into admin notice creation workflow.
- Deploy resident notice language toggle pill bar on `/resident/notices`.

### Phase 5: Production Readiness & Auditing
- Verify DPDP Act data sanitization and access control.
- Validate zero cross-tenant leakage via automated security test suites.
- Perform load and latency testing on computer vision OCR under concurrent resident bill cycles.