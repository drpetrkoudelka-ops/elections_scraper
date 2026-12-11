"""Export municipality results from the Czech 2017 parliamentary election."""

import csv
import sys

import requests
from bs4 import BeautifulSoup


BASE_URL = "https://volby.gov.cz/pls/ps2017nss/"
HOSTS = ("volby.gov.cz", "www.volby.gov.cz", "volby.cz", "www.volby.cz")


def read_arguments(arguments: list) -> tuple:
    """Read the district URL and output filename from the command line."""
    if len(arguments) != 2:
        sys.exit('Usage: python main.py "DISTRICT_URL" "OUTPUT.csv"')
    url, filename = arguments
    if not filename.lower().endswith(".csv") or "://" in filename:
        sys.exit("The second argument must be a CSV file path.")
    return url, filename


def load_page(url: str) -> BeautifulSoup:
    """Download a page and return its HTML elements."""
    try:
        response = requests.get(url, timeout=30)
    except requests.RequestException:
        sys.exit(f"Could not download {url}")
    if response.status_code != 200:
        sys.exit(f"Download failed with HTTP {response.status_code}: {url}")
    return BeautifulSoup(response.text, "html.parser")


def find_district_url(url: str) -> str:
    """Find the requested district in the official election index."""
    address = url.split("?")
    if len(address) != 2:
        sys.exit("Use a district URL from the 2017 election index.")
    valid_pages = [
        f"{protocol}://{host}/pls/ps2017nss/ps32"
        for protocol in ("http", "https")
        for host in HOSTS
    ]
    if address[0] not in valid_pages:
        sys.exit("Use a district URL from the 2017 election index.")

    # The same district URL can list its query parameters in any order.
    parameters = sorted(address[1].split("&"))
    index = load_page(BASE_URL + "ps3?xjazyk=CZ")
    for link in index.find_all("a"):
        href = link.get("href", "")
        if href.startswith("ps32?"):
            if sorted(href.split("?")[1].split("&")) == parameters:
                return BASE_URL + href
    sys.exit("The district was not found in the election index.")


def read_number(cell_text: str) -> int:
    """Convert a count such as '1 224' to an integer."""
    digits = "".join(cell_text.split())
    if not digits.isdecimal():
        sys.exit(f"Unexpected count in the results: {cell_text}")
    return int(digits)


def read_turnout(page: BeautifulSoup) -> dict:
    """Read registered voters, issued envelopes and valid votes."""
    turnout = {}
    headers = {"registered": "sa2", "envelopes": "sa3", "valid": "sa6"}
    for field, header in headers.items():
        cell = page.find("td", {"headers": header})
        if cell is None:
            sys.exit(f"Missing turnout field: {field}")
        turnout[field] = read_number(cell.get_text())
    return turnout


def read_party_votes(page: BeautifulSoup) -> dict:
    """Read the party name and vote count from each party row."""
    votes = {}
    for table_row in page.find_all("tr"):
        party = table_row.find("td", class_="overflow_name")
        if party is not None:
            # The party tables contain number, name, votes and percentage.
            cells = table_row.find_all("td")
            name = party.get_text(strip=True)
            votes[name] = read_number(cells[2].get_text())
    return votes


def read_municipalities(district: BeautifulSoup) -> list:
    """Collect results by following the code link for each municipality."""
    results = []
    for table_row in district.find_all("tr"):
        link = table_row.select_one("td.cislo a")
        if link is None:
            continue
        name_cell = table_row.find("td", class_="overflow_name")
        name = name_cell.get_text(strip=True)
        result = {"code": link.get_text(strip=True), "location": name}
        page = load_page(BASE_URL + link["href"])
        turnout = read_turnout(page)
        votes = read_party_votes(page)
        if not votes or sum(votes.values()) != turnout["valid"]:
            sys.exit(f"Party totals do not match valid votes for {name}.")
        result.update(turnout)
        result.update(votes)
        results.append(result)
    if not results:
        sys.exit("No municipalities were found in this district.")
    return results


def write_csv(filename: str, results: list) -> str:
    """Write all municipality rows and return the output filename."""
    fields = []
    for result in results:
        for field in result:
            if field not in fields:
                fields.append(field)
    try:
        with open(filename, "w", encoding="utf-8-sig", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=fields, restval=0)
            writer.writeheader()
            writer.writerows(results)
    except OSError:
        sys.exit(f"Could not write the CSV file: {filename}")
    return filename


def main() -> None:
    """Download the selected district and save its results."""
    url, filename = read_arguments(sys.argv[1:])
    district = load_page(find_district_url(url))
    print(f"Downloading municipality results from {url}")
    results = read_municipalities(district)
    saved = write_csv(filename, results)
    print(f"Saved {len(results)} municipalities to {saved}.")


if __name__ == "__main__":
    main()
