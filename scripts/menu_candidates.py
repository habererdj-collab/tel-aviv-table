"""Extract review candidates from a restaurant-published text PDF."""
import argparse
import csv
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlparse
from urllib.request import urlopen

PRICE = re.compile(r"(?<![\d.,])(?:\d+(?:[.,]\d{1,2})?\s*/\s*)*\d+(?:[.,]\d{1,2})?\s*₪")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("menu", help="HTTPS URL or local PDF path")
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        pdf = Path(directory) / "menu.pdf"
        if urlparse(args.menu).scheme == "https":
            with urlopen(args.menu, timeout=20) as response:
                pdf.write_bytes(response.read())
        else:
            pdf = Path(args.menu)
        completed = subprocess.run(["pdftotext", "-layout", str(pdf), "-"],
                                   check=True, capture_output=True, text=True)
    writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    writer.writerow(["page", "candidate_price", "menu_line", "source"])
    for page, content in enumerate(completed.stdout.split("\f"), 1):
        for line in content.splitlines():
            for price in PRICE.finditer(line):
                writer.writerow([page, price[0], line.strip(), args.menu])


if __name__ == "__main__":
    main()
