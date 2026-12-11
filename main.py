"""Export municipality results from the Czech 2017 parliamentary election."""

import argparse
import csv
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import parse_qsl, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup, Tag

BASE_URL = "https://volby.gov.cz/pls/ps2017nss/"
HOSTS = {"volby.cz", "www.volby.cz", "volby.gov.cz", "www.volby.gov.cz"}
Result = dict[str, str | int]
FIELDS = ["code", "location", "registered", "envelopes", "valid"]


def read_arguments() -> tuple[str, Path]:
    """Read the district URL and CSV destination from the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("district_url", help="municipality selection URL")
    parser.add_argument("output", type=Path, help="output CSV file")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".csv" or "://" in str(args.output):
        parser.error("The second argument must be a CSV file path.")
    return args.district_url, args.output


def load_page(session: requests.Session, url: str) -> BeautifulSoup:
    """Download a results page and parse its HTML."""
    response = session.get(url, timeout=30)
    response.raise_for_status()
    return BeautifulSoup(response.content, "html.parser")


def district_page(session: requests.Session, url: str) -> BeautifulSoup:
    """Match the supplied URL to a municipality list in the official index."""
    parts = urlsplit(url)
    if (
        parts.scheme not in {"http", "https"}
        or parts.netloc not in HOSTS
        or parts.path != "/pls/ps2017nss/ps32"
    ):
        raise ValueError("Use a 2017 district selection URL from volby.cz.")
    parameters = sorted(parse_qsl(parts.query, keep_blank_values=True))
    index = load_page(session, urljoin(BASE_URL, "ps3?xjazyk=CZ"))
    for link in index.select('td a[href^="ps32?"]'):
        href = link["href"]
        if sorted(parse_qsl(urlsplit(href).query)) == parameters:
            return load_page(session, urljoin(BASE_URL, href))
    raise ValueError("The district URL does not match the election index.")


def vote_count(cell: Tag | None) -> int:
    """Read an integer, removing thousands separators used by the source."""
    if cell is None:
        raise ValueError("A required result cell is missing.")
    digits = "".join(cell.get_text().split())
    if not digits.isdecimal():
        raise ValueError(f"Unexpected vote count: {digits!r}")
    return int(digits)


def municipality_result(page: BeautifulSoup, code: str, name: str) -> Result:
    """Extract turnout and party vote totals for one municipality."""
    row: Result = {"code": code, "location": name}
    for field, header in zip(FIELDS[2:], ("sa2", "sa3", "sa6")):
        row[field] = vote_count(page.select_one(f'td[headers="{header}"]'))

    votes = {}
    for party in page.select("td.overflow_name"):
        label = party.get_text(strip=True)
        votes[label] = vote_count(party.find_next_sibling("td"))
    if not votes or sum(votes.values()) != row["valid"]:
        raise ValueError(f"Party totals do not match valid votes for {name}.")
    return {**row, **votes}


def collect_results(
    session: requests.Session, district: BeautifulSoup
) -> list[Result]:
    """Follow municipality code links and keep the source order."""
    rows = []
    for link in district.select("td.cislo a[href]"):
        code = link.get_text(strip=True)
        name_cell = link.find_parent("td").find_next_sibling("td")
        if not code.isdecimal() or name_cell is None:
            raise ValueError("Unexpected municipality entry in the district.")
        page = load_page(session, urljoin(BASE_URL, link["href"]))
        name = name_cell.get_text(strip=True)
        rows.append(municipality_result(page, code, name))
    if not rows:
        raise ValueError("The selected district contains no municipalities.")
    return rows


def write_csv(destination: Path, rows: list[Result]) -> Path:
    """Publish the complete CSV after all rows have been written."""
    fields = list(dict.fromkeys(key for row in rows for key in row))
    output = NamedTemporaryFile(
        mode="w", encoding="utf-8-sig", newline="",
        dir=destination.parent, delete=False,
    )
    temporary = Path(output.name)
    try:
        with output:
            writer = csv.DictWriter(output, fieldnames=fields, restval=0)
            writer.writeheader()
            writer.writerows(rows)
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination


def main() -> int:
    """Run the export and report the outcome."""
    url, destination = read_arguments()
    try:
        with requests.Session() as session:
            district = district_page(session, url)
            print(f"Downloading municipality results from {url}", flush=True)
            rows = collect_results(session, district)
        saved = write_csv(destination, rows)
    except (requests.RequestException, OSError, ValueError) as error:
        print(f"Export failed: {error}", file=sys.stderr)
        return 1
    print(f"Saved {len(rows)} municipalities to {saved}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
