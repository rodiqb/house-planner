"""Print HTML pages to PDF with headless Chrome, and make a copy that prints the same from any viewer.

    python <skill>/scripts/print_pdf.py houses/<house>/plans/plan.html [more.html ...] [--colour-only]

Writes plan.pdf (sharp, in colour) and, on macOS, plan_print.pdf: grey, each page one image, for viewers that show a page empty.
Look at the pages after printing: a page too many means that the text no longer fits.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CHROME = ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "google-chrome", "chromium", "chromium-browser", "chrome",
          "msedge")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pages", nargs="+", type=Path)
    ap.add_argument("--colour-only", action="store_true", help="do not make the grey *_print.pdf")
    a = ap.parse_args()
    chrome = next((c for c in map(shutil.which, CHROME) if c), None)
    if not chrome:
        sys.exit("Chrome or Chromium not found: open the HTML in a browser and print it to PDF, at 100%.")
    for page in a.pages:
        pdf = page.with_suffix(".pdf")
        with tempfile.TemporaryDirectory() as profile:      # its own profile, so that an open Chrome is left alone
            subprocess.run([chrome, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={profile}",
                            f"--print-to-pdf={pdf.resolve()}", page.resolve().as_uri()], check=True, stderr=subprocess.DEVNULL)
        print(pdf)
        if not a.colour_only and sys.platform == "darwin" and shutil.which("swift"):
            flat = pdf.with_name(pdf.stem + "_print.pdf")
            subprocess.run(["swift", str(Path(__file__).with_name("flatten_pdf.swift")), str(pdf), str(flat)], check=True)
            print(flat)


if __name__ == "__main__":
    main()
