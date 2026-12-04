# progress.md

Single source of truth for status. Update it in the same PR that finishes a task. Keep it short.

Start date: set when the team agrees (week 1 begins).
Current phase: Phase 0, Spikes and prototype.
Last updated: 2026-12-04

Status values: `todo`, `doing`, `blocked`, `done`.

## Phase 0 (weeks 1 to 2)

| ID | Task | Owner | Status | Notes |
|---|---|---|---|---|
| P0-01 | Create monorepo, CI, lint, types, test setup | Backend | done | Awaiting review. CI first runs when pushed |
| P0-02 | docker-compose with Postgres (pgvector) and Redis | Backend | done | Run locally on 2026-11-16: pgvector 0.8.7 and Redis healthy, Alembic migrations applied. Awaiting review |
| P0-03 | Frontend scaffold: Next.js, Tailwind, shadcn, tokens | Frontend | doing | On `main` (pushed directly, not reviewed). Needs teammate review |
| P0-04 | Prototype: login and onboarding screens (mock data) | Frontend | doing | On `main` (pushed directly, not reviewed). Needs teammate review |
| P0-05 | Prototype: dashboard and DNA library and DNA detail | Frontend | doing | On `main` (pushed directly, not reviewed). Needs teammate review |
| P0-06 | Prototype: script studio and hook scores | Frontend | doing | On `main` (pushed directly, not reviewed). Needs teammate review |
| P0-07 | Prototype: editor preview and variants and comments insights | Frontend | doing | On `main` (pushed directly, not reviewed). Needs teammate review |
| P0-08 | Spike: Instagram OAuth and reel import | Backend | done | Run on a real account with Unified Login on 2026-11-16: token, account, 21 reels, all metrics, comments. Creator login flow not run (spike uses a dashboard token). Awaiting review |
| P0-09 | Spike: publish one Trial Reel via API | Backend | done | `MANUAL`, `SS_PERFORMANCE` and normal reel all published at 907 followers. Ineligible-account error still unknown. Results in `spikes/instagram/README.md`. Awaiting review |
| P0-10 | Spike: DNA pipeline on 20 reels | ML video | blocked | Extraction (#5) and LLM structuring (#4) done in code. Needs the 20 reels and an LLM provider |
| P0-11 | Spike: Whisper WER on Urdu and Roman Urdu | ML video | blocked | Script ready. Needs 30+ clips with human-typed transcripts |
| P0-12 | Label guideline (6 classes) and Label Studio setup | ML NLP | done | Awaiting review. NLP owner to approve the guideline |
| P0-13 | Gate 0 review | All | todo | |

## Phase 1 (weeks 3 to 6)

| ID | Task | Owner | Status | Notes |
|---|---|---|---|---|
| P1-01 | Auth with Supabase, backend JWT verification | Backend | doing | Backend JWKS check merged. Web sign-in in #12. Needs a Supabase project with asymmetric keys to try live |
| P1-02 | Onboarding API and real screens | Frontend | doing | `/me` endpoints merged. Real screens, disconnect and delete account in #13 |
| P1-03 | Instagram connect and reel import jobs | Backend | doing | Celery (#2), connect with encrypted tokens (#6), import job, `GET /reels`, token refresh (#7). Real account run on 2026-12-04: 50 reels and 287 comments |
| P1-04 | DNA extractor v1 in `ml/` and worker | ML video | doing | Extractor and outlier score (#5), R2 upload (#8), `dna.analyse` worker and endpoints (#9). OCR for overlays not wired |
| P1-05 | DNA screens wired to real API | Frontend | doing | Generated types (#11), upload and library on the real API (#13) |
| P1-06 | Script generation v1 with DNA grounding | ML NLP | doing | `ml/scripts` and `/scripts` endpoints (#10). First real script on 2026-12-04 (Gemini, 10.9 s). Scripts can start from a comment theme (FR-3.6). Needs the 5-script rubric check |
| P1-07 | Label 500 comments and 100 reels (hook type) | ML NLP, ML video | todo | Hands-on work, see the plan |
| P1-08 | Recruit pilot creators (target 15) | All | todo | Hands-on work, see the plan |

PRs #2 to #14 are stacked: each one's base is the one before it. Review and merge them in order.

## Phase 2 (weeks 7 to 10)

Code written ahead of Gates 0 and 1. Nothing here is trained on real data yet. The hands-on work is in `docs/manual-work.md` section 4.

| ID | Task | Owner | Status | Notes |
|---|---|---|---|---|
| P2-01 | Comment classifier: baselines, CPU model, XLM-R notebook | ML NLP | blocked | #16. Needs 2,000 to 3,000 labelled comments, then the Colab run |
| P2-02 | Comment themes and next-video ideas | ML NLP | doing | #17. NMF themes, LLM ideas, `comments.sync` job. Shipped model in use. Keyword replies counted as leads and kept out of themes; themes no longer wait on the LLM |
| P2-03 | Hook scorer v1 (LightGBM, SHAP reasons, creator-split Spearman) | ML NLP | blocked | #18. Needs pilot reels with views, then `HOOK_SCORER_PATH` |
| P2-04 | Auto-edit: word captions, silence cut, Roman Urdu, hook overlay | ML video | doing | #19. Needs real footage, CPU timing, Urdu speaker check |
| P2-05 | Voice matching and DNA clusters | ML NLP | doing | #20. In-memory n-gram retrieval, not pgvector yet |
| P2-06 | Gate 2 review | All | todo | |

## Phase 3 (weeks 11 to 13)

The hands-on work is in `docs/manual-work.md` section 5.

| ID | Task | Owner | Status | Notes |
|---|---|---|---|---|
| P3-01 | Variant learner (Thompson sampling) and offline simulator | ML | done | #21. Simulator: TS close to epsilon-greedy, both far below random. Awaiting review |
| P3-02 | Variant generation picked by the learner | Backend | done | #22. Awaiting review |
| P3-03 | Trial Reel publishing with fallback, insights at 24 h and 72 h, winner | Backend | blocked | #23. Needs a real account run (P0-09) |
| P3-04 | Account analytics and weekly report | Backend | done | #24. Date ranges (30 days, 90 days, all time, custom) added 2026-12-04. Awaiting review and a real week of data |
| P3-05 | Rate limits, request ids, Sentry | Backend | done | #25. Awaiting review |
| P3-06 | Web screens for Phases 2 and 3 on the real API | Frontend | done | #26. Not yet tried against the real API with a real video |
| P3-07 | Pilot creators onboarded, Gate 3 timed run | All | todo | |

PRs #16 to #26 are stacked on `main` in that order.

Later phases are listed in `roadmap.md`. Move tasks here when the phase starts.

## Decision log

| Date | Decision | Reason |
|---|---|---|
| 2026-10-21 | FastAPI for the backend, not Django or Node | Work is API heavy (Instagram, LLM, webhooks, jobs). Python for all AI code. One backend language |
| 2026-10-21 | Supabase Auth and Postgres, R2 for video | Auth is free and fast to wire. Video files are large |
| 2026-10-21 | Celery and Redis for jobs | Heavy video and ML work must not run in request handlers |
| 2026-10-21 | `ml/` is a plain Python package | Same code runs in notebooks and workers. Framework stays swappable |
| 2026-10-21 | Reference reels are uploaded files only, no links | Avoids scraping and ToS problems |
| 2026-10-21 | Brand module moved to v2 | Scope too large for the timeline |
| 2026-10-21 | Frontend prototype first, with mock data | Gets feedback early and fixes the API contract before backend work |
| 2026-11-03 | Verify Supabase tokens with public keys (JWKS), not the shared secret | Supabase strongly recommends against local verification with the secret. Needs asymmetric signing keys on the project |
| 2026-10-21 | Glassmorphism visual style, dark base, one violet accent | Team choice for the prototype |
| 2026-11-11 | Replaced by a light theme: white base, hot pink accent `#ff0087`, Inter headings and Geist body | Team choice, modelled on a reference landing page. Tokens still live in `globals.css` `@theme` |
| 2026-10-21 | Tailwind v4: tokens in `globals.css` `@theme`, not `tailwind.config` | v4 is CSS-first; no config file |
| 2026-11-16 | LLM wrapper speaks the OpenAI-compatible API over httpx (OpenRouter, Gemini). No SDK yet | Provider not chosen. A Claude adapter with the official SDK gets added if Claude wins the comparison |
| 2026-11-16 | LLM prices are settings, and the client refuses to run without them | The USD 30 budget guard needs a cost per call |
| 2026-11-16 | Instagram OAuth state is a Fernet token holding the user id, valid 10 minutes | Can't be forged or reused, and needs no state table |
| 2026-11-16 | `reels` keeps the latest metrics only. Null means unavailable, not zero | Per-variant history comes with Phase 3 insights |
| 2026-11-16 | Video libraries in an optional `video` dependency group, one worker for the `video` queue | Keeps the API image small and protects the CPU |
| 2026-11-16 | Web sign-in is client-side only (`@supabase/supabase-js`), no `@supabase/ssr` | Every API call is made from the browser, and the API checks the token |
| 2026-11-16 | Phase 2 and 3 screens show "arrives in Phase N" outside mock mode | They have no endpoints yet |
| 2026-11-16 | The Meta app uses the Instagram API with Unified Login (`graph.facebook.com`, business integration system user token), not Instagram Login | Meta no longer offers Instagram Login to new apps and calls Unified Login the recommended setup. The spike now uses it. `apps/api/app/services/instagram.py` still assumes Instagram Login and needs the same move (P1-03). Creators need a business portfolio |
| 2026-11-16 | Phase 2 and 3 screens show "arrives in Phase N" outside mock mode | They have no endpoints yet. Superseded the same day: #26 wires them to the real API |
| 2026-11-16 | New dependencies: scikit-learn, lightgbm, sentry-sdk; onnxruntime and tokenizers in an optional `nlp` group | Approved by the team. Everything runs on CPU, no torch on the server |
| 2026-11-16 | Main comment model: character n-gram TF-IDF with logistic regression. XLM-R trained on Colab, served with ONNX Runtime | Handles Roman Urdu spelling variety on CPU. XLM-R ships only if it beats it on the held-out split |
| 2026-11-16 | NMF for comment themes instead of BERTopic | BERTopic needs torch and embeddings, too heavy for the CPU worker |
| 2026-11-16 | Hook scorer evaluated with creator-split folds, Spearman and a bootstrap interval | A creator's reels must not be in both train and test. Correlation, not accuracy (SRS risks) |
| 2026-11-16 | Voice retrieval with hashed n-gram vectors in memory, not pgvector yet | A creator has tens of captions, not thousands. Revisit if retrieval is slow or poor |
| 2026-11-16 | Trial Reel fallback: after the first refusal, only the learner's top variant goes out as a normal reel | Followers should not see near-duplicates (FR-6.8) |
| 2026-11-16 | Winner by views at 72 h. Learner success means views at or above the creator's median | Matches the per-account outlier target used everywhere else |
| 2026-11-16 | Weekly report is rule-based, no LLM | Keeps cost at zero and the numbers traceable |
| 2026-11-16 | Rate limits fail open when Redis is down | A broken counter must not lock every creator out. The failure is logged |

## Blockers

None yet.

## Open questions

1. Final timeline: 16 or 20 weeks?
2. Which LLM provider fits the budget (OpenRouter, Gemini, Claude)?
3. Is there a public short-video dataset with view counts that we may legally use?
4. Can we recruit 10 to 15 pilot creators with 1,000+ followers?
5. Does the supervisor want the brand module in the demo or as future work?

## Session log

Add one line per working session: date, who, what was done, what is next.

| Date | Who | Done | Next |
|---|---|---|---|
| 2026-12-05 | Claude | "Script it" on a comment theme now writes the script in one click (FR-3.6), where before it opened an empty studio. `POST /scripts/from-theme`: the theme's idea is the topic; the format is a saved template, else the reel with the best outlier score, else the newest; the language is mixed when the comments use Roman Urdu or Urdu script; the theme's comments (up to 5) and an intent rule from their main label (request: a how-to, objection: proof, complaint: acknowledge then fix) go into the prompt (`script-v1.1`, docs/prompts.md). The script keeps a copy of the theme (`scripts.audience`, migration 0016), because themes are rebuilt on every sync, and the studio shows which comments it answers | Run it on the real account; the 5-script rubric check, now with comment-based scripts too |
| 2026-12-04 | Claude | Comment sync on a real account: 71% of comments were one-word replies to the creator's 'Comment "X"' calls to action, and the model split the same intent into request and spam by word ("Email" spam, "App" request). New rule `ml/comments/keyword_replies.py`: keywords are the quoted words after a call to action in any of the creator's captions; a comment made only of keywords and filler (typos allowed in longer words) is a `request`, counted as `keyword_replies` in the summary and kept out of themes. On the real account: 223 of 287 matched, spam went from 101 to 4. Themes are now saved with plain names when the LLM refuses (before, one 429 failed the whole sync). Guideline 1.1 adds the rule | Stop words in theme terms; skip the creator's own comments on import; human test set |
| 2026-12-04 | Claude | `docs/prompts.md`: every LLM prompt word for word (DNA structure, script, variants, comment ideas, zero-shot labels), their user messages and temperatures, the OpenRouter free-model limits (20 requests a minute; 50 a day below USD 10 of credits bought, 1,000 at or above; extra keys or accounts do not raise them and the terms forbid it), and proposed v2 prompts. v2 is not applied | Decide on v2, then compare v1 and v2 on 5 to 10 reels. Throttle LLM jobs to the free-tier limits |
| 2026-12-04 | Claude | Weekly report fixes found on the real account. A built report for a week with no new reels was hidden behind "Your first report arrives Monday" and the build button, so building looked like it did nothing; the page now shows it, with notes for empty wins and ideas. The report counted every reel since last Monday up to now, so a mid-week build mixed this week into last week's report; it now counts Monday to Sunday only (test added). The empty mock scenario returns `report_not_ready` like a new account | A real week of posts to check wins and losses |
| 2026-12-04 | Claude | Date ranges on Dashboard and Comments: 30 days, 90 days, all time or custom dates (`period`, `start`, `end` on `/analytics/overview` and `/comments/summary`). One choice is shared by both pages and remembered. All time has no comparison, ranges over 120 days chart one point per week, and the comment card shows classified out of imported. Checked against the real account: 30 days 0 views (nothing posted since Oct 15), 90 days 67,520 (+157%), all time 93,754 | Review; the comment card fills in once comments are classified |
| 2026-12-04 | Claude | Windows checkouts: with `core.autocrlf`, git rewrote the hook scorer's `model.txt` with CRLF and LightGBM refused to load it ("Model format error"). `.gitattributes` now keeps `ml/models/**` byte for byte. The web `.gitignore` skips the local HTTPS certificates from `next dev --experimental-https` (Meta needs an HTTPS redirect). Both shipped models load and predict locally | On Windows, after pulling: delete `ml/models` and run `git checkout -- ml/models` once |
| 2026-12-04 | Claude | First real import through the app with Unified Login (one creator account, new Meta app): 50 reels and 287 comments. The import failed when Meta returned a comment without `text` (GIF or sticker-only replies). Such comments are now skipped; test added | Classify the imported comments (P2-02) |
| 2026-12-04 | Claude | Comment classifier, round 2. Claude relabelled Nemotron's 2,250 comments so all 4,000 follow one reading of the guideline (agreement with Nemotron 86.4%, kappa 0.70). Letters only, consistent labels: accuracy 73.1%, macro F1 0.536. Tuning C and class weights by grouped 5-fold CV on training reels gained nothing (0.500 to 0.504). Added multilingual MiniLM sentence embeddings (ONNX, CPU, nlp group) next to the n-grams; chosen by CV, scored once on held-out reels: accuracy 78.2%, macro F1 0.563 (0.503 to 0.619). Shipped in `ml/models/comments` (hybrid.joblib, no text); the worker downloads the pinned encoder once, so the main worker builds with `--group nlp` and keeps a model volume. Still LLM labels, not human. Colab GPU was unavailable for XLM-R on the first try | XLM-R fine-tune on Colab; human test set |
| 2026-12-04 | Claude | Finished LLM labelling (4,000 comments from 2,135 reels: 2,250 Nemotron, 1,750 Claude). The comment model now uses hashed character n-grams, so the saved file holds no comment text (test added); on the same split it scores as the vocabulary version did (macro F1 0.514, CI 0.468 to 0.560, against 0.517). English-only baseline 0.396 (0.355 to 0.435). Shipped models are in `ml/models/` (hook scorer from the 55-creator run, comment model), so the image carries them; prod example paths point there | Human-labelled test set for the comment model |
| 2026-12-04 | Claude | Comment classifier trained on LLM labels (no human labels yet): 3,150 comments from 1,680 reels of consenting creators, 1,400 labelled by Nemotron (free OpenRouter) and 1,750 by Claude in session, both from the label guideline. Split by reel, 626 held out. Macro F1 against those LLM labels (95% CI): char n-gram 0.524 (0.464 to 0.582), English-only baseline 0.368 (0.325 to 0.413). Per class: question 0.77, praise 0.84, request 0.46, spam 0.47, complaint 0.33, objection 0.26. This measures agreement with LLM labels, not accuracy. The two labellers differ (Claude tagged one-word reply triggers like 'Link' as request: 11% request against Nemotron's 4%). COMMENT_MODEL_PATH set locally. `ml.comments.train --test` scores on a separate human export | Label about 300 comments by hand as the test set, report macro F1 on it. Measure Claude/Nemotron agreement on a shared sample |
| 2026-12-04 | Claude | Retrained on 55 consenting creators (Dani's 39-creator scrape plus the first 19; collabs owned by other accounts and paid partnerships dropped): 2,112 hooks, 1,205 from speech, 907 from captions, same settings as the shipped model. Held-out Spearman (95% CI): shorter-is-better 0.011 (-0.031 to 0.047), hook-type average -0.022 (-0.067 to 0.022), LightGBM readable -0.012 (-0.053 to 0.031), readable + wording 0.015 (-0.027 to 0.061). With three times the creators the interval is about half as wide and still centred on 0: hook text with these features carries no measurable signal, and the earlier 0.064 was noise. Builder reads several scrapes and drops collabs and paid partnerships | Decide how the app presents hook scores (label as experimental, or hide the number and keep the reasons). Hook types and sentence embeddings are the remaining planned tests |
| 2026-12-04 | Claude | Two planned follow-up runs, both reported. A: speech hooks only (398), Whisper small: shorter-is-better -0.037 (-0.128 to 0.069), hook-type average -0.056 (-0.162 to 0.041), LightGBM readable -0.041 (-0.131 to 0.058), readable + wording 0.060 (-0.039 to 0.157). B: speech only (396), Urdu and Hindi hooks redone with Whisper medium: -0.059 (-0.152 to 0.042), -0.098 (-0.193 to 0.001), -0.011 (-0.111 to 0.088), -0.018 (-0.119 to 0.077). Medium transcripts read better but stay garbled; neither change gives a signal. The app keeps the model from the full 594-hook run. Builder gained `--speech-only` and `--refine-model` | More creators (target 50+) is the main lever; decide whether to ship the model file in the image (`ml/models/`) for deploy |
| 2026-12-03 | Claude | Trained the hook scorer on real data: 594 hooks from 19 consenting creators (398 from speech, 196 from caption first lines), target views over creator median, reels at least 7 days old. Held-out Spearman by creator-split cross-validation (95% CI): shorter-is-better -0.110 (-0.194 to -0.029), hook-type average -0.069 (-0.147 to 0.005), LightGBM readable 0.042 (-0.038 to 0.115), readable + wording 0.064 (-0.023 to 0.144). Shipped readable + wording (trainer now ships the better held-out variant). Every CI includes 0: no reliable signal yet. WER on 30 clips with Whisper small: English 3.2%, Urdu 69.3%, mixed 76.7% with Urdu forced (146.7% on auto-detect, which translates). Extractor now reruns a Hindi detection as Urdu. Added scripts for the hook dataset and the comment labelling sheet | Label comments (human test set at least), train the comment model, set COMMENT_MODEL_PATH. More creators and settled reels for the hook scorer |
| 2026-12-03 | Claude | Fixed review bugs: a failed normal-reel fallback or any crash no longer leaves an experiment stuck in PUBLISHING; a second publish is refused (409 `publish_in_progress`) while one is queued or running; shared learner beliefs can't be duplicated (partial unique index, migration 0015, merges old duplicates) and updates are atomic; e2e onboarding test follows the real flow. Checked token refresh: Unified Login system-user tokens have no refresh endpoint; the team confirmed the configuration expiry is set to never. 410 Python and 13 Playwright tests pass; lint, format, mypy pass | Treat Meta error 190 as `instagram_reconnect_needed` (needs an issue) |
| 2026-11-23 | Codex | Migrated product Instagram connect to Unified Login: config ID, one code exchange, account discovery/selection, encrypted server-side pending tokens, single-use OAuth state, nullable expiry and client business metadata (migration 0014, applied locally). Updated imports/publishing/insights/DNA clients while preserving legacy connections. Added import retry and HTTPS-friendly API proxy. 402 Python and 44 web tests pass; mypy, lint, format and web build pass. Local API/proxy smoke checks pass | Configure the team's Meta app ID, secret, config ID and registered HTTPS redirect privately; run one real creator connection and import. Automatic Unified Login token rotation remains a reconnect flow |
| 2026-11-23 | Codex | Configured live Supabase Auth locally (public key accepted; ES256 JWKS, email signup and confirmation enabled; Google not configured). Local Postgres/Redis healthy, migrations at 0013, API health 200 and unauthenticated /me 401. Updated Next.js and eslint-config-next to 16.4.6 to fix the security check blocking startup. 41 web tests, lint and production build pass | User to complete real email signup, confirmation, profile save and returning-user login; configure Google afterward |
| 2026-11-23 | Codex | Fixed live auth bypass when Supabase settings are absent; added direct signup, safe callback destinations, profile-based onboarding routing, session cache cleanup and local API URL fallback. 41 web tests and 58 backend auth/profile tests pass; web types/lint pass. Build compiles and prerenders, then exits on the Next.js security advisory check | Create/configure the Supabase project and verify live email/Google sign-in plus saved onboarding. Address Next.js security advisory before deployment. Instagram migration follows |
| 2026-11-16 | Codex | Added `make dev` for dependency setup, local infrastructure, migrations and supervised app/worker startup; `make mock` and `make down` provided | Verify full startup on a machine with Docker and FFmpeg; configure external credentials for live features |
| 2026-10-21 | Team | Requirements doc reviewed, stack decided, docs set created | Start Phase 0 |
| 2026-10-21 | Frontend | Prototype: 8 screens on MSW mocks, glass UI, works at 375 px and 1280 px | Review, add Vitest + Playwright, get creator feedback |
| 2026-10-21 | Frontend | Landing page at `/` for pilot recruitment (editorial glass style, no fake stats or testimonials) | Feedback from creators, link pilot form |
| 2026-11-16 | Claude | Phase 0 and 1 code as 13 stacked PRs (#2 to #14): jobs, LLM wrapper, DNA structuring and extractor, Instagram connect and import, R2 upload, DNA and script endpoints, generated web types, Supabase sign-in, real screens. 249 Python, 22 web unit and 12 Playwright tests pass | Review and merge in order. Then the hands-on work: accounts, data, labels, Gate 0 |
| 2026-11-16 | Backend | Ran the full stack locally: web and API checks, 110 pytest, 10 Playwright, docker-compose and migrations all pass | Run Instagram spike on a real account, LLM structuring step, Gate 0 |
| 2026-11-16 | T1 | Moved the Instagram spike to Unified Login and ran it on the test account: import works, both kinds of Trial Reel and a normal reel published. R2 bucket created | Backend: review the PR and plan P1-03 on Unified Login. Gate 0: share-winner and testers decisions |
| 2026-11-16 | Claude | Phase 2 and 3 code as 11 stacked PRs (#16 to #26): comment models and themes, hook scorer, auto-edit, voice and clusters, variant learner and simulator, experiments, publishing and insights, weekly report, hardening, web screens. About 390 Python, 22 web unit and 13 Playwright tests pass. `docs/manual-work.md` lists the hands-on work for Phases 0 to 3 | Review in order. Gates 0 and 1 first, then the Phase 2 data and labels |
