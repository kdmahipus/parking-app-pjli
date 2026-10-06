# User Acceptance Testing (UAT) Test Cases

## Parking Reservation System — Business Unit UAT

**UAT Environment URL:** `http://parking-app.pjlhuillier.uat/`
**Access Method:** Prisma Access Browser (PAB)
**Document Owner:** QA / Business Unit
**Audience:** End Users, Parking Attendants, Administrators, UAT Sign-off Approvers

---

## 1. How to Access the UAT Site

The UAT environment is **internal-only** and must be reached through **Prisma Access Browser (PAB)**. A standard browser (Chrome, Edge, Safari) on an unmanaged device will **not** reach the UAT URL.

### Step-by-step access

| # | Action | Expected Result |
|---|--------|-----------------|
| 1 | Open the **Prisma Access Browser** application on your corporate device. If not installed, request installation from IT Service Desk. | PAB launches and prompts for your corporate SSO login. |
| 2 | Sign in with your corporate credentials (same as Outlook/Teams). | PAB home page loads with the corporate banner. |
| 3 | In the PAB address bar, type: `http://parking-app.pjlhuillier.uat/` and press Enter. | The Parking Reservation login screen appears. |
| 4 | If the page does not load, confirm your **PAB session is active** (lock icon in top-right) and that you are **not** using a regular Chrome/Edge window. | PAB is required because UAT is restricted to the corporate zero-trust network. |

> **Note:** Do not bookmark the UAT URL in a non-PAB browser. UAT data is **test data only** — never enter real plate numbers or personal data.

### UAT Test Accounts

Use these pre-seeded test accounts. **Do not** change these passwords.

| Role        | Email                           | Password   | Purpose                                   |
|-------------|---------------------------------|------------|-------------------------------------------|
| Admin       | `admin.test@cebuana.com`        | `Test123!` | Full system administration                |
| Attendant   | `attendant.test@cebuana.com`    | `Test123!` | On-site check-in / check-out              |
| End User    | `user.test@cebuana.com`         | `Test123!` | Regular employee booking a slot           |

---

## 2. How to Use This Document

Each test case follows the same simple layout. Business testers only need to **follow the steps** and mark the result.

| Column         | Meaning                                                               |
|----------------|-----------------------------------------------------------------------|
| **TC-ID**      | Unique Test Case ID (e.g. UAT-LOGIN-01)                               |
| **Steps**      | Numbered actions to perform in the UAT browser                        |
| **Expected**   | What you should see if the system is working correctly                |
| **Result**     | **PASS** / **FAIL** — tick after you execute the test                 |
| **Comment**    | Any screenshot reference or observation. Keep notes short and factual |

**Reporting a failure:**
1. Mark the test as **FAIL**.
2. Capture a screenshot using PAB (`Ctrl + Shift + S`).
3. Write a one-line observation (e.g. *"Save button greyed out when plate is valid"*).
4. Email the signed sheet + screenshots to the UAT Coordinator the same day.

---

## 3. Test Coverage Summary

| Module | # of Test Cases | Role(s) Involved |
|--------|-----------------|------------------|
| Authentication & Session | 4 | All |
| Vehicle Management | 3 | End User |
| Browse & Reserve a Slot | 5 | End User |
| Self Check-in (when Attendant Mode OFF) | 2 | End User |
| Attendant Check-in / Check-out (when Attendant Mode ON) | 3 | Attendant |
| Reservation Lifecycle (Cancel / Modify) | 3 | End User |
| Waitlist | 2 | End User |
| Admin — Building & Floor Setup | 3 | Admin |
| Admin — User & Role Management | 2 | Admin |
| Admin — Feature Toggles | 2 | Admin |
| Admin — Reports & Audit | 2 | Admin |
| Non-Functional (Session, Access, Performance) | 3 | All |
| **Total** | **34** | |

---

## 4. Authentication & Session

### UAT-LOGIN-01 — Successful login (End User)

**Pre-conditions:** PAB open, UAT URL loaded, test credentials available.

| Step | Action | Expected |
|------|--------|----------|
| 1 | Enter `user.test@cebuana.com` in the Email field. | Email is accepted; no red error. |
| 2 | Enter `Test123!` in the Password field. | Password is masked. |
| 3 | Click **Sign in**. | Dashboard loads within 3 seconds and shows the user's name in the top-right. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-LOGIN-02 — Wrong password shows friendly error

| Step | Action | Expected |
|------|--------|----------|
| 1 | Enter `user.test@cebuana.com`. | — |
| 2 | Enter `WrongPass1!`. | — |
| 3 | Click **Sign in**. | A red toast appears saying *"Invalid email or password"*. No stack trace. User stays on login page. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-LOGIN-03 — Account lockout after 5 failed attempts

| Step | Action | Expected |
|------|--------|----------|
| 1 | Attempt login with wrong password 5 times in a row. | After the 5th attempt, the system displays *"Account temporarily locked. Please try again in 15 minutes."* |
| 2 | Immediately attempt with the correct password. | Login is still blocked (lockout active). |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-LOGIN-04 — Logout clears session

| Step | Action | Expected |
|------|--------|----------|
| 1 | While logged in, click the user avatar → **Logout**. | Returned to login page. |
| 2 | Press the browser **Back** button in PAB. | You are **not** returned to the dashboard. Login page remains. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

## 5. Vehicle Management (End User)

### UAT-VEH-01 — Register a new vehicle

| Step | Action | Expected |
|------|--------|----------|
| 1 | Log in as `user.test@cebuana.com`. | Dashboard appears. |
| 2 | Open **My Vehicles** from the left menu. | Vehicle list appears (may be empty). |
| 3 | Click **Add Vehicle**. | Dialog opens with Plate Number, Make, Model, Color, Type. |
| 4 | Enter plate `UAT-1234`, Make `Toyota`, Model `Vios`, Color `White`, Type `Sedan`. | All fields accept input. |
| 5 | Click **Save**. | Toast: *"Vehicle added"*. Vehicle appears in the list. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-VEH-02 — Duplicate plate number is rejected

| Step | Action | Expected |
|------|--------|----------|
| 1 | Click **Add Vehicle**. | Dialog opens. |
| 2 | Enter plate `UAT-1234` again (same as UAT-VEH-01). | — |
| 3 | Click **Save**. | Error toast: *"This plate number is already registered."* No duplicate is created. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-VEH-03 — Delete a vehicle

| Step | Action | Expected |
|------|--------|----------|
| 1 | In the vehicle list, click the **trash** icon next to `UAT-1234`. | Confirmation dialog appears. |
| 2 | Confirm the deletion. | Vehicle disappears from the list. Toast: *"Vehicle removed"*. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

## 6. Browse & Reserve a Slot (End User)

### UAT-RES-01 — View available slots on a floor

| Step | Action | Expected |
|------|--------|----------|
| 1 | On the dashboard, click **Book a Slot**. | Building picker appears. |
| 2 | Select a building (e.g. *Pacific Star*). | Floor list loads. |
| 3 | Select Floor **B1**. | Floor layout renders with green (available), red (reserved), grey (unavailable) slots. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-RES-02 — Reserve a slot for tomorrow

| Step | Action | Expected |
|------|--------|----------|
| 1 | On the floor layout, click any **green** slot. | Booking dialog opens. |
| 2 | Pick tomorrow's date, time `08:00 – 18:00`, select a vehicle, enter reason `UAT booking`. | Fields accept input. |
| 3 | Click **Confirm**. | Toast: *"Reservation created"*. The slot turns **red** on the layout. The booking appears under **My Reservations**. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-RES-03 — Cannot double-book the same slot/time

| Step | Action | Expected |
|------|--------|----------|
| 1 | Log in as a **different** user (ask coordinator for a 2nd test account). | — |
| 2 | Try to book the **same slot, same date, overlapping time** as UAT-RES-02. | Error: *"This slot is unavailable for the selected time."* Booking is **not** created. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-RES-04 — Multi-day booking creates one reservation per day

| Step | Action | Expected |
|------|--------|----------|
| 1 | Open **Book a Slot** → select slot → pick **3 consecutive dates**. | Date picker shows 3 selected days. |
| 2 | Click **Confirm**. | Toast: *"3 reservations created"*. Three entries appear in **My Reservations**. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-RES-05 — Past-date booking is blocked

| Step | Action | Expected |
|------|--------|----------|
| 1 | Open **Book a Slot** → try to select **yesterday's** date. | Yesterday is greyed out / not clickable. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

## 7. Self Check-in (Attendant Mode OFF)

> **Pre-condition:** Admin has set Attendant Mode = **OFF** in System Settings.

### UAT-CI-01 — User self check-in from reservation list

| Step | Action | Expected |
|------|--------|----------|
| 1 | Log in and open **My Reservations**. | Today's reservation shows a **Check In** button. |
| 2 | Click **Check In**. | Confirmation dialog opens with slot & time. |
| 3 | Confirm. | Toast: *"Checked in successfully"*. Status changes to **In Use**. **Check In** button disappears. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-CI-02 — Check-in blocked outside time window

| Step | Action | Expected |
|------|--------|----------|
| 1 | Try to check in to a reservation whose **start time is in the future** (e.g. starts in 2 hours). | Error: *"Check-in is only allowed within the reservation time window."* |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

## 8. Attendant Check-in / Check-out (Attendant Mode ON)

> **Pre-condition:** Admin has set Attendant Mode = **ON** in System Settings. End-user Check-in button must be **hidden**.

### UAT-ATT-01 — Attendant scans QR to check in a vehicle

| Step | Action | Expected |
|------|--------|----------|
| 1 | Log in as `attendant.test@cebuana.com`. | Attendant console appears (no end-user menu). |
| 2 | Click **Scan QR** (or paste the QR token from the user's reservation page). | Reservation details load: user name, slot, vehicle plate. |
| 3 | Click **Confirm Check-in**. | Status changes to **In Use**. Toast: *"Vehicle checked in"*. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-ATT-02 — Attendant checks out a vehicle

| Step | Action | Expected |
|------|--------|----------|
| 1 | On the Attendant console, open **Active Vehicles**. | List of currently checked-in reservations. |
| 2 | Click **Check Out** next to the test reservation. | Status changes to **Completed**. Slot becomes **green** on the floor layout. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-ATT-03 — Attendant marks a no-show

| Step | Action | Expected |
|------|--------|----------|
| 1 | For a reservation whose start time has passed by **more than 30 minutes**, click **Report No-Show**. | Confirmation dialog with reason field. |
| 2 | Enter *"Vehicle did not arrive"* and confirm. | Status changes to **No-Show**. Slot is released and becomes available. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

## 9. Reservation Lifecycle (End User)

### UAT-LC-01 — Cancel a future reservation

| Step | Action | Expected |
|------|--------|----------|
| 1 | Open **My Reservations** → pick a reservation with status **Pending**. | — |
| 2 | Click **Cancel**. | Confirmation dialog. |
| 3 | Confirm. | Status changes to **Cancelled**. Slot is released. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-LC-02 — Cannot cancel a reservation already in use

| Step | Action | Expected |
|------|--------|----------|
| 1 | On an **In Use** reservation, look for a **Cancel** button. | Cancel button is hidden or disabled with tooltip *"Reservation already in progress"*. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-LC-03 — Reservation history is preserved after cancellation

| Step | Action | Expected |
|------|--------|----------|
| 1 | Open **My Reservations** → toggle filter to **All / History**. | Cancelled reservation still appears with status **Cancelled**. Not deleted. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

## 10. Waitlist

### UAT-WL-01 — Join waitlist when all slots are taken

| Step | Action | Expected |
|------|--------|----------|
| 1 | Pick a floor and date where **all slots are red** (fully booked). | Floor view shows "All slots reserved" banner. |
| 2 | Click **Join Waitlist** → confirm vehicle & time. | Toast: *"You are on the waitlist. We'll notify you if a slot opens."* |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-WL-02 — Waitlist position is visible

| Step | Action | Expected |
|------|--------|----------|
| 1 | Open **My Waitlist** from the left menu. | List shows the entry with current position (e.g. *"Position #3"*). |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

## 11. Admin — Building & Floor Setup

### UAT-ADM-01 — Create a building

| Step | Action | Expected |
|------|--------|----------|
| 1 | Log in as admin. Open **Admin → Buildings**. | Building list visible. |
| 2 | Click **New Building** → enter `UAT Tower`, address `123 UAT St`. | Form accepts input. |
| 3 | Click **Save**. | Building appears in the list. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-ADM-02 — Add a floor with layout

| Step | Action | Expected |
|------|--------|----------|
| 1 | Open **UAT Tower** → click **Add Floor**. | Floor dialog opens. |
| 2 | Enter label `B1`, upload a layout image, set grid 10×10. | Image preview shows. |
| 3 | Click **Save**. | Floor appears with the uploaded layout. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-ADM-03 — Create parking slots on the floor

| Step | Action | Expected |
|------|--------|----------|
| 1 | Open the new floor → click **Add Slot**. | Slot form appears. |
| 2 | Enter label `A-01`, type `Standard`, position (X=100, Y=100). | — |
| 3 | Save. Add 2 more slots `A-02`, `A-03`. | All three slots appear on the layout, coloured green. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

## 12. Admin — User & Role Management

### UAT-USR-01 — Invite a new user with role **End User**

| Step | Action | Expected |
|------|--------|----------|
| 1 | Admin → **Users** → click **Invite User**. | Dialog opens. |
| 2 | Enter email `new.uat@cebuana.com`, role `End User`. | Form accepts input. |
| 3 | Click **Send Invite**. | Toast: *"Invitation sent"*. User appears in list with status **Pending**. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-USR-02 — Deactivate a user

| Step | Action | Expected |
|------|--------|----------|
| 1 | Open the user row → click **Deactivate**. | Confirmation dialog. |
| 2 | Confirm. | Status changes to **Inactive**. That user can no longer log in (error: *"Account disabled"*). |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

## 13. Admin — Feature Toggles

### UAT-FT-01 — Toggle AI Insights ON / OFF

| Step | Action | Expected |
|------|--------|----------|
| 1 | Admin → **System Settings → Feature Toggles**. | Toggles for *AI Insights* and *Attendant Mode* are visible. |
| 2 | Switch **AI Insights** OFF → Save. | Admin dashboard **AI Insights** card disappears on refresh. |
| 3 | Switch **AI Insights** ON → Save. | Card reappears. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-FT-02 — Toggle Attendant Mode affects user Check-in button

| Step | Action | Expected |
|------|--------|----------|
| 1 | Admin → switch **Attendant Mode = ON** → Save. | — |
| 2 | Log in as end user, open **My Reservations**. | **Check In** button is **hidden**. |
| 3 | Admin → switch **Attendant Mode = OFF** → Save. End user refreshes. | **Check In** button is **visible** again. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

## 14. Admin — Reports & Audit

### UAT-RPT-01 — View utilization dashboard

| Step | Action | Expected |
|------|--------|----------|
| 1 | Admin → **Reports → Utilization**. | Dashboard loads with occupancy % per floor, per day. |
| 2 | Change date range to **Last 7 days**. | Chart updates, no errors. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-RPT-02 — Audit log captures sensitive actions

| Step | Action | Expected |
|------|--------|----------|
| 1 | After performing UAT-USR-02 (deactivate user), open **Admin → Audit Log**. | A new entry appears: *"Admin deactivated user new.uat@cebuana.com"* with timestamp. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

## 15. Non-Functional

### UAT-NF-01 — PAB-only access is enforced

| Step | Action | Expected |
|------|--------|----------|
| 1 | On a **non-PAB** browser (regular Chrome/Edge) on your laptop, try to open `http://parking-app.pjlhuillier.uat/`. | Page fails to load / shows "This site can't be reached" or corporate network error. |
| 2 | Open the same URL inside **Prisma Access Browser**. | Page loads normally. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-NF-02 — Idle session times out after 30 minutes

| Step | Action | Expected |
|------|--------|----------|
| 1 | Log in, do nothing for **30 minutes**. | After the timeout, the next click shows the login page. User must sign in again. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

### UAT-NF-03 — Dashboard loads under 3 seconds

| Step | Action | Expected |
|------|--------|----------|
| 1 | On the PAB corporate network, measure the time from clicking **Sign in** until the dashboard is visible. | ≤ **3 seconds** on first load. ≤ **1 second** on subsequent loads. |

**Result:** ☐ PASS  ☐ FAIL   **Comment:** ______________________

---

## 16. Issue Reporting Checklist

For every **FAIL** finding, record:

| Field | Example |
|-------|---------|
| TC-ID | UAT-RES-02 |
| UAT URL used | `http://parking-app.pjlhuillier.uat/` |
| Browser | Prisma Access Browser v*x.y.z* |
| Role used | End User (`user.test@cebuana.com`) |
| Step that failed | Step 3 — Confirm |
| What happened | Toast says *"Error 500"* |
| Screenshot | `UAT-RES-02-fail.png` |
| Severity | High / Medium / Low |

Submit via the **UAT Defect Tracker** or email the UAT Coordinator the same working day.

---

## 17. UAT Sign-off

| Role | Name | Signature | Date |
|------|------|-----------|------|
| UAT Lead (Business Unit) | | | |
| QA Representative | | | |
| Product Owner | | | |
| IT / Technical Lead | | | |

**Pass Criteria:** ≥ **95%** of test cases must PASS. All **High** severity defects must be closed before go-live.

---

*End of UAT Test Cases Document.*
