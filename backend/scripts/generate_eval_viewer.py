"""Generate a local-only static HTML viewer for the 27 evaluation emails.

Runs the real IntelligencePipelineService + DeterministicFallbackExtractor in an
ephemeral in-memory SQLite database. Outputs to SDP/sample_emails/normalized_real/eval_viewer.html
(gitignored) so confidential real college emails are never committed or exposed publicly.
"""

import html
import json
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.modules.announcements_moderation.models import Announcement, AnnouncementSource
from app.modules.classification_extraction.llm_adapter import DeterministicFallbackExtractor
from app.modules.classification_extraction.models import AnnouncementCandidate
from app.modules.classification_extraction.pipeline import IntelligencePipelineService
from app.modules.ingestion_sync.models import SourceMessage
from app.modules.mail_connections.models import MailConnection
from app.modules.users_institutions.models import Institution, User


def run_evaluation_and_build_html() -> Path:
    repo_root = Path(__file__).resolve().parents[2]
    real_dir = repo_root / "SDP" / "sample_emails" / "normalized_real"
    syn_file = repo_root / "SDP" / "sample_emails" / "synthetic_emails" / "synthetic_dataset.json"
    out_file = real_dir / "eval_viewer.html"

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    records: list[dict] = []

    with SessionLocal() as db:
        inst = Institution(
            name="Evaluation Institution",
            slug="eval-inst",
            domain="abes.ac.in",
            timezone="Asia/Kolkata",
            settings_json={"sender_filter": {"trusted_domains": ["abes.ac.in", "college.edu"]}},
        )
        db.add(inst)
        db.flush()
        user = User(
            institution_id=inst.id,
            email="pilot@abes.ac.in",
            display_name="Pilot Evaluator",
            role="student",
            is_active=True,
        )
        db.add(user)
        db.flush()
        conn = MailConnection(
            user_id=user.id,
            institution_id=inst.id,
            provider="microsoft_graph",
            mailbox_email="pilot@abes.ac.in",
            status="connected",
        )
        db.add(conn)
        db.commit()

        pipeline = IntelligencePipelineService(llm_adapter=DeterministicFallbackExtractor())

        samples: list[dict] = []
        for p in sorted(real_dir.glob("REAL-*.json")):
            d = json.loads(p.read_text(encoding="utf-8"))
            sender_raw = d.get("sender", "")
            sender_email = sender_raw.split("<")[-1].split(">")[0] if "<" in sender_raw else sender_raw
            samples.append(
                {
                    "sample_id": d["sample_id"],
                    "kind": "real",
                    "sender_email": sender_email or "unknown@abes.ac.in",
                    "sender_name": sender_raw,
                    "subject": d["subject"].replace("\x00", "").strip(),
                    "body": d["normalized_text"],
                }
            )

        for d in json.loads(syn_file.read_text(encoding="utf-8")):
            samples.append(
                {
                    "sample_id": d["sample_id"],
                    "kind": "synthetic",
                    "sender_email": d["sender_email"],
                    "sender_name": d["sender_name"],
                    "subject": d["subject"],
                    "body": d["raw_body"],
                }
            )

        for idx, s in enumerate(samples):
            msg = SourceMessage(
                institution_id=inst.id,
                owner_user_id=user.id,
                mail_connection_id=conn.id,
                external_message_id=f"{s['sample_id']}-{idx}",
                sender_email=s["sender_email"],
                sender_name=s["sender_name"],
                subject=s["subject"],
                received_at=datetime.now(UTC),
                raw_body_text=s["body"],
                extracted_urls_json=[],
            )
            db.add(msg)
            db.commit()

            try:
                res = pipeline.process_source_message(db, msg.id)
                err = None
            except Exception as exc:
                res = None
                err = str(exc)

            db.refresh(msg)
            candidates = db.scalars(
                select(AnnouncementCandidate).where(AnnouncementCandidate.source_message_id == msg.id)
            ).all()
            links = db.scalars(select(AnnouncementSource).where(AnnouncementSource.source_message_id == msg.id)).all()
            linked_anns = [db.get(Announcement, lk.announcement_id) for lk in links]
            linked_anns = [a for a in linked_anns if a is not None]

            pii_flags = sorted({f for c in candidates for f in (c.privacy_flags_json or [])})
            records.append(
                {
                    "sample_id": s["sample_id"],
                    "kind": s["kind"],
                    "subject": msg.subject,
                    "sender": f"{msg.sender_name or ''} <{msg.sender_email}>".strip(),
                    "normalized_text": msg.normalized_text or "",
                    "urls": msg.extracted_urls_json or [],
                    "status": res.status if res else "error",
                    "filter_reason": res.filter_reason if res else None,
                    "error": err,
                    "pii_flags": pii_flags,
                    "linked_source_count": len(linked_anns),
                    "announcements": [
                        {
                            "title": c.title,
                            "description": c.description or "",
                            "category": c.category,
                            "subcategory": c.subcategory,
                            "tags": c.tags_json or [],
                            "start_at": c.start_at.isoformat() if c.start_at else None,
                            "end_at": c.end_at.isoformat() if c.end_at else None,
                            "deadline": c.deadline_at.isoformat() if c.deadline_at else None,
                            "timing_raw": c.timing_raw_text,
                            "eligibility": c.eligibility_text,
                            "branches": c.branches_json or [],
                            "semesters": c.semesters_json or [],
                            "registration_url": c.registration_url,
                            "review_status": c.review_status,
                        }
                        for c in candidates
                    ],
                    "visibility": sorted({a.visibility for a in linked_anns}),
                }
            )

    payload_json = html.escape(json.dumps(records, ensure_ascii=False), quote=False)
    doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>MOTION — Local Intelligence Evaluation Viewer (27 Samples)</title>
  <style>
    :root {{ --bg:#F5F5F7; --card:#FFFFFF; --text:#111113; --muted:#6B7280; --border:rgba(17,17,19,.1); --accent:#1D4ED8; }}
    * {{ box-sizing: border-box; }}
    body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text",Inter,sans-serif; background:var(--bg); color:var(--text); }}
    header {{ background:var(--card); border-bottom:1px solid var(--border); padding:14px 24px; display:flex; justify-content:space-between; align-items:center; }}
    .layout {{ display:grid; grid-template-columns:280px 1fr; height:calc(100vh - 53px); }}
    aside {{ background:var(--card); border-right:1px solid var(--border); overflow-y:auto; padding:12px; }}
    main {{ overflow-y:auto; padding:24px; }}
    .nav-item {{ width:100%; text-align:left; border:1px solid transparent; background:transparent; padding:8px 10px; border-radius:8px; cursor:pointer; margin-bottom:4px; font-size:12px; }}
    .nav-item:hover {{ background:#F0F1F4; }}
    .nav-item.active {{ background:#EFF6FF; border-color:rgba(29,78,216,.25); color:var(--accent); font-weight:600; }}
    .card {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:16px 20px; margin-bottom:16px; }}
    .micro {{ font-size:11px; text-transform:uppercase; letter-spacing:.08em; color:var(--muted); font-weight:600; margin:0 0 6px; }}
    .pill {{ display:inline-block; font-size:11px; padding:2px 8px; border-radius:999px; background:#F0F1F4; margin-right:6px; }}
    .pill.accent {{ background:#EFF6FF; color:var(--accent); }}
    .pill.warn {{ background:#FFFBEB; color:#B45309; }}
    pre {{ white-space:pre-wrap; font-size:12px; background:#F8F9FA; padding:12px; border-radius:8px; border:1px solid var(--border); max-height:260px; overflow-y:auto; }}
    .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:10px; margin-top:10px; font-size:12px; }}
  </style>
</head>
<body>
  <header>
    <div><strong>MOTION</strong> · Local Evaluation Viewer <span style="color:var(--muted);font-size:12px;">(Local-only · Phase 4 paused)</span></div>
    <div style="font-size:12px;color:var(--muted);" id="summary"></div>
  </header>
  <div class="layout">
    <aside id="nav"></aside>
    <main id="detail"></main>
  </div>
  <script id="data" type="application/json">{payload_json}</script>
  <script>
    const records = JSON.parse(document.getElementById("data").textContent);
    document.getElementById("summary").textContent = `${{records.length}} samples (${{records.filter(r=>r.kind==='real').length}} real, ${{records.filter(r=>r.kind==='synthetic').length}} synthetic)`;
    const nav = document.getElementById("nav");
    const detail = document.getElementById("detail");
    const esc = (s) => String(s ?? "").replace(/[&<>"]/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}}[c]));

    function selectSample(i) {{
      const r = records[i];
      [...nav.children].forEach((b, idx) => b.classList.toggle("active", idx === i));
      detail.innerHTML = `
        <div class="card">
          <p class="micro">Email · ${{esc(r.sample_id)}} (${{esc(r.kind)}})</p>
          <h2 style="margin:0 0 6px;font-size:18px;">${{esc(r.subject)}}</h2>
          <div style="font-size:12px;color:var(--muted);margin-bottom:10px;">From: ${{esc(r.sender)}}</div>
          <pre>${{esc(r.normalized_text)}}</pre>
          <div style="font-size:12px;margin-top:8px;"><strong>URLs (${{r.urls.length}}):</strong> ${{r.urls.map(u=>`<a href="${{esc(u)}}" target="_blank" rel="noreferrer">${{esc(u)}}</a>`).join(" · ") || "None"}}</div>
        </div>
        <div class="card">
          <p class="micro">Quality Checks</p>
          <span class="pill accent">Status: ${{esc(r.status)}}</span>
          <span class="pill">Visibility: ${{esc((r.visibility||[]).join(", ") || "N/A")}}</span>
          <span class="pill">Linked Sources: ${{r.linked_source_count}}</span>
          ${{r.filter_reason ? `<span class="pill warn">Filter: ${{esc(r.filter_reason)}}</span>` : ""}}
          ${{r.pii_flags.length ? r.pii_flags.map(f=>`<span class="pill warn">${{esc(f)}}</span>`).join("") : `<span class="pill">No PII flags</span>`}}
          ${{r.error ? `<p style="color:#B91C1C;font-size:12px;">Error: ${{esc(r.error)}}</p>` : ""}}
        </div>
        <div class="card">
          <p class="micro">Extracted Announcements (${{r.announcements.length}})</p>
          ${{r.announcements.length === 0 ? `<p style="font-size:13px;color:var(--muted);">No announcements extracted (filtered or skipped duplicate).</p>` :
            r.announcements.map(a => `
              <div style="border-top:1px solid var(--border);padding:12px 0;">
                <div style="margin-bottom:6px;">
                  <span class="pill accent">${{esc(a.category)}}</span>
                  ${{a.subcategory ? `<span class="pill">${{esc(a.subcategory)}}</span>` : ""}}
                  <span class="pill">${{esc(a.review_status)}}</span>
                  ${{a.tags.map(t=>`<span class="pill">#${{esc(t)}}</span>`).join("")}}
                </div>
                <h3 style="margin:4px 0;font-size:15px;">${{esc(a.title)}}</h3>
                <p style="font-size:13px;color:#374151;margin:4px 0 8px;">${{esc(a.description.slice(0, 320))}}${{a.description.length > 320 ? "…" : ""}}</p>
                <div class="grid">
                  <div><strong>Event Start:</strong> ${{esc(a.start_at || "None")}}</div>
                  <div><strong>Event End:</strong> ${{esc(a.end_at || "None")}}</div>
                  <div><strong>Deadline:</strong> ${{esc(a.deadline || "None")}}</div>
                  <div><strong>Timing Raw:</strong> ${{esc(a.timing_raw || "None")}}</div>
                  <div><strong>Branches:</strong> ${{esc(a.branches.join(", ") || "Unspecified")}}</div>
                  <div><strong>Semesters:</strong> ${{esc(a.semesters.join(", ") || "Unspecified")}}</div>
                  <div><strong>URL:</strong> ${{a.registration_url ? `<a href="${{esc(a.registration_url)}}" target="_blank" rel="noreferrer">${{esc(a.registration_url)}}</a>` : "None"}}</div>
                </div>
              </div>
            `).join("")}}
        </div>
      `;
    }}

    records.forEach((r, idx) => {{
      const btn = document.createElement("button");
      btn.className = "nav-item";
      btn.innerHTML = `<div>${{esc(r.sample_id)}} · ${{esc(r.status)}} (${{r.announcements.length}})</div><div style="color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${{esc(r.subject)}}</div>`;
      btn.onclick = () => selectSample(idx);
      nav.appendChild(btn);
    }});
    if (records.length) selectSample(0);
  </script>
</body>
</html>
"""
    out_file.write_text(doc, encoding="utf-8")
    return out_file


if __name__ == "__main__":
    path = run_evaluation_and_build_html()
    print(f"Generated local evaluation viewer: {path}")
