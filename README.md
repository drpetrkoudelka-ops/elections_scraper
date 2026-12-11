# Elections Scraper

Export the Czech 2017 Chamber of Deputies election results for one district.
Each CSV row contains the official results for one municipality. The included
export covers all 97 municipalities in Prostějov district.

## Installation

Use Python 3.12. Clone this repository and open its directory:

```bash
git clone https://github.com/drpetrkoudelka-ops/elections_scraper.git
cd elections_scraper
python -m venv .venv
```

Activate the environment with `source .venv/bin/activate` on Linux or macOS,
or `.\.venv\Scripts\Activate.ps1` in Windows PowerShell. Install the pinned
dependencies:

```bash
python -m pip install -r requirements.txt
```

## Usage

Open the [official district index](https://volby.gov.cz/pls/ps2017nss/ps3?xjazyk=CZ).
Copy the link marked **X** in the **Výběr obce** column for your district.
Pass the URL as the first argument and the output CSV path as the second.
Quote the URL so the shell preserves its ampersands.

```bash
python main.py "DISTRICT_URL" "OUTPUT.csv"
```

### Prostějov example

```bash
python main.py "https://volby.gov.cz/pls/ps2017nss/ps32?xjazyk=CZ&xkraj=12&xnumnuts=7103" "vysledky_prostejov.csv"
```

The program prints the source URL when downloading starts. Once the export
has finished, it reports:

```text
Saved 97 municipalities to vysledky_prostejov.csv.
```

## CSV layout

The output uses a comma delimiter and UTF-8 with a byte order mark for
spreadsheet compatibility. The first five columns are shown below.

| code | location | registered | envelopes | valid |
| --- | --- | ---: | ---: | ---: |
| 506761 | Alojzov | 205 | 145 | 144 |
| 589268 | Bedihošť | 834 | 527 | 524 |

`registered` counts registered voters, `envelopes` counts issued envelopes,
and `valid` counts valid votes. Each remaining column contains the vote count
for one party. Municipality and party names retain the spelling used by the
Czech Statistical Office. See the [complete Prostějov CSV](vysledky_prostejov.csv).
