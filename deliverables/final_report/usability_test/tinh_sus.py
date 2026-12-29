"""Tính task success và SUS từ ket_qua.csv, rồi ghi mục cho Chương 9 (overleaf/chapters/pilot_results.tex).

Chạy:  python tinh_sus.py            (dùng ket_qua.csv cạnh file này)
Dòng để trống hoàn toàn được bỏ qua; dòng điền dở hoặc người không đồng ý thì dừng và báo lỗi.
"""
import csv
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "ket_qua.csv"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE.parent / "overleaf" / "chapters" / "pilot_results.tex"
TASKS = [f"T{i}" for i in range(1, 6)]
QS = [f"Q{i}" for i in range(1, 11)]


def sus(answers):
    return 2.5 * sum(a - 1 if i % 2 == 0 else 5 - a for i, a in enumerate(answers))


people = []
with SRC.open(encoding="utf-8-sig", newline="") as f:
    for row in csv.DictReader(f):
        need = TASKS + QS  # số giây không bắt buộc
        if not any((row[k] or "").strip() for k in need):
            continue
        missing = [k for k in need if not (row[k] or "").strip()]
        if missing:
            sys.exit(f"{row['ma']}: còn thiếu {', '.join(missing)}")
        if row["dong_y"].strip().lower() not in ("co", "có", "yes", "1"):
            sys.exit(f"{row['ma']}: cột dong_y phải là 'co' thì mới được đưa vào báo cáo")
        done = [int(row[t]) for t in TASKS]
        secs = [float(row[t + "_giay"]) if (row[t + "_giay"] or "").strip() else None for t in TASKS]
        ans = [int(row[q]) for q in QS]
        if any(d not in (0, 1) for d in done) or any(a not in range(1, 6) for a in ans) or any(s is not None and s <= 0 for s in secs):
            sys.exit(f"{row['ma']}: T phải là 0/1, Q từ 1 đến 5, số giây (nếu ghi) lớn hơn 0")
        people.append((row["ma"].strip(), done, secs, sus(ans)))
if not people:
    sys.exit("Chưa có người thử nào được điền.")

n = len(people)
ok = sum(sum(p[1]) for p in people)
rate = 100 * ok / (n * 5)
scores = [p[3] for p in people]
mean = st.mean(scores)
def median(i):
    times = [p[2][i] for p in people if p[2][i] is not None]
    return f"{st.median(times):.0f}" if times else "not recorded"


names = ["Register and set a goal", "Generate and accept a menu", "Record a meal by photo", "Record a meal with the AI coach", "Find remaining calories"]
timed = any(t is not None for p in people for t in p[2])
rows = "".join(f"{name} & {sum(p[1][i] for p in people)}/{n}" + (f" & {median(i)}" if timed else "") + "\\\\\n" for i, name in enumerate(names))
cols = "lcc" if timed else "lc"
htime = r" & \textbf{Median time (s)}" if timed else ""
dash = " & --" if timed else ""
srows = "".join(f"{p[0]} & {sum(p[1])}/5 & {p[3]:.1f}\\\\\n" for p in people)
small = " With fewer than five participants these figures are indicative only." if n < 5 else ""
OUT.write_text(rf"""\subsection{{Task success and System Usability Scale}}
{n} participants each tried five tasks without help and then filled in the System Usability Scale (Appendix~\ref{{app:sus}}).{small}
Table~\ref{{tab:tasks}} gives the task results and Table~\ref{{tab:sus}} the scores.
\begin{{table}}[H]\centering\small
\caption{{Task success (target at least 80\%)}}\label{{tab:tasks}}
\begin{{tabular}}{{{cols}}}
\toprule \textbf{{Task}} & \textbf{{Completed}}{htime}\\\midrule
{rows}\midrule Overall & {ok}/{n * 5} ({rate:.0f}\%){dash}\\
\bottomrule
\end{{tabular}}
\end{{table}}
\begin{{table}}[H]\centering\small
\caption{{System Usability Scale scores (threshold 68)}}\label{{tab:sus}}
\begin{{tabular}}{{lcc}}
\toprule \textbf{{Participant}} & \textbf{{Tasks done}} & \textbf{{SUS}}\\\midrule
{srows}\midrule Mean (range) & -- & {mean:.1f} ({min(scores):.1f}--{max(scores):.1f})\\
\bottomrule
\end{{tabular}}
\end{{table}}
""", encoding="utf-8")
print(f"{n} người | task success {rate:.0f}% ({'ĐẠT' if rate >= 80 else 'CHƯA ĐẠT'} 80%) | SUS {mean:.1f} ({'ĐẠT' if mean >= 68 else 'CHƯA ĐẠT'} 68)")
print("Đã ghi", OUT)
