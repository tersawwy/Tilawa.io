# Can the pipeline detect a non-Hafs recitation? (measured 2026-12-12)

Setup: everyayah.com per-ayah audio concatenated into clips, run through the real `build_timed_words` on 5 passages
(1:1–7, 2:1–5, 18:1–5, 36:1–5, 55:1–7). Hafs: Alafasy, Husary, Abdul Basit Murattal, Minshawy (20 runs).
Warsh: Ibrahim Al-Dosary, Yassin Al-Jazaery, Abdul Basit Warsh (15 runs). Text used: the bundled Hafs text.

| Signal | Hafs (20 runs) | Warsh (15 runs) | Separates them? |
|---|---|---|---|
| Surah detection score | 0.73–0.95, median 0.84 | 0.69–0.96, median 0.77 | No, ranges overlap (Warsh Al-Jazaery 1:1–7 scored 0.96) |
| Mean alignment confidence | −1.37 … −0.57, median −0.95 | −1.27 … −0.39, median −0.71 | No, overlap |
| Aligned words ÷ words in the recited ayahs | 1.00 in 19 runs, 1.04 in one | not 1.00 in 9 of 15 (0.86–1.59) | Only when the clip is whole ayahs and the expected count is known; the real pipeline doesn't know it, and clips cut mid-ayah or with real repeats break it |

Detection always found the right surah for both groups. Alignment kept working on Warsh, with no estimated-timing
fallbacks; the Warsh differences are small enough that the output looks normal, which is the danger.

**Conclusion:** no measured signal flags Warsh reliably, so none is implemented. A guess would warn on good Hafs
videos or stay silent on bad ones. The QA report and README state the limit instead. A real detector would need
reading-specific word lists (a Warsh text and a word-level comparison against it), which is future work.
