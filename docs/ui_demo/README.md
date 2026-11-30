# UI walkthrough and browser test (app.py, demo mode)

Tested on 29 Nov 2026, Windows 11, Microsoft Edge driven by Playwright, `app.py` from the
`Anjali` branch in demo mode (no `GEMINI_API_KEY`, deterministic `MockLLM`). The hosted
Render demo runs the older `app.py` from `Chaitanya`, which has no file-upload box.

## Journey (screenshots)

| Step | Screenshot |
| --- | --- |
| Describe, empty | [01_describe_empty.png](01_describe_empty.png) |
| Describe, sample loaded, product name set | [02_describe_sample_loaded.png](02_describe_sample_loaded.png) |
| Review and answer, questions | [03_questions_top.png](03_questions_top.png) |
| Review and answer, evidence (draft + critic findings) | [04_questions_evidence.png](04_questions_evidence.png) |
| Q1 answered | [05_questions_answered.png](05_questions_answered.png) |
| Final specification, source counters | [06_spec_top.png](06_spec_top.png) |
| Final specification, requirements with trace badges | [07_spec_requirements.png](07_spec_requirements.png) |
| Start over | [08_start_over.png](08_start_over.png) |

Narrated video of the same journey (2 min 24 s, Windows TTS voice): [ReqHQ_UI_demo.mp4](ReqHQ_UI_demo.mp4).
Voice-over text: [voiceover_script.txt](voiceover_script.txt), to re-record with a real voice.

## Browser checks: 19/20 passed, 1 fixed

Passed:

- Analyze is disabled for an empty or whitespace-only description.
- Sample PRD -> Analyze -> answer Q1 -> Generate works end to end, no exceptions.
- JSON download parses (7 requirements, 1 traced to the answer, title = product name).
- Markdown download has the title and both requirement sections.
- Edit answers keeps the answer; regenerating keeps it in the spec (fixed in `4bd12bf`).
- Start over clears the description.
- HTML/script in the description and product name is shown as text, not executed.
- Unicode and emoji descriptions work.
- A ~20k-word description analyses in about 27 s in demo mode.
- Upload: a good `.md` fills the box; an empty file and a binary file show an error.
- No horizontal overflow on a 390 px phone screen; no browser console errors.

Failed, then fixed in `5b37e5f`: a blank product name gave a spec titled `#  - Specification`.
It now falls back to "Untitled product".

## Open UI issues (not changed, need a team decision)

1. Lines copied from the PRD carry a "You confirmed" badge, although the user never
   confirmed anything.
2. The result screen says "Critic-suggested lines awaiting your confirmation: 3", but the UI
   has no control to confirm them.
3. In demo mode the mock drops "Admins can refund orders." from the shopping sample, so the
   demo spec looks like it missed a requirement.
4. The sidebar describes the v1 pipeline (Security, Architecture and Performance critics);
   the final report and slides describe five v2 critics. Viewers may be confused.
5. A browser refresh mid-flow returns to step 1 (Streamlit session state is per tab).
6. Streamlit's "Deploy" button shows in the top bar. `toolbarMode = "minimal"` under
   `[client]` in `.streamlit/config.toml` hides it.

## Re-running the checks

The browser tests use a separate Python environment with `playwright` and Edge
(`channel="msedge"`). Start the app with
`streamlit run app.py --server.port 8599` (no `GEMINI_API_KEY`), then drive it with
Playwright. The in-repo regression tests for the fixed bugs are in
`tests/reqhq/test_streamlit_app_state.py` and run without a browser.

## Real Gemini run (30 Nov 2026)

`app.py` with `GEMINI_API_KEY` from the encrypted vault (`gemini-3.1-flash-lite`), shopping
sample, product name "ShopEasy", Q1 answered. Two Analyze attempts, a few requests each.

- First attempt: one Gemini call took over 90 s and the page crashed with a raw
  `requests.exceptions.ReadTimeout` traceback. `GeminiLLM` wraps HTTP errors in `LLMError`
  but not network timeouts. Fixed in `0f2219d`: `app.py` also catches
  `requests.exceptions.RequestException` and shows the "model call failed" message.
- Second attempt: worked end to end, no exceptions. Analyze took 127 s. 8 draft
  requirements, 9 critic findings, 5 questions; final spec 17 lines (8 PRD, 8 critic,
  1 from the answer, 0 untraced). Unlike demo mode it kept "Admins can refund orders".
  Screenshots: [gemini_01_questions.png](gemini_01_questions.png),
  [gemini_02_spec.png](gemini_02_spec.png).

Issues seen with the real model (not changed):

7. Questions end in a double period ("...specifications.. What should the requirement
   be?"). The text is built in `src/specpipe/gapcheck.py:109` from an issue that already
   ends with a period. Legacy v1 code, so left alone.
8. Two critic lines contradict each other: NFR-4 "within 2 seconds ... 100 concurrent
   users" and NFR-5 "... 500 concurrent users". The v1 pipeline does not merge or flag
   them.
9. Analyze takes about 2 minutes with only a spinner. A progress note ("drafting",
   "critic 1/3"...) would help in a live demo.

## Narrated demo video (30 Nov 2026)

[ReqHQ_demo_video.mp4](ReqHQ_demo_video.mp4), 1 min 57 s, 1920x1080, with voice-over,
subtitles and music (poster: [ReqHQ_demo_video_poster.jpg](ReqHQ_demo_video_poster.jpg)).
It walks through `app.py` on `Chaitanya` at `e6dc5ca` in demo mode with the
"Shopping app (demo)" sample: the three ways to start, Analyze (3 draft requirements,
4 critic findings, 2 questions), the critic cards with their "Caused by PRD" quotes, Q1
answered with "AES-256 at rest" and Q2 left as an open item, the final spec counters
(PRD 3, critics 3, answers 1, open items 1, untraced 0), search and the four exports.

The screens are redrawn from the app's own CSS, font and demo output rather than
screen-recorded, and visual cues are timed to the narration. The voice is the offline
Windows "Microsoft Heera" voice; the music and sound effects are synthesised (no
third-party audio).
