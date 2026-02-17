# Criminal Minds Bookend Quotes CLI  
### A “For the Love of Code” Project

A MediaWiki API–powered Python CLI that parses and normalizes Criminal Minds bookend quotes into a searchable, daily ritual.

This project was built as a personal passion exercise to:

- Practice structured data extraction
- Work with public APIs
- Parse and normalize semi-structured HTML
- Design a clean CLI interface
- Automate something meaningful to me

This is not a commercial project. It exists purely as a creative technical exploration.

---

## Project Overview

This tool:

1. Uses the **MediaWiki API** to retrieve the rendered HTML for the Bookend Quotes page.
2. Parses the page using BeautifulSoup.
3. Extracts:
   - Season
   - Episode
   - Episode title
   - Narrator
   - Quote text
   - Original author attribution
4. Normalizes the data.
5. Exports the dataset to CSV.
6. Provides a CLI interface for exploration.

---

## Data Source & Attribution

All quote data originates from:

**Criminal Minds Wiki (Fandom)**  
https://criminalminds.fandom.com/wiki/Bookend_Quotes  

Data is accessed via the public MediaWiki API:  
https://criminalminds.fandom.com/api.php  

This project:
- Does not claim ownership of quote content.
- Does not redistribute content commercially.
- Is for educational and personal use only.
- Provides attribution to the source wiki and episode pages.

If the wiki maintainers request removal or modification, this repository will be updated accordingly.

---

## Tech Stack

- Python 3
- requests
- BeautifulSoup4
- lxml
- argparse
- hashlib (for deterministic daily selection)

---

## Setup

Clone the repository:

```bash
git clone <your-repo-url>
cd cm-bookend-quotes
