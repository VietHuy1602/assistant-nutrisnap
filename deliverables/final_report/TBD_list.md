# NutriSnap Final Report - pre-submission notes

No `[TBD]` markers remain in the report.

## Facts a human should know / verify before submitting
1. Front-end tests (813 tests / 86 files) are cited from `docs/tai_lieu_hieu_app/03_QA_QC_Kiem_thu.pdf`; they were not re-run (Table 3, TC22). Run `npm test` and update the number if you want it verified.
2. Back-end: 572 passed, 4 skipped, 0 failed was really run for this report.
3. Evaluation numbers (Tables 4-5) are from the mock LLM client / local SQLite; the report says so explicitly.
4. Table 1 Task/Contribution come from the team sheet (all 100%).
5. Table 6 (AI usage) contains representative rows of `docs/ai_use_log.md`; each member should check their own rows.
6. Diagrams are TikZ (sources in `figures/src`, rebuild with `sh build_figures.sh`).
7. Page count is 22.
