
import csv
import json
import re
from pathlib import Path

STATE_FILE = Path("policy_state.json")
TEXT_DIR = Path("document_text")
OUTPUT_FILE = Path("legal_references.csv")

SECTION_NUMBER = r"\d{3,6}(?:\.\d+)?(?!\d|\.\d)"

SECTION_RANGE = (
    rf"{SECTION_NUMBER}"
    rf"(?:\s*[-–—]\s*{SECTION_NUMBER})?"
)

SECTION_LIST = (
    rf"{SECTION_RANGE}"
    rf"(?:\s*(?:,\s*(?:and\s+)?|and\s+|&\s*)"
    rf"{SECTION_RANGE})*"
)

CITATION_PREFIX = (
    r"\s*,?\s*"
    r"(?:§{1,2}|sections?\b|secs?\.?)?\s*"
)

PATTERNS = [
    (
        "Education Code",
        re.compile(
            r"\b(?:California\s+)?"
            r"(?:Education|Ed\.?)\s+Code\b"
            + CITATION_PREFIX
            + rf"({SECTION_LIST})",
            re.IGNORECASE,
        ),
    ),
    (
        "Title 5",
        re.compile(
            r"\b(?:Title\s*5(?:\s*,?\s*CCR)?|"
            r"5\s*CCR|"
            r"tit\.?\s*5)\b"
            + CITATION_PREFIX
            + rf"({SECTION_LIST})",
            re.IGNORECASE,
        ),
    ),
]


def expand_sections(citation):
    sections = []

    for item in re.finditer(SECTION_RANGE, citation):
        numbers = re.findall(
            SECTION_NUMBER,
            item.group(0)
        )

        if len(numbers) == 2:
            start, end = numbers

            if start.isdigit() and end.isdigit():
                first = int(start)
                last = int(end)

                if 0 <= last - first <= 500:
                    sections.extend(
                        str(n)
                        for n in range(first, last + 1)
                    )
                    continue

        sections.extend(numbers)

    return list(dict.fromkeys(sections))


def build_legal_url(reference_type, section):
    if reference_type == "Education Code":
        return (
            "https://leginfo.legislature.ca.gov/"
            "faces/codes_displaySection.xhtml?"
            f"sectionNum={section}&lawCode=EDC"
        )

    return (
        "https://www.law.cornell.edu/"
        "regulations/california/"
        f"5-CCR-{section}"
    )


def main():
    state = json.loads(
        STATE_FILE.read_text(encoding="utf-8")
    )

    rows = []

    for key, document in sorted(state.items()):
        path = TEXT_DIR / f"{key}.txt"

        if not path.exists():
            continue

        raw_text = path.read_text(
            encoding="utf-8",
            errors="replace"
        )

        text = " ".join(raw_text.split())

        references = {}

        for reference_type, pattern in PATTERNS:
            for match in pattern.finditer(text):

                sections = expand_sections(
                    match.group(1)
                )

                citation_text = match.group(0)

                excerpt = text[
                    max(0, match.start() - 100):
                    min(len(text), match.end() + 150)
                ].strip()

                for section in sections:

                    reference_key = (
                        reference_type,
                        section
                    )

                    if reference_key not in references:
                        references[reference_key] = {
                            "citations": [],
                            "excerpts": [],
                        }

                    entry = references[reference_key]

                    if citation_text not in entry["citations"]:
                        entry["citations"].append(
                            citation_text
                        )

                    if excerpt not in entry["excerpts"]:
                        entry["excerpts"].append(
                            excerpt
                        )

        for reference_key, entry in references.items():

            reference_type, section = reference_key

            legal_url = build_legal_url(
                reference_type,
                section
            )

            rows.append([
                key,
                document.get("document_number", ""),
                document.get("document_type", ""),
                document.get("title", ""),
                reference_type,
                section,
                " | ".join(entry["citations"]),
                " ... | ... ".join(entry["excerpts"]),
                legal_url,
                document.get("url", ""),
            ])

    with OUTPUT_FILE.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "DocumentKey",
            "DocumentNumber",
            "DocumentType",
            "Title",
            "ReferenceType",
            "Section",
            "CitationText",
            "Excerpt",
            "LegalURL",
            "DocumentURL",
        ])

        writer.writerows(rows)

    print(f"Legal citations found: {len(rows)}")
    print(f"Output created: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
