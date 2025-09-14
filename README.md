\# YouTube Comment Toxicity Analysis Pipeline



\### Project Goal



This is an end-to-end data pipeline built as a portfolio project for the Google Data Analytics Apprenticeship. The goal is to demonstrate a full-stack analytics workflow by scraping, processing, modeling, and visualizing data to answer a real-world business question: "What are the key drivers of toxicity in a YouTube community, and can we forecast future risk?"



\### Final Dashboard (Live Demo)



\*\*\[Click here to view the live, interactive Looker Studio Dashboard]([https_your_real_looker_studio_link...](https://lookerstudio.google.com/reporting/a3473af1-e656-4e9a-8017-596a4f820b33))\*\*



\*(\*\*Instructions:\*\* Paste your public Looker Studio share link here. Then, add a screenshot of your finished dashboard below this line!)\*



!\[Dashboard Screenshot](dashboard.png)



---



\## Technical Architecture



This project is a complete data pipeline that automates the process of analysis.



\* \*\*Data Pipeline:\*\* Python (Pandas, Transformers)

\* \*\*Database:\*\* PostgreSQL (for relational data storage)

\* \*\*Data Source / API:\*\* YouTube Data API v3

\* \*\*Cloud Staging:\*\* Google Sheets (as a data source for the dashboard)

\* \*\*Visualization:\*\* Google Looker Studio



---



\## How the Pipeline Works



The project runs as a series of sequential Python scripts located in the `/scripts/` folder.



1\.  \*\*`scraper\_postgres.py`\*\*: Connects to the YouTube API using a secret key, scrapes all comments from a target list of video IDs, and loads the raw JSON and metadata into the `youtube\_comments\_raw` table in PostgreSQL.

2\.  \*\*`etl\_clean.py`\*\*: Scans the raw data table for unprocessed comments. It then cleans the text (removing URLs, emojis, etc.), fixes unicode, and detects the language (`langdetect`), saving the clean results to the `comments\_clean` table.

3\.  \*\*`scoring.py`\*\*: Reads all clean, unscored comments and runs them through a machine learning model (`detoxify-original`, based on Toxic BERT) to score each comment on six vectors: `toxicity`, `severe\_toxicity`, `insult`, `threat`, and `identity\_attack`. The results are saved in the `toxicity\_scores` table.

4\.  \*\*`topic\_model.py`\*\*: Takes all clean, non-toxic comments and uses `BERTopic` (a sentence-transformer model) to cluster them into distinct topics, allowing for categorical analysis of the conversation. The results (e.g., "Topic\_1\_price\_cost") are saved in the `comment\_topics` table.

5\.  \*\*`forecast.py`\*\*: Aggregates all data to create a daily time-series of average toxicity. This data is fed into Meta's `Prophet` library to build a predictive model and generate a 14-day toxicity forecast, which is saved to the `toxicity\_forecasts` table.



---



\## How to Run This Project Locally



\### 1. Prerequisites

\* Python 3.10+

\* PostgreSQL Server

\* A YouTube Data API Key



\### 2. Setup



\*\*Clone the repository:\*\*

```bash

git clone \[YOUR\_GITHUB\_REPO\_URL]

cd youtube-toxicity-pipeline

```



\*\*Install dependencies:\*\*

```bash

\# Create a virtual environment

python -m venv venv

venv\\Scripts\\activate



\# Install all required libraries

pip install -r requirements.txt



\# (Note: May require installing Visual C++ Build Tools for some libraries)

```



\*\*Set up the Database:\*\*

1\.  Install a local PostgreSQL server.

2\.  Create a new database (e.g., `youtube\_project`).

3\.  Open the pgAdmin Query Tool and run the entire `/sql/postgres\_schema.sql` script to create all necessary tables and views.



\*\*Configure Environment:\*\*

1\.  Create a `.env` file in the root directory.

2\.  Add your credentials (this file is ignored by Git).

&nbsp;   ```ini

&nbsp;   YOUTUBE\_API\_KEY=YOUR\_API\_KEY\_HERE

&nbsp;   PGHOST=localhost

&nbsp;   PGPORT=5432

&nbsp;   PGUSER=postgres

&nbsp;   PGPASSWORD=YOUR\_POSTGRES\_PASSWORD

&nbsp;   PGDATABASE=youtube\_project

&nbsp;   ```



\### 3. Run the Pipeline

The scripts must be run in order.



```bash

\# 1. Scrape raw data (edit the video\_list in the script first)

python scripts/scraper\_postgres.py



\# 2. Clean the raw comments

python scripts/etl\_clean.py



\# 3. Score the clean comments

python scripts/scoring.py



\# 4. Model topics

python scripts/topic\_model.py



\# 5. Generate forecast

python scripts/forecast.py

```



\### 4. Replicate the Dashboard

The dashboard connects to a Google Sheet. To update it, run the master query in the pgAdmin Query Tool, export the results as `final\_youtube\_data.csv`, and upload/replace the data in the target Google Sheet.


