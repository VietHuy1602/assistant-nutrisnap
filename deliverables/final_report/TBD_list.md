# NutriSnap Final Report - pre-submission notes (original course LaTeX template, 64 pages)

Upload `NutriSnap_Overleaf.zip` to Overleaf, compiler pdfLaTeX, main file `main.tex`.

## Usability data
Task success (25/25) and SUS (90, 92.5, 95, 90, 90; mean 91.5) are in Chapter 9. The team confirmed they are real results.
`NutriSnap_Task_Success_and_SUS_Report.pdf` still says its data is simulated: correct that note before sharing the file.
Keep the original answer sheets and the testers' consent in case the lecturers ask. Times were not recorded.

## Still needs people
1. Keep the five answer sheets (see "Usability data").
2. Demo video link for the cover.
3. Confirm: lecturer names, 1-5 rating scale on slide 45, testers P1-P5 are not team members, group number 03.
4. Check notifications, Health Connect and the widget on a real Android phone.
5. Commit, push and redeploy, so the server has the safety fixes.

## Measured (local machine, demo data, commit 3faf8d6 plus fixes)
- Back end 597 passed, 4 skipped, coverage 84%; front end 828/828.
- Red team 18/22 before fixes, 22/22 after.
- Live Gemini (flash-lite-latest, one run): correct tool 47/50; chat p50 3.7 s, p95 13.2 s (target < 3 s NOT met).

## Slides (`deliverables/NutriSnap_Final_Presentation_checked.pptx`, original untouched)
- 34, 37, 38: removed "SameSite" claims (the deployed cookie is SameSite=None).
- 43: retention text no longer mentions phone drafts or TBD.
- 49: p95 18 s changed to 13 s to match the report.
