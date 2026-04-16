# Daily Press Clips

A command-line tool that sends you a daily email digest of news headlines,
links, and brief excerpts from reputable outlets — filtered to the topics you
care about.

## Features

- **Topic-based filtering** — configure any number of topics and receive only
  relevant articles
- **Scheduled delivery** — choose the exact time (and timezone) for your
  daily email
- **Blacklist** — domains that will never appear in your digest
- **Whitelist** — domains that *must* contribute at least one article to every
  digest (e.g. always include something from Reuters)
- **Dual news sources** — uses [NewsAPI](https://newsapi.org) when a key is
  provided; falls back automatically to Google News RSS (no key required)
- **HTML + plain text** — works in every email client

## Requirements

- Python 3.10+
- An SMTP account (Gmail works well with an
  [App Password](https://support.google.com/accounts/answer/185833))
- A free [NewsAPI key](https://newsapi.org/register) *(optional but
  recommended for better results)*

## Installation

```bash
git clone https://github.com/jackxgoodman/dailypressclips.git
cd dailypressclips
pip install -r requirements.txt
```

## Quick start

```bash
# 1. Configure credentials, topics, and schedule
python main.py setup

# 2. Preview your first digest (no email sent)
python main.py send --dry-run

# 3. Send a real email immediately
python main.py send

# 4. Start the daily scheduler (runs until you press Ctrl-C)
python main.py run
```

## Managing topics

```bash
python main.py topics                             # list
python main.py topics add "artificial intelligence"
python main.py topics add "US foreign policy"
python main.py topics remove "sports"
```

## Managing sources

```bash
# Never include articles from these domains
python main.py blacklist add buzzfeed.com
python main.py blacklist remove buzzfeed.com
python main.py blacklist                          # list

# Always include at least one article from these domains
python main.py whitelist add reuters.com
python main.py whitelist add apnews.com
python main.py whitelist                          # list
```

## Changing the schedule

```bash
python main.py schedule                           # show current setting
python main.py schedule set 08:30
python main.py schedule set 06:00 --timezone America/Los_Angeles
```

Common timezone names: `America/New_York`, `America/Chicago`,
`America/Los_Angeles`, `Europe/London`, `Europe/Berlin`, `Asia/Tokyo`.

## Show current configuration

```bash
python main.py config
```

## Gmail setup notes

1. Enable 2-Step Verification on your Google account.
2. Create an **App Password** at
   <https://myaccount.google.com/apppasswords> — use this as the SMTP
   password, not your regular password.
3. SMTP host: `smtp.gmail.com`, port: `587`.

## Configuration file

Settings are stored in `config.json` (created by `python main.py setup`).
This file contains your credentials and is excluded from version control via
`.gitignore`. See `config.example.json` for the expected structure.

| Field | Description |
|---|---|
| `email.smtp_*` | SMTP connection details |
| `email.to_addresses` | Recipient list (array of strings) |
| `news_api_key` | NewsAPI.org key (optional) |
| `topics` | Search terms for article discovery |
| `send_time` | HH:MM in 24-hour format |
| `timezone` | IANA timezone name |
| `blacklist` | Domains to exclude |
| `whitelist` | Domains that must appear in every digest |
| `max_articles_per_topic` | Cap per topic section (default 5) |
