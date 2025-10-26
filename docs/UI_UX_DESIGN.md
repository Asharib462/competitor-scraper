# Product Matching System - UI/UX Design

## Overview

This document describes the user interface and user experience for the product matching system. The goal is to help customers find equivalent Danfoss products when they have a competitor product (valve or coil).

**Document Version:** 2.0 (Production-Ready MVP)
**Last Updated:** 2025-10-26
**Scope:** Minimum Viable Product - Core search and match functionality only

**Target Users:**
- HVAC technicians
- Refrigeration engineers
- Procurement specialists
- Contractors

**Key User Goal:** "I have a Sporlan valve model A3F1. What's the Danfoss equivalent?"

**Key Design Principle:** **INPUT = Competitor product model** → **OUTPUT = Danfoss product codes only**
- User searches with competitor model number
- System returns ONLY Danfoss product model numbers/codes
- Details can be viewed by clicking on Danfoss product code

**MVP Exclusions:**
- ❌ User authentication/login
- ❌ Save searches / user accounts
- ❌ Quote/cart system
- ❌ Price information
- ❌ Stock availability
- ❌ Contact forms (provide email/phone instead)

---

## User Journey

### Primary Flow: Find Equivalent Product (MVP)

```
1. Customer arrives at search page
   ↓
2. Customer enters competitor model number
   ↓
3. System searches database and returns matches
   ↓
4. System displays:
   - Matched Danfoss products (ranked by match score)
   - Comparison with match indicators (✅ ⚠️ ❌)
   - Key differences
   - Compatible coils for complete set
   ↓
5. Customer views detailed comparison
   ↓
6. Customer downloads datasheet or contacts sales
   (Email: sales@danfoss.com | Phone: 1-800-DANFOSS)
```

**Error Paths:**
- No matches found → Show "no results" message with support contact
- API error → Show error message with retry button
- Invalid input → Show validation error inline

---

## Page Designs

### 1. **Home / Search Page**

#### Layout
```
┌─────────────────────────────────────────────────────────────┐
│  DANFOSS LOGO          Product Equivalency Finder           │
│                        sales@danfoss.com | 1-800-DANFOSS    │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│         Find Your Danfoss Equivalent Product                 │
│                                                               │
│   ┌───────────────────────────────────────────────────┐     │
│   │  Enter competitor product model number:           │     │
│   │  ┌─────────────────────────────────────────────┐  │     │
│   │  │ A3F1                                    [X] │  │     │
│   │  └─────────────────────────────────────────────┘  │     │
│   │  ↓ Sporlan A3F1                                   │     │
│   │  ↓ A3F1X (Sanhua)                                 │     │
│   │  (auto-complete dropdown)                         │     │
│   │                                                    │     │
│   │  Manufacturer (optional):                         │     │
│   │  ┌─────────────────────────────────────────────┐  │     │
│   │  │ All Manufacturers                   ▼      │  │     │
│   │  └─────────────────────────────────────────────┘  │     │
│   │                                                    │     │
│   │         [Find Danfoss Equivalent]                 │     │
│   └───────────────────────────────────────────────────┘     │
│                                                               │
│   Popular Searches:                                          │
│   • Sporlan A3F1 → EVR 2                                    │
│   • Parker 7321KBN2NV00N0C111P3 → EV220B                    │
│   • Copeland 040-0199-00 → 018F6701                         │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```

#### Key Features
- **Simple search**: Model number only (MVP - no advanced search)
- **Auto-complete**: Shows matching products as user types (after 2 characters)
  - API: `GET /api/v1/autocomplete?q={query}&limit=5`
  - Returns: `[{model: "A3F1", manufacturer: "Sporlan"}, ...]`
- **Manufacturer filter**: Optional dropdown (All, Sporlan, Parker, Sanhua, Copeland)
- **Popular searches**: Hardcoded list (top 3), clickable links
- **Contact info**: Email/phone always visible (no login needed)

#### Input Validation
- Model number: Alphanumeric + dash/underscore only (`^[A-Za-z0-9_-]{1,50}$`)
- Max length: 50 characters
- Trim whitespace
- Case-insensitive search

---

### 2. **Search Results Page**

#### Layout - Danfoss Equivalents (Simplified Output)
```
┌─────────────────────────────────────────────────────────────────────┐
│  DANFOSS    Searching for: "Sporlan A3F1"           [New Search]   │
├─────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  Found 3 Danfoss Equivalents                    Sort by: [Match ▼] │
│                                                                       │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  ⭐ EXACT MATCH (98%)                                       │   │
│  │  ┌────────────────────────────────────────────────────────┐ │   │
│  │  │  Danfoss Product Code: EVR 2                           │ │   │
│  │  │  Solenoid Valve - Normally Closed                      │ │   │
│  │  │                                                         │ │   │
│  │  │  ✅ 3/8" NPT connections                               │ │   │
│  │  │  ✅ 520 PSI max pressure (exceeds 450 PSI)            │ │   │
│  │  │  ✅ -60°C to +120°C temperature range                 │ │   │
│  │  │  ✅ Compatible: R22, R134a, R404A, R407C              │ │   │
│  │  │                                                         │ │   │
│  │  │  Complete Set: EVR 2 valve + Compatible coils         │ │   │
│  │  │  • 018F6701 (230V/60Hz/14W)                           │ │   │
│  │  │  • 018F6702 (120V/60Hz/14W)                           │ │   │
│  │  │  • 018F6703 (230V/50Hz/14W) +2 more                   │ │   │
│  │  │                                                         │ │   │
│  │  │  [View Full Details] [Download Datasheet]             │ │   │
│  │  └────────────────────────────────────────────────────────┘ │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                       │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  EQUIVALENT (92%)                                           │   │
│  │  ┌────────────────────────────────────────────────────────┐ │   │
│  │  │  Danfoss Product Code: EV220B                          │ │   │
│  │  │  Solenoid Valve - Normally Closed                      │ │   │
│  │  │                                                         │ │   │
│  │  │  ✅ 3/8" NPT connections                               │ │   │
│  │  │  ✅ 500 PSI max pressure                               │ │   │
│  │  │  ⚠️  10mm orifice (vs 9.5mm - 5% larger)              │ │   │
│  │  │  ✅ Compatible: R22, R134a, R404A                     │ │   │
│  │  │                                                         │ │   │
│  │  │  [View Full Details] [Download Datasheet]             │ │   │
│  │  └────────────────────────────────────────────────────────┘ │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                       │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  SIMILAR (85%)                                              │   │
│  │  Danfoss Product Code: EVR 6                               │   │
│  │  [Click to expand details...]                              │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                       │
│  Need help? Email: sales@danfoss.com | Phone: 1-800-DANFOSS        │
│                                                                       │
└─────────────────────────────────────────────────────────────────────┘
```

#### Key Features
- **Simple header**: Shows what was searched (competitor model), not full competitor product details
- **OUTPUT = Danfoss product codes**: Primary focus on Danfoss model numbers (EVR 2, EV220B, etc.)
- **Match badges**: ⭐ EXACT (95-100), EQUIVALENT (85-94), SIMILAR (70-84)
- **Match score**: Shown as percentage in badge (98%, 92%, 85%)
- **Key specs only**: Show 3-4 critical specs that match/don't match (connection, pressure, temp, refrigerants)
- **Complete sets inline**: Valve + compatible coil model numbers shown immediately
- **Minimal text**: Focus on product codes and critical differences
- **Actions**: View full details (optional), Download datasheet (primary action)
- **Sorted results**: Best match first (by score descending)
- **Expandable cards**: Cards 3+ collapsed by default, show just product code
- **Pagination**: Show 10 results per page, "Load More" button if >10

#### Design Rationale
**Why not show competitor product details?**
- User already knows what they searched for (Sporlan A3F1)
- They want the answer fast: "What's the Danfoss code?"
- Showing competitor specs clutters the page
- Details can be viewed later if needed (in detail page)

**Primary user need:**
"I need part number EVR 2 to replace my Sporlan A3F1" ← This is the answer they want

#### Button Actions
- **[View Full Details]** → Navigate to product detail page with full comparison
- **[Download Datasheet]** → Direct download link: `/static/datasheets/{model_number}.pdf`
- Coil model numbers shown inline, click individual code to view coil details

---

### 3. **Product Detail Page**

#### Layout - Detailed Comparison
```
┌────────────────────────────────────────────────────────────────────────┐
│  DANFOSS    EVR 2 vs Sporlan A3F1                   [Back to Results] │
├────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  Side-by-Side Comparison                                                │
│                                                                          │
│  ┌──────────────────────────────┬──────────────────────────────────┐   │
│  │  Sporlan A3F1 (Current)      │  Danfoss EVR 2 (Replacement)     │   │
│  ├──────────────────────────────┼──────────────────────────────────┤   │
│  │  [Product Image]             │  [Product Image]                 │   │
│  │                              │                                  │   │
│  │  Model: A3F1                 │  Model: EVR 2                    │   │
│  │  Series: A                   │  Series: EVR                     │   │
│  │                              │                                  │   │
│  ├──────────────────────────────┼──────────────────────────────────┤   │
│  │  Physical Specifications     │                                  │   │
│  ├──────────────────────────────┼──────────────────────────────────┤   │
│  │  Inlet Connection:           │                                  │   │
│  │    3/8" NPT Female           │    3/8" NPT Female        ✅     │   │
│  │                              │                                  │   │
│  │  Outlet Connection:          │                                  │   │
│  │    3/8" NPT Female           │    3/8" NPT Female        ✅     │   │
│  │                              │                                  │   │
│  │  Port Size:                  │                                  │   │
│  │    3/8" (9.5mm)              │    Orifice: 10mm          ⚠️     │   │
│  │                              │    (5% larger)                   │   │
│  │                              │                                  │   │
│  ├──────────────────────────────┼──────────────────────────────────┤   │
│  │  Pressure Specifications     │                                  │   │
│  ├──────────────────────────────┼──────────────────────────────────┤   │
│  │  Max Working Pressure:       │                                  │   │
│  │    450 PSI                   │    520 PSI                ✅     │   │
│  │                              │    (Exceeds requirement)         │   │
│  │                              │                                  │   │
│  │  MOPD:                       │                                  │   │
│  │    400 PSI                   │    450 PSI                ✅     │   │
│  │                              │                                  │   │
│  ├──────────────────────────────┼──────────────────────────────────┤   │
│  │  Temperature Range           │                                  │   │
│  ├──────────────────────────────┼──────────────────────────────────┤   │
│  │  Medium Temperature:         │                                  │   │
│  │    -40°F to +220°F           │    -60°C to +120°C        ✅     │   │
│  │    (-40°C to +104°C)         │    (-76°F to +248°F)             │   │
│  │                              │    (Wider range)                 │   │
│  │                              │                                  │   │
│  ├──────────────────────────────┼──────────────────────────────────┤   │
│  │  Refrigerants                │                                  │   │
│  ├──────────────────────────────┼──────────────────────────────────┤   │
│  │  R22, R134a, R404A,          │  R22, R134a, R404A,       ✅     │   │
│  │  R407C, R507                 │  R407C, R410A, R507              │   │
│  │                              │  + R410A (additional)            │   │
│  │                              │                                  │   │
│  ├──────────────────────────────┼──────────────────────────────────┤   │
│  │  Electrical (Coil)           │                                  │   │
│  ├──────────────────────────────┼──────────────────────────────────┤   │
│  │  Voltage: 230V AC            │  See Compatible Coils Below      │   │
│  │  Frequency: 60Hz             │                                  │   │
│  │  Power: 14W                  │                                  │   │
│  │                              │                                  │   │
│  ├──────────────────────────────┼──────────────────────────────────┤   │
│  │  Certifications              │                                  │   │
│  ├──────────────────────────────┼──────────────────────────────────┤   │
│  │  UL, CSA                     │  UL, CE, PED              ✅     │   │
│  │                              │  (More certifications)           │   │
│  │                              │                                  │   │
│  └──────────────────────────────┴──────────────────────────────────┘   │
│                                                                          │
│  ℹ️  Key Differences:                                                   │
│  • Port size is 5% larger (10mm vs 9.5mm) - may slightly increase     │
│    flow rate                                                            │
│  • Wider temperature range - better for extreme conditions             │
│  • Additional refrigerant support (R410A)                              │
│  • Additional certifications (CE, PED)                                 │
│                                                                          │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │  Complete Replacement Set (Valve + Coil)                        │  │
│  │                                                                   │  │
│  │  Valve: EVR 2                                                   │  │
│  │                                                                   │  │
│  │  Compatible Coils:                                              │  │
│  │  • 018F6701 - 230V AC, 60Hz, 14W  [Download]                   │  │
│  │  • 018F6702 - 120V AC, 60Hz, 14W  [Download]                   │  │
│  │  • 018F6703 - 230V AC, 50Hz, 14W  [Download]                   │  │
│  │  • 018F6755 - 24V DC, 10W         [Download]                   │  │
│  │                                                                   │  │
│  │  Need to order? Contact: sales@danfoss.com | 1-800-DANFOSS     │  │
│  └─────────────────────────────────────────────────────────────────┘  │
│                                                                          │
│  [Download Valve Datasheet] [Download CAD Drawing]                     │
│                                                                          │
└────────────────────────────────────────────────────────────────────────┘
```

#### Key Features
- **Side-by-side comparison**: Direct visual comparison
- **Match indicators**: ✅ (match), ⚠️ (close but different), ❌ (doesn't match)
- **Explanation text**: "Exceeds requirement", "5% larger", etc.
- **Complete set info**: Valve + compatible coils with specs
- **Key differences summary**: Bulleted list of important differences
- **Downloads**: Datasheet and CAD files (direct links to `/static/datasheets/{model}.pdf`)
- **Contact info**: Email/phone for ordering

#### Data Source for Assets
- **Product Images**: `/static/images/products/{model_number}.jpg` (fallback to placeholder if missing)
- **Datasheets**: `/static/datasheets/{model_number}.pdf`
- **CAD Files**: `/static/cad/{model_number}.dwg`
- If file doesn't exist, hide the button or show "Not available"

---

### 4. **Error States, Loading States, Empty States** (CRITICAL)

These states are essential for production readiness. Every page must handle these scenarios.

#### 4a. Loading State
```
┌─────────────────────────────────────────────────────────────┐
│  DANFOSS LOGO          Product Equivalency Finder           │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│                         ⏳                                    │
│                  Searching database...                       │
│                                                               │
│          [spinner animation or progress bar]                 │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```
**When shown:** Immediately after user clicks "Find Danfoss Equivalent"
**Duration:** Should be <2 seconds for typical searches
**Technical:** Show loading spinner, disable search button, keep input visible

#### 4b. No Results Found (Empty State)
```
┌─────────────────────────────────────────────────────────────┐
│  DANFOSS    Search: "XYZ123"                 [New Search]   │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│                          🔍                                  │
│                   No Matches Found                           │
│                                                               │
│  We couldn't find a Danfoss equivalent for "XYZ123"         │
│                                                               │
│  This could mean:                                            │
│  • Product not in our database yet                          │
│  • Model number may be misspelled                           │
│  • Product may not have a direct equivalent                 │
│                                                               │
│  ┌───────────────────────────────────────────────────┐      │
│  │  Need help finding the right product?             │      │
│  │                                                    │      │
│  │  Email: sales@danfoss.com                         │      │
│  │  Phone: 1-800-DANFOSS                             │      │
│  │                                                    │      │
│  │  Please include:                                  │      │
│  │  • Competitor model number (XYZ123)               │      │
│  │  • Manufacturer name                              │      │
│  │  • Application details                            │      │
│  └───────────────────────────────────────────────────┘      │
│                                                               │
│              [Try Another Search]                            │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```
**When shown:** API returns empty results array (0 matches above minimum score)
**Copy:** Clear, helpful, not blaming user
**Action:** Provide contact info, encourage reaching out

#### 4c. API Error / Server Error
```
┌─────────────────────────────────────────────────────────────┐
│  DANFOSS LOGO          Product Equivalency Finder           │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│                          ⚠️                                  │
│               Something Went Wrong                           │
│                                                               │
│  We're having trouble connecting to our database.           │
│  Please try again in a moment.                              │
│                                                               │
│  Error: Unable to reach server (timeout after 10s)          │
│                                                               │
│              [Try Again]  [Contact Support]                 │
│                                                               │
│                                                               │
│  If this persists, please contact:                          │
│  Email: support@danfoss.com | Phone: 1-800-DANFOSS         │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```
**When shown:** API returns 500, 503, network timeout, or other errors
**Technical:** Log error to console/monitoring, show user-friendly message
**Action:** Retry button, contact support

#### 4d. Invalid Input
```
┌─────────────────────────────────────────────────────────────┐
│  DANFOSS LOGO          Product Equivalency Finder           │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│   ┌───────────────────────────────────────────────────┐     │
│   │  Enter competitor product model number:           │     │
│   │  ┌─────────────────────────────────────────────┐  │     │
│   │  │ A@#$%                               │ │     │
│   │  └─────────────────────────────────────────────┘  │     │
│   │  ❌ Invalid characters. Use only letters,        │     │
│   │     numbers, dashes, and underscores.             │     │
│   │                                                    │     │
│   │  Manufacturer (optional):                         │     │
│   │  ┌─────────────────────────────────────────────┐  │     │
│   │  │ All Manufacturers                   ▼      │  │     │
│   │  └─────────────────────────────────────────────┘  │     │
│   │                                                    │     │
│   │         [Find Danfoss Equivalent]  (disabled)     │     │
│   └───────────────────────────────────────────────────┘     │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```
**When shown:** User enters invalid characters (real-time validation)
**Validation:** Only allow `^[A-Za-z0-9_-]{1,50}$`
**Action:** Disable submit button, show inline error message

#### 4e. Product Not Found (404)
```
┌─────────────────────────────────────────────────────────────┐
│  DANFOSS LOGO          Product Equivalency Finder           │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│                          404                                 │
│                   Product Not Found                          │
│                                                               │
│  The product you're looking for doesn't exist in our        │
│  database, or the link may be broken.                       │
│                                                               │
│              [Return to Search]                             │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```
**When shown:** Direct URL to `/products/detail/999` where ID 999 doesn't exist
**Status Code:** HTTP 404

---

### 5. **Mobile View**

#### Responsive Design
```
┌─────────────────────┐
│  ☰  DANFOSS         │
│  📧 ☎️              │
├─────────────────────┤
│                     │
│  Find Equivalent    │
│                     │
│ ┌─────────────────┐ │
│ │ Model Number:   │ │
│ │ ┌─────────────┐ │ │
│ │ │ A3F1     [X]│ │ │
│ │ └─────────────┘ │ │
│ │                 │ │
│ │ Manufacturer:   │ │
│ │ ┌─────────────┐ │ │
│ │ │ All       ▼ │ │ │
│ │ └─────────────┘ │ │
│ │                 │ │
│ │  [  Search  ]   │ │
│ └─────────────────┘ │
│                     │
│ Popular:            │
│ • Sporlan A3F1      │
│ • Parker 7321KBN... │
│                     │
└─────────────────────┘
```

**Mobile-Specific Features:**
- **Breakpoints**: <768px = mobile, ≥768px = desktop
- **Touch-optimized**: Buttons min 44x44px (Apple HIG)
- **Swipeable cards**: Horizontal swipe through match results
- **Collapsible sections**: Product specs hidden by default, tap to expand
- **Click-to-call**: Phone number directly opens dialer
- **Click-to-email**: Email address opens mail app
- **No hamburger menu clutter**: Simple top header with contact icons

---

## API Specification (Complete)

This section defines all REST API endpoints required to support the UI.

**Base URL:** `/api/v1`
**Format:** JSON
**Authentication:** None (MVP - public access)

---

### 1. Search for Product Matches

**Endpoint:** `GET /api/v1/products/search`

**Description:** Search for Danfoss equivalents of a competitor product by model number.

**Query Parameters:**
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `model` | string | Yes | Competitor product model number | `A3F1` |
| `manufacturer` | string | No | Filter by manufacturer (sporlan, parker, sanhua, copeland) | `sporlan` |
| `min_score` | integer | No | Minimum match score (0-100). Default: 50 | `70` |
| `limit` | integer | No | Max results to return. Default: 10, Max: 100 | `10` |
| `offset` | integer | No | Pagination offset. Default: 0 | `0` |

**Request Example:**
```http
GET /api/v1/products/search?model=A3F1&manufacturer=sporlan&min_score=50&limit=10
```

**Success Response (200 OK):**
```json
{
  "query": {
    "model_number": "A3F1",
    "manufacturer": "sporlan"
  },
  "danfoss_equivalents": [
    {
      "match_score": 98,
      "match_type": "exact",
      "product": {
        "id": 456,
        "manufacturer": "Danfoss A/S",
        "model_number": "EVR 2",
        "product_name": "Solenoid Valve - Normally Closed",
        "product_type": "valve",
        "image_url": "/images/evr2.jpg",
        "datasheet_url": "/datasheets/evr2.pdf",
        "specs": {
          "inlet_connection_type": "NPT",
          "inlet_size_in": 0.375,
          "outlet_connection_type": "NPT",
          "outlet_size_in": 0.375,
          "orifice_size_mm": 10,
          "max_working_pressure_psi": 520,
          "medium_temp_min_c": -60,
          "medium_temp_max_c": 120,
          "refrigerants": ["R22", "R134a", "R404A", "R407C", "R410A"]
        }
      },
      "match_details": {
        "connection_match": true,
        "electrical_match": true,
        "pressure_match": true,
        "temperature_match": true,
        "refrigerant_match": true
      },
      "key_specs": [
        {
          "name": "Connection",
          "value": "3/8\" NPT inlet/outlet",
          "status": "match",
          "icon": "✅"
        },
        {
          "name": "Max Pressure",
          "value": "520 PSI",
          "status": "exceeds",
          "icon": "✅",
          "note": "Exceeds 450 PSI requirement"
        },
        {
          "name": "Temperature Range",
          "value": "-60°C to +120°C",
          "status": "match",
          "icon": "✅"
        },
        {
          "name": "Refrigerants",
          "value": "R22, R134a, R404A, R407C, R410A",
          "status": "match",
          "icon": "✅"
        }
      ],
      "compatible_coils": [
        {
          "id": 789,
          "model_number": "018F6701",
          "voltage_ac": 230,
          "frequency_hz": 60,
          "power_watts": 14,
          "compatibility_type": "recommended"
        },
        {
          "id": 790,
          "model_number": "018F6702",
          "voltage_ac": 120,
          "frequency_hz": 60,
          "power_watts": 14,
          "compatibility_type": "compatible"
        }
      ]
    }
  ],
  "results_count": 3,
  "search_time_ms": 45,
  "pagination": {
    "limit": 10,
    "offset": 0,
    "total": 3,
    "has_more": false
  }
}
```

**Error Responses:**

**400 Bad Request** - Invalid input
```json
{
  "error": "Invalid model number",
  "code": "INVALID_INPUT",
  "details": "Model number must contain only letters, numbers, dashes, and underscores (max 50 chars)"
}
```

**404 Not Found** - No product found
```json
{
  "error": "Product not found",
  "code": "PRODUCT_NOT_FOUND",
  "message": "No competitor product found with model number 'XYZ123'",
  "suggestion": "Check spelling or contact sales@danfoss.com for assistance"
}
```

**500 Internal Server Error**
```json
{
  "error": "Internal server error",
  "code": "SERVER_ERROR",
  "message": "An unexpected error occurred. Please try again."
}
```

---

### 2. Autocomplete Endpoint

**Endpoint:** `GET /api/v1/products/autocomplete`

**Description:** Get autocomplete suggestions for product model numbers.

**Query Parameters:**
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `q` | string | Yes | Search query (minimum 2 characters) | `A3` |
| `limit` | integer | No | Max suggestions. Default: 5, Max: 20 | `5` |

**Request Example:**
```http
GET /api/v1/products/autocomplete?q=A3&limit=5
```

**Success Response (200 OK):**
```json
{
  "query": "A3",
  "suggestions": [
    {
      "model_number": "A3F1",
      "manufacturer": "Sporlan Division",
      "product_type": "valve"
    },
    {
      "model_number": "A3F1X",
      "manufacturer": "Sanhua",
      "product_type": "valve"
    }
  ],
  "count": 2
}
```

**Error Response (400 Bad Request):**
```json
{
  "error": "Query too short",
  "code": "QUERY_TOO_SHORT",
  "message": "Query must be at least 2 characters"
}
```

---

### 3. Product Detail Endpoint

**Endpoint:** `GET /api/v1/products/{product_id}`

**Description:** Get detailed information about a specific Danfoss product.

**Path Parameters:**
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `product_id` | integer | Yes | Danfoss product ID |

**Request Example:**
```http
GET /api/v1/products/456
```

**Success Response (200 OK):**
```json
{
  "id": 456,
  "manufacturer": "Danfoss A/S",
  "model_number": "EVR 2",
  "product_name": "Solenoid Valve - Normally Closed",
  "product_type": "valve",
  "series": "EVR",
  "image_url": "/static/images/products/evr2.jpg",
  "datasheet_url": "/static/datasheets/evr2.pdf",
  "cad_url": "/static/cad/evr2.dwg",
  "specs": {
    "inlet_connection_type": "NPT",
    "inlet_size_in": 0.375,
    "outlet_connection_type": "NPT",
    "outlet_size_in": 0.375,
    "orifice_size_mm": 10,
    "max_working_pressure_psi": 520,
    "medium_temp_min_c": -60,
    "medium_temp_max_c": 120,
    "voltage_ac": null,
    "refrigerants": ["R22", "R134a", "R404A", "R407C", "R410A"]
  },
  "compatible_coils": [
    {
      "id": 789,
      "model_number": "018F6701",
      "voltage_ac": 230,
      "frequency_hz": 60,
      "power_watts": 14
    }
  ]
}
```

**Error Response (404 Not Found):**
```json
{
  "error": "Product not found",
  "code": "PRODUCT_NOT_FOUND",
  "message": "No product found with ID 456"
}
```

---

### 4. File Conventions (Images, PDFs, CAD)

Since we don't have database fields for asset URLs, use these conventions:

**Product Images:**
- Path: `/static/images/products/{model_number}.jpg`
- Example: `/static/images/products/evr2.jpg`
- Fallback: `/static/images/products/placeholder.jpg` if not exists

**Datasheets:**
- Path: `/static/datasheets/{model_number}.pdf`
- Example: `/static/datasheets/evr2.pdf`
- If file doesn't exist: Hide download button or return 404

**CAD Files:**
- Path: `/static/cad/{model_number}.dwg`
- Example: `/static/cad/evr2.dwg`
- If file doesn't exist: Hide download button

**API should check file existence** before returning URLs, or front-end should handle 404s gracefully.

---

### 5. Performance & Caching Strategy

**Response Time Targets:**
- Search endpoint: <500ms (with pre-computed matches in `product_matches` table)
- Autocomplete: <100ms (use FTS5 index on model_number)
- Product detail: <200ms (simple SELECT by ID)

**Caching:**
- **Browser cache**: Set `Cache-Control: public, max-age=3600` (1 hour) for GET requests
- **Redis cache** (optional): Cache frequent searches for 5 minutes
- **Static assets**: Set `Cache-Control: public, max-age=86400` (24 hours) for images/PDFs

**Rate Limiting:**
- 100 requests per minute per IP address
- Return `429 Too Many Requests` if exceeded
```json
{
  "error": "Rate limit exceeded",
  "code": "RATE_LIMIT_EXCEEDED",
  "message": "Too many requests. Please try again in 60 seconds.",
  "retry_after": 60
}
```

---

## User Experience Principles

### 1. **Clarity**
- Show competitor product clearly
- Visual match indicators (✅ ⚠️ ❌)
- Plain language explanations
- No technical jargon unless necessary

### 2. **Confidence**
- Match score percentage
- Side-by-side comparisons
- Highlight when Danfoss product exceeds requirements
- Show certifications and approvals

### 3. **Completeness**
- Show valve + compatible coils together
- Provide datasheets and CAD drawings
- Contact options for technical questions (email/phone)
- Clear path to next steps (download, contact sales)

### 4. **Speed**
- Auto-complete search
- Pre-computed matches
- Instant results (<100ms)
- Keyboard shortcuts

### 5. **Trust**
- Show all specifications honestly
- Highlight differences clearly
- Provide technical support contact
- Professional, clean design

---

## Visual Design Elements

### Color Coding
- **Green (✅)**: Match / Exceeds / Compatible
- **Yellow (⚠️)**: Close match / Minor difference
- **Red (❌)**: Does not match / Incompatible
- **Blue**: Danfoss brand color
- **Gray**: Competitor products

### Icons
- ✅ - Match confirmed
- ⚠️ - Warning / Close match
- ❌ - Does not match
- ⭐ - Exact match / Recommended
- 📄 - Datasheet / Download
- 📞 - Contact support
- 🔍 - Search / Details
- ⏳ - Loading

### Typography
- **Headings**: Bold, clear, scannable
- **Specifications**: Monospace for numbers
- **Matches**: Visual hierarchy (best match largest)
- **Warnings**: Highlighted, easy to spot

---

## Technical Implementation Notes

### Frontend Stack (Recommended)
- **Framework**: React or Vue.js
- **UI Components**: Material-UI or Tailwind CSS
- **State Management**: Redux or Context API
- **API Client**: Axios or Fetch API
- **Charts**: For match score visualization (optional)

### Backend API (FastAPI)
- RESTful endpoints (defined above)
- JSON responses with consistent error codes
- Pre-computed matches (stored in `product_matches` table)
- Rate limiting (100 req/min per IP)
- CORS enabled for web frontend

### Performance Requirements (Realistic for MVP)
- **Search results**: <2 seconds end-to-end
- **API response**: <500ms (search), <200ms (detail)
- **Page load**: <3 seconds (first load)
- **Mobile-friendly**: Responsive design (breakpoint: 768px)
- **Accessibility**: Basic keyboard navigation (full WCAG 2.1 AA in Phase 2)
- **Browser support**: Chrome, Firefox, Safari, Edge (latest 2 versions)

---

## Future Enhancements (Phase 2+)

These features are explicitly excluded from MVP but recommended for future releases:

### Phase 2 - User Features
1. **User authentication**: Login/signup for personalized experience
2. **Save searches**: Search history, saved products
3. **Quote system**: Add products to quote, submit to sales team
4. **Advanced search**: Search by specifications (connection type, pressure, etc.)
5. **Compare multiple**: Side-by-side comparison of 3-4 products
6. **Batch import**: Upload CSV of competitor products, get bulk matches

### Phase 3 - Business Features
7. **Price display**: Show list pricing (requires integration with pricing system)
8. **Stock availability**: Real-time inventory checks (requires ERP integration)
9. **Order placement**: Direct ordering (requires e-commerce integration)
10. **API access**: REST API for distributors/partners with API keys
11. **Installation guides**: PDF manuals for product replacement
12. **Video tutorials**: How-to videos for common replacements

### Admin Dashboard (Phase 2)
1. **Search analytics**: Popular searches, search trends over time
2. **Match quality**: User feedback on match accuracy
3. **Conversion tracking**: Search → contact sales → order
4. **Missing products**: Track searches with no results (competitive intelligence)
5. **Product coverage**: Which manufacturers/product types need more data

---

## Success Metrics (MVP)

### User Success
- **Time to find match**: <1 minute from landing page to viewing match
- **Search success rate**: >80% of searches return at least 1 match
- **Page load performance**: <3 seconds on 3G connection
- **Zero errors**: No 500 errors, <1% 4xx errors

### Business Success (Qualitative for MVP)
- **Reduced support calls**: Track pre/post launch support call volume about competitor equivalents
- **Product awareness**: Demonstrate tool to sales team, get feedback
- **Competitive intelligence**: Log search terms to identify popular competitor products
- **Lead generation**: Track emails/calls mentioning the tool

### Technical Success
- **Uptime**: >99% availability
- **Performance**: 95th percentile API response <1 second
- **Error rate**: <0.1% server errors
- **Data quality**: >90% of competitor products have at least 1 match above 70%

---

## Document Summary

**Document Status:** Production-Ready MVP Specification ✅
**Last Updated:** 2025-10-26
**Version:** 2.0

**Changes from v1.0:**
- ✅ Removed authentication/login (Phase 2)
- ✅ Removed quote/cart system (Phase 2)
- ✅ Removed advanced search (Phase 2)
- ✅ Added complete API specification with endpoints, parameters, error codes
- ✅ Added error states, loading states, empty states (CRITICAL - was missing)
- ✅ Added input validation rules
- ✅ Added pagination strategy
- ✅ Added file conventions for images/PDFs/CAD
- ✅ Added performance targets (realistic)
- ✅ Added caching and rate limiting strategy
- ✅ Simplified mobile design
- ✅ Updated success metrics for MVP scope

**Ready for Development:** Yes - all P0 items addressed

**Next Steps:**
1. Create matching algorithm (`database/compute_matches.py`) - IN PROGRESS
2. Build FastAPI backend with 3 endpoints (search, autocomplete, detail)
3. Create React/Vue frontend following wireframes
4. Deploy MVP for internal testing
