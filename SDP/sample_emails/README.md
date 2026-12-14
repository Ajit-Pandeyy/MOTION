# MOTION Sample Email Dataset

This directory holds the evaluation dataset used to test MOTION's normalization, filtering, deduplication, classification, extraction, and privacy pipeline.

## Directory Structure

- `real_emails/` *(gitignored & confidential)* — 11 real college Outlook `.msg` files (`REAL-01` through `REAL-11`). Original files are never modified, committed to Git, or transmitted to external LLM APIs.
  - `7 Global Hackathons to Explore Before 2027 || Build, Innovate & Win.msg`
  - `APL 5.O.msg`
  - `Department of CSE-DS || Student Achievement  || Paid internship Offer || Ms.Naina Srivastava || PV Doctor || Intern || ₹20,000.msg`
  - `Department of CSE-Data Science || Student Achievement || Rishav Raj || Batch 2028 || ABES Students Secure 1st Place in Commit to Change - a National-Level Hackathon.msg`
  - `Invitation to Participate in Hack Sprint 3.0 | 36-Hour National-Level Hackathon | KAHE, Coimbatore.msg`
  - `MAKEATHON 9.0 || Official MLH Hackathon @ TIET Patiala.msg`
  - `Post Event || ECE Department with IIC Cell || Expert Lecture II Launch of My 1st Venture || Speaker- Mr. Mahendra Kumar Gupta || 25 November, 2026 || 10_00 AM - 11_30 AM ||.msg`
  - `Seating plan for B.Tech. II year_ABES-AI CodeEval · Paper Coding Assessment (ODD Semester, 2026-27)_11.12.2026.msg`
  - `Submission of Found Item - Activa Key.msg`
  - `What's Happening - Department of Computer Applications || Alumni Interaction  ||  Modern Frontend Engineering, AI-Driven Development, Cloud Deployment and Agile Project Management|| 12 December 2026.msg`
  - `What's Happening || Department of CSE- Data Science  in association with ABESEC IEEE Student Branch (STB-04661) || Expert Talk  on "Awareness Session for E-WASTE "|| 10th December, 2026 || 1_00 PM Onwards.msg`
- `normalized_real/` *(gitignored)* — Read-only normalized JSON fixtures extracted locally from `real_emails/` via `extract-msg`.
- `synthetic_emails/` — Synthetic evaluation cases (`SYN-01` through `SYN-16`) covering missing categories, edge cases, duplicates, forwards, personal notices, and irrelevant/noise emails.

## Related Documentation
- [Announcement Taxonomy](../../docs/ANNOUNCEMENT_TAXONOMY.md)
- [Real Email Dataset Manifest](../../docs/REAL_EMAIL_DATASET_MANIFEST.md)
- [Intelligence Evaluation Report](../../docs/INTELLIGENCE_EVALUATION_REPORT.md)
