# 4. Build plan

Each step ends with a check that can fail.

1. **Engine: dieline.** Generators for RSC, mailer, tuck-end; sheet layout. Check: the 312 × 226 × 52 mailer blank fits one-up on a 23 × 25 in sheet; lengths are positive and closed.
2. **Engine: pricing.** Rate card defaults, board build, routing, quantity breaks, feasibility, freight, calibration. Check: the demo litho factory reproduces the real itemised quote (box, printing, lamination, die, plates) within ±10% at 1,000 / 5,000 / 10,000.
3. **Engine: spec and chat.** Field schema, suggestions, question order, options, rule parser, OpenAI merge. Check: a scripted no-key conversation reaches "ready to quote"; free text like "25x18x8 cm, 1000 pcs, 2 colour" fills three fields.
4. **Backend server and store.** Routes, SQLite, uploads, seed factories, `.env`, CA bundle. Check: API smoke test creates a brief, chats, submits, gets quotes, approves one.
5. **Shared UI.** Tokens, 3D box viewer (drag to rotate, logo on lid, colours), dieline renderer, quote breakdown.
6. **Brand studio.** Chat with options widgets and image upload, studio tabs, estimate, quotes with polling.
7. **Factory workspace.** Rate-card stepper with localStorage autosave and live sample quote, publish, inbox and quote review, calibration.
8. **Console and landing page.**
9. **Verification.** Unit tests, API smoke test, headless-browser screenshots of each surface at desktop and phone width, then a code review pass.
10. **Hand-over.** README with run steps; ask for the OpenAI key; run one live chat turn with an image.
