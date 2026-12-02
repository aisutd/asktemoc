# Pages that held two degrees, split 2026-12-02

Found by the retrieval owner while debugging Q34 (PR #17 comment, `backend/eval/README.md` section 9): nine catalog
`requirements.txt` files held two programs under the first program's name, so the second had no document of its own and the
first matched questions about both (`bachelor_of_arts_in_chemistry` took 5 of the top 6 chunks for Q34).

| Page (first program, keeps its name) | New document |
|---|---|
| bachelor_of_arts_in_{biology, chemistry, economics, interdisciplinary_studies, international_political_economy, mathematics, physics} | bachelor_of_science_in_<same subject>/requirements |
| bs_in_education_4_8_{mathematics, science} (Education school option) | bs_in_education_4_8_<subject>_uteach/requirements (UTeach option) |

The two certificate pages in the earlier list of 11 are not in this set on `main`.

**How:** `degree_sections()` in `app/services/scrapers/content.py` (and the same rule in `corpus_prep.py`, kept in step by a test)
cuts a page at its "Degree Requirements (" headings; each document gets the page's introduction plus its own section.
`scripts/split_combined_degrees.py --apply` wrote the change to Neon through the re-scrape's change path (9 documents changed,
9 new, 1,909 live documents). The catalog was not re-fetched: the undergraduate catalog links cannot be read by the re-scrape
(0 links found), so it used the stored pages, which match the database. The weekly re-scrape applies the same rule.

**Result:** Q34 now ranks the BS Biochemistry page first and the BS Chemistry page is its own document. Retrieval on the 55
questions is otherwise unchanged (dense Recall@1 0.448, @5 0.836). Duplicate audit: 0 hard failures. Report:
`backend/eval/results/retrieval_eval_2026-12-02_after_degree_split.md`.

**Still open:** `check_git_matches_neon` reports 3 files that differ
(`ba_in_literature_spanish_concentration`, `bs_in_finance_and_economics_double_major`,
`bs_in_global_business_and_supply_chain_management_and_analytics_double_major`); not caused by this change, not yet looked at.
