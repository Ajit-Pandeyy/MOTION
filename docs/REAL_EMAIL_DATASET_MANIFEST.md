# Real Email Dataset Manifest — MOTION

**Source Directory:** `SDP/sample_emails/real_emails/` (11 Outlook `.msg` files, gitignored & confidential)  
**Normalized Fixtures:** `SDP/sample_emails/normalized_real/` (gitignored, generated read-only via `extract-msg`)  
**Evaluation Date:** 2026-12-13  

---

## Dataset Inventory

| Sample ID | Original Subject | Category | Subcategory | Tags | Announcement Count | Duplicate Status | Extraction Challenges |
|---|---|---|---|---|---|---|---|
| `REAL-01` | `7 Global Hackathons to Explore Before 2027 \|\| Build, Innovate & Win` | `hackathons_competitions` | `hackathon_digest` | `hackathon`, `global`, `devpost` | 13 (in body; subject says 7) | Unique | Multi-announcement digest; subject count (7) conflicts with body count (13); 13 Devpost URLs |
| `REAL-02` | `APL 5.O` | `workshops_events` | `campus_sports` | `cricket`, `sports`, `campus` | 1 | Unique | Opaque acronym subject (`APL 5.O`); emoji-heavy body; Google Form registration link |
| `REAL-03` | `Department of CSE-DS \|\| Student Achievement \|\| Paid internship Offer \|\| Ms.Naina Srivastava \|\| PV Doctor \|\| Intern \|\| ₹20,000` | `student_achievements` | `internship_offer` | `cse_ds`, `batch_2027`, `achievement` | 1 | Unique | Subject contains `"Paid internship Offer"`—must classify as `student_achievements`, not `internships_placements`; contains student roll number (PII) |
| `REAL-04` | `Department of CSE-Data Science \|\| Student Achievement \|\| Rishav Raj \|\| Batch 2028 \|\| ABES Students Secure 1st Place in Commit to Change - a National-Level Hackathon` | `student_achievements` | `competition_win` | `cse_ds`, `batch_2028`, `hackathon_win` | 1 | Unique | Subject mentions `"National-Level Hackathon"`—must classify as `student_achievements`, not `hackathons_competitions`; contains student roll number (PII) |
| `REAL-05` | `Invitation to Participate in Hack Sprint 3.0 \| 36-Hour National-Level Hackathon \| KAHE, Coimbatore` | `hackathons_competitions` | `hackathon` | `hackathon`, `national`, `offline` | 1 | Unique | Explicit deadline (`28 December 2026`), event dates (`5–6 Feb 2027`), team size (`2–5`), 2 URLs (Devfolio + site) |
| `REAL-06` | `MAKEATHON 9.0 \|\| Official MLH Hackathon @ TIET Patiala` | `hackathons_competitions` | `hackathon` | `hackathon`, `mlh`, `offline` | 1 | Unique | Reminder email; has event dates (`30–31 Jan 2027`) & team size (`2–4`) but no explicit registration deadline |
| `REAL-07` | `Post Event \|\| ECE Department with IIC Cell \|\| Expert Lecture II Launch of My 1st Venture \|\| Speaker- Mr. Mahendra Kumar Gupta \|\| 25 November, 2026 \|\| 10:00 AM - 11:30 AM \|\|` | `workshops_events` | `post_event_recap` | `ece`, `3rd_year`, `iic`, `entrepreneurship` | 1 | Unique | Past-event recap (`Post Event` prefix); no registration link; target audience `ECE IIIrd Year` |
| `REAL-08` | `Seating plan for B.Tech. II year_ABES-AI CodeEval · Paper Coding Assessment (ODD Semester, 2026-27)_11.12.2026` | `academic` | `seating_plan` | `btech`, `2nd_year`, `assessment` | 1 | Unique | Actual seating plan is in attachment (excluded in MVP); signature contains college URL (`abes.ac.in`) and faculty contact info |
| `REAL-09` | `Submission of Found Item - Activa Key` | `notices_administration` | `campus_lost_found` | `lost_and_found`, `campus` | 1 | Unique | Urgent same-day cutoff (`5:00 PM today`); signature contains college URL and office phone |
| `REAL-10` | `What's Happening - Department of Computer Applications \|\| Alumni Interaction \|\| Modern Frontend Engineering, AI-Driven Development, Cloud Deployment and Agile Project Management\|\| 12 December 2026` | `workshops_events` | `alumni_interaction` | `mca`, `bca`, `alumni`, `online` | 1 | Unique | Target audience is `MCA and BCA` (not B.Tech); Microsoft Teams link |
| `REAL-11` | `What's Happening \|\| Department of CSE- Data Science in association with ABESEC IEEE Student Branch (STB-04661) \|\| Expert Talk on "Awareness Session for E-WASTE "\|\| 10th December, 2026 \|\| 1:00 PM Onwards` | `workshops_events` | `expert_talk` | `cse_ds`, `ieee`, `btech` | 1 | Unique | No registration URL; non-standard date/time format (`10th December, 2026`, `1:00 PM Onwards`) |

---

## Summary Observations
- **Total Real Samples:** 11 Outlook `.msg` files (`REAL-01` through `REAL-11`).
- **Format Artifact Discovered:** All 11 `.msg` subjects extracted via `extract-msg` contain a trailing null byte (`\x00`), which must be stripped during normalization/ingestion.
- **Duplicates:** 0 duplicates among the 11 supplied real samples.
- **Categories Covered by Real Samples:** `hackathons_competitions` (3), `workshops_events` (4), `student_achievements` (2), `academic` (1), `notices_administration` (1).
- **Categories Missing in Real Samples (Covered via Synthetic Cases):** `internships_placements`, `career_opportunities`, `miscellaneous`, plus duplicates, forwards, personal notices, and irrelevant/noise emails.
