# NutriSnap final deck: gaps to fill before the defense

The deck describes **feature/coach-goals @ e0c7150** as the final product. Every number below was measured on 2026-12-08.
Anything not measured shows as **TBD** in the deck. Nothing was invented.

## 1. Missing numbers (TBD in the deck)

| Where | What is missing | Why | How to get it |
|---|---|---|---|
| Not in the deck | Photo recognition latency | Feature retired; the old W3 latency run used a mock AI | Only if vision comes back: run a timed benchmark on real photos |
| Not in the deck | Recognition accuracy | All 100 rows of the old vision benchmark were still pending (no weighed ground truth) | Weighed-meal benchmark (future work) |
| Slide 43 | Server data retention period | No retention period is defined in `docs/data_governance_policy.md` or the code (only drafts: 7 days) | Team decision, then add it to the policy |

**Measured numbers used** (sources are listed per slide in `deliverables/sources.docx`, no longer on the slides):
- Tests: backend `pytest` **572 passed, 4 skipped**; frontend `vitest` **828 tests in 91 files**, all pass.
- API server time (`deliverables/final/latency_final_results.csv`, n = 30 each, in-process, local PC). Median values: login 173 ms (bcrypt), meal preview 4.9 ms, meal confirm 4.9 ms, dashboard 9.1 ms, food search 3.0 ms.
- AI chat, 50 questions (`chat_eval_keyword_results.csv`, `chat_eval_live_results.csv`):
  - Keyword path: right tool 50/50, numbers verified 43/50 (86%), safety 8/8, average 1.1 s.
  - Live Gemini: right tool 46/50, numbers verified 49/50 (98%), safety 8/8, median 3.3 s, p95 17.9 s over the 43 questions that passed the input guard (the other 7 are blocked in about 0 ms and never reach Gemini).
  - Two live requests took 139 s and 232 s. That is why the deck shows the median, not the mean.
- The keyword path's average latency on this run (1.1 s) is higher than the 0.36 s on the earlier main-branch run. The PC was busy, so treat it as a rough figure.

## 2. Placeholders you must fill

- Slide 1: `[Date]`.
- Slide 2 is filled in (names and student IDs, no roles).
- Slide 51: insert the demo video into the dashed frame (Insert → Video → This Device).
- Script: one presenter, Nguyễn Trần Minh Đức (updated 2026-12-15).

## 3. Screenshots

All 18 screens in `deliverables/final/screens/` are **real** captures of the final build (local test account, phone size 400 px @2x). No mock screens.
- **Google sign-in button is not shown.** Google login needs `GOOGLE_CLIENT_IDS` / a Google client ID, which the local test setup does not have. If you want it on screen, send me a screenshot from a build with Google configured.
- The app UI is Vietnamese (the real app). The slide text explains each screen in English.
- **Mascot crop:** the app logo is the same camera character as the crochet mascots. To keep the gift a surprise, I cropped the app header and logo out of every screenshot. The title and closing slides use a camera-and-leaf icon instead of the logo. Want the real logo on the title slide? Send `deliverables/assets/app_logo.png` back to me and I'll add it, knowing it shows the mascot.
- Not used: the Gifts page (it showed "could not load the gift list" in the local setup) and the weekly recap page (it shows the mascot). New on 2026-12-15: the Meal plan and Friends screens, cropped so the mascot does not show.

## 4. Features I could not confirm as live (for your Q&A; not shown in the deck since 2026-12-15)

| Feature from the brief | Status in final build | Evidence |
|---|---|---|
| AI photo recognition | **Retired** (built in W3–W6) | Removed in commit 82d902c. Capture is now one photo per meal plus grams per dish (9749db5) |
| Voice/text correction | **Retired** | `src/ai/voice_modifier.py` + `src/backend/services/voice_modifier.py` still exist, but no router or UI uses them |
| Manual entry | **Replaced** | `/log-meal` page removed in 91f856c. You now enter grams in the photo checklist |
| Offline mode | **Partial** | Connection banner + encrypted IndexedDB draft store (7-day TTL), but autosave is not wired to any page |
| Meal & shopping reminders, Health Connect | **Android only** | `@capacitor/local-notifications` and Health Connect run only on the native app |
| Progress analytics | Live, inside the dashboard and roadmap (weight trend); `/progress` redirects to `/` | `App.tsx` |
| Account deletion | Admin-only (`DELETE /admin/users/{id}`, cascade). No self-service delete | `admin_router.py` |

## 5. Things the brief listed that no longer exist in the repo

- `scripts/benchmark_w3_latency.py` and `evaluate_benchmark_vision.py` were deleted with the vision feature (recover with `git show 82d902c^:<path>`). The deck uses the new benchmarks in `deliverables/final/` instead.

## 6. Found on 2026-12-15 while checking the code

- **The old deck said "no user ID to AI". That was wrong and is fixed.** The AI system prompt (`src/ai/orchestrator.py`, `build_system_instruction`) includes the username, user ID, age, gender, height, weight, goal and budget. The ID cannot be used to switch users, because tools read the user from the session. Slide 38 lists this openly, and the Q&A has an answer for it. Removing the name and ID from the prompt would close the point.
- **No consent screen found.** `docs/data_governance_policy.md` says users must agree before they start, but a search of the frontend pages and components found no such screen. Slide 43 therefore only says "A meal is saved only after you confirm".
- Slide 10: the menu in the screenshot costs about 128k VND, above the 60k VND default daily budget. The deck only says goal and budget "shape the menu". Do not promise that a plan always fits the budget.
- Removed from the slides on request: retired features, the four Gemini misses, and the two slow Gemini replies (139 s and 232 s). The facts stay in this file and in the script's Q&A, in case a lecturer asks.
- **Origin check is missing on 6 of 52 write routes** (checked by listing every route's dependencies, 2026-12-15). Two of them change data: `POST /api/v1/meals/log` and `DELETE /api/v1/meals/{meal_id}`. The others are food-swap, calorie-stability, recipe "ask" and verify-guardrail. `SameSite=Lax` still gives some protection. The old deck said "Origin check on every write", so slide 38 now says "SameSite cookie and origin check".
- **The "dangerous input" filter (SQL, scripts) is only used by the `/security/verify-guardrail` test route**, not by the real app routes. The old slide claimed it for all input. It now lists the 2,000-character limit on chat messages instead. Chat messages are still checked by the AI input guard.
