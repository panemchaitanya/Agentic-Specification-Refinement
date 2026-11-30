# ReqHQ user journey map

Design record for the hosted app (`app.py`). It says who the product is for,
what each stage must do, and which screen element does it. Statements about
the app describe what the code does today; nothing here is a measured
usability result.

## Who it is for

- **Primary: the product owner or student team lead** with a rough product
  description (a PRD, a brief, a paragraph) and no time for a requirements
  workshop. Wants a spec they can hand to engineers or a grader.
- **Secondary: the engineer or reviewer** who receives the spec and needs to
  ask "where did this line come from?"

## Job to be done

"Turn my rough description into a complete spec I can trust, and show me
what was assumed and what is still open."

## Stages

| Stage | User goal | What could go wrong | What the product does |
|---|---|---|---|
| 1. Arrive | Understand in 10 seconds what this is and whether it is safe to paste text | Unclear value, fear of data leaving | One-line value statement, three-step explainer, privacy note in the sidebar that names where text goes, mode banner (real model or demo) |
| 2. Describe | Get the idea in with the least typing | Blank page, wrong file type | Start from an example, a file, or a saved spec; or type. Word count, 20,000-character cap, short-PRD guard |
| 3. Wait | Know it is working | A silent 20 to 60 second wait | Live progress panel naming each stage (draft, three critics, questions) |
| 4. Review and answer | Settle only what the critics could not | Too many questions, not knowing what a good answer looks like | Questions come first, each with context and an example answer; one click to use the critic's own suggested wording, or one click for all; progress bar; unanswered questions stay visible as open items |
| 5. Check the spec | Judge whether it is ready | Not knowing what "done" means | Readiness banner (open items or complete), counts by source, filter by source, text search, every line shows its PRD quote, critic or answer |
| 6. Export | Take the spec elsewhere | Wrong format | HTML (printable), Markdown, JSON (resumable), traceability CSV; Markdown preview and a traceability table in place |
| 7. Come back | Continue or compare | Losing work | Recent specs for the session in the sidebar; any JSON export can be resumed later |

## Failure paths designed in

- No API key configured: the app runs in a labelled demo mode with a
  deterministic mock. It says so on every screen.
- Model error or quota: error shown with Retry, plus a "Continue in demo
  mode" button so the user is never stuck.
- Unexpected error: a plain-language message and Retry, never a stack trace.
- Shared-key protection: a per-session cap on real-model runs.

## Not built (honest gaps)

- Accounts and cross-device history. History lasts for the browser session;
  the JSON export is the durable copy.
- Real-time collaboration and comments.
- Usability testing with real users. The journey above is a design
  hypothesis, not evidence.
