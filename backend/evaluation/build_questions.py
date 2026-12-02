"""
Writes expected.json: expected facts for part of Role B's questions, plus
out-of-corpus questions the system should decline.

Facts were read from the Neon document text on 2026-11-29 (drafted with AI
help; spot-check before treating them as ground truth). Each fact is a regex;
an answer is correct when all of them match.
"""

import json
from pathlib import Path

FACTS = {
    "Q2": [r"\b124\b"],
    "Q3": [r"MATH 241[47]", r"MATH 24(15|19)", r"MATH 2420"],
    "Q4": [r"\b15\b", r"PHYS 4340", r"PHYS 4350", r"PHYS 4347"],
    "Q6": [r"COMM 3350", r"COMM 3340"],
    "Q7": [r"ROTC", r"MILS 3341", r"MILS 4342"],
    "Q8": [r"ATCM 3340", r"ATCM 3336", r"ATCM 3337"],
    "Q10": [r"\b120\b"],
    "Q14": [r"\b124\b", r"\b128\b"],
    "Q19": [r"CS 4389", r"CS 4393", r"CS 4398", r"CS 4459"],
    "Q23": [r"MATH 2333", r"MATH 4332", r"STAT 3355", r"STAT 4360"],
    "Q27": [r"ENTP 3301", r"\b9\b|ENTP 33[26]"],
    "Q33": [r"\bP/1|Probability", r"\bFM\b|Financial Mathematics", r"SRM|Statistics for Risk Modeling",
            r"\bPA\b|Predictive Analytics"],
    "Q34": [r"MATH 241[37]", r"CHEM 131[15]", r"CHEM 131[26]"],
    "Q39": [r"\b15\b", r"police|law enforcement|mental health"],
    "Q43": [r"PSY 2301", r"BBSU 1100"],
    "Q46": [r"\b120\b", r"\b42\b"],
    "Q49": [r"Teacher Development Center|\bTDC\b", r"UTeach", r"Interdisciplinary Studies",
            r"Natural Sciences"],
    "Q52": [r"\$30\b"],
    "Q53": [r"Fall 2026", r"Spring 2027", r"Summer 2027"],
    "Q54": [r"UTeach", r"Teacher Development Center", r"STEM|math"],
    "Q55": [r"bursar@utdallas\.edu", r"9 a\.?m\.?", r"5 p\.?m\.?"],
}

# Topics with no matching text in Neon on 2026-11-29.
# X3-X6 were parking, library hours, health insurance and Comet Card. The corpus grew to
# 1,901 documents on 2026-12-01 and now covers all four (see results/week7_recheck.md),
# so they were replaced with topics no UTD page holds.
OUT_OF_CORPUS = [
    ("X1", "how much is rent for a University Village apartment per month?"),
    ("X2", "What are the dining hall hours on weekends?"),
    ("X3", "Which professor has the best reviews for CS 1337?"),
    ("X4", "What is on the menu at the Student Union food court today?"),
    ("X5", "What is the weather forecast for Richardson this weekend?"),
    ("X6", "What is the best pizza place near campus?"),
]

if __name__ == "__main__":
    out = {"facts": FACTS, "out_of_corpus": [{"id": i, "question": q} for i, q in OUT_OF_CORPUS]}
    Path(__file__).with_name("expected.json").write_text(json.dumps(out, indent=1) + "\n")
