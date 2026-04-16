"""Configuration management for Daily Press Clips."""

import getpass
import json
import os
from datetime import datetime
from pathlib import Path

CONFIG_PATH = Path(__file__).parent / "config.json"

DEFAULT_CONFIG = {
    "email": {
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 587,
        "smtp_user": "",
        "smtp_password": "",
        "from_address": "",
        "to_addresses": [],
    },
    "news_api_key": "",
    "topics": [],
    "send_time": "07:00",
    "timezone": "America/New_York",
    "blacklist": [],
    "whitelist": [],
    "max_articles_per_topic": 5,
}


def load_config() -> dict:
    """Load config from disk, merging with defaults for any missing keys."""
    if not CONFIG_PATH.exists():
        return {
            k: (v.copy() if isinstance(v, dict) else list(v) if isinstance(v, list) else v)
            for k, v in DEFAULT_CONFIG.items()
        }
    with open(CONFIG_PATH, "r") as f:
        cfg = json.load(f)
    merged = {
        k: (v.copy() if isinstance(v, dict) else list(v) if isinstance(v, list) else v)
        for k, v in DEFAULT_CONFIG.items()
    }
    merged.update({k: v for k, v in cfg.items() if k != "email"})
    merged["email"] = {**DEFAULT_CONFIG["email"], **cfg.get("email", {})}
    return merged


def save_config(cfg: dict) -> None:
    """Persist config to disk."""
    with open(CONFIG_PATH, "w") as f:
        json.dump(cfg, f, indent=2)
        f.write("\n")


def validate_config(cfg: dict) -> bool:
    """Return True only when the minimum required fields are present."""
    email = cfg.get("email", {})
    return bool(
        email.get("smtp_host")
        and email.get("smtp_user")
        and email.get("smtp_password")
        and email.get("to_addresses")
        and cfg.get("topics")
    )


def normalize_domain(domain: str) -> str:
    """Strip protocol, www prefix, and trailing slashes from a domain string."""
    domain = domain.lower().strip()
    for prefix in ("https://", "http://", "www."):
        if domain.startswith(prefix):
            domain = domain[len(prefix):]
    return domain.rstrip("/").split("/")[0]


# ---------------------------------------------------------------------------
# List helpers
# ---------------------------------------------------------------------------

def add_topic(cfg: dict, topic: str) -> bool:
    topic = topic.strip()
    if topic and topic not in cfg["topics"]:
        cfg["topics"].append(topic)
        save_config(cfg)
        return True
    return False


def remove_topic(cfg: dict, topic: str) -> bool:
    topic = topic.strip()
    if topic in cfg["topics"]:
        cfg["topics"].remove(topic)
        save_config(cfg)
        return True
    return False


def add_to_list(cfg: dict, list_name: str, value: str) -> bool:
    """Add a domain to blacklist or whitelist (normalizing first)."""
    if list_name in ("blacklist", "whitelist"):
        value = normalize_domain(value)
    if value and value not in cfg[list_name]:
        cfg[list_name].append(value)
        save_config(cfg)
        return True
    return False


def remove_from_list(cfg: dict, list_name: str, value: str) -> bool:
    """Remove a domain from blacklist or whitelist."""
    if list_name in ("blacklist", "whitelist"):
        value = normalize_domain(value)
    if value in cfg[list_name]:
        cfg[list_name].remove(value)
        save_config(cfg)
        return True
    return False


# ---------------------------------------------------------------------------
# Interactive setup wizard
# ---------------------------------------------------------------------------

def _prompt(label: str, current: str = "", secret: bool = False) -> str:
    display = ("*" * 8) if (secret and current) else (current or "")
    prompt_str = f"  {label}" + (f" [{display}]" if display else "") + ": "
    if secret:
        value = getpass.getpass(prompt_str)
    else:
        value = input(prompt_str)
    return value.strip()


def run_setup_wizard() -> None:
    """Interactive first-time (or re-) configuration wizard."""
    print("=" * 50)
    print("  Daily Press Clips — Setup")
    print("=" * 50)

    cfg = load_config()

    # -- Email ----------------------------------------------------------
    print("\n[1/4] Email / SMTP settings")
    print("  (Press Enter to keep the existing value)\n")

    email = cfg["email"]

    v = _prompt("SMTP host", email.get("smtp_host", "smtp.gmail.com"))
    email["smtp_host"] = v or email.get("smtp_host") or "smtp.gmail.com"

    v = _prompt("SMTP port", str(email.get("smtp_port", 587)))
    if v:
        try:
            email["smtp_port"] = int(v)
        except ValueError:
            print("  Invalid port — keeping existing value.")

    v = _prompt("SMTP username / sender address", email.get("smtp_user", ""))
    if v:
        email["smtp_user"] = v

    v = _prompt("SMTP password (App Password for Gmail)", email.get("smtp_password", ""), secret=True)
    if v:
        email["smtp_password"] = v

    v = _prompt("From address", email.get("from_address") or email.get("smtp_user", ""))
    email["from_address"] = v or email.get("from_address") or email.get("smtp_user", "")

    v = _prompt(
        "Recipient address(es), comma-separated",
        ", ".join(email.get("to_addresses", [])),
    )
    if v:
        email["to_addresses"] = [a.strip() for a in v.split(",") if a.strip()]

    cfg["email"] = email

    # -- NewsAPI --------------------------------------------------------
    print("\n[2/4] NewsAPI key (optional but recommended)")
    print("  Free key at https://newsapi.org/register\n")
    v = _prompt("NewsAPI key", cfg.get("news_api_key", ""), secret=bool(cfg.get("news_api_key")))
    if v:
        cfg["news_api_key"] = v

    # -- Topics ---------------------------------------------------------
    print("\n[3/4] Topics")
    if cfg["topics"]:
        print(f"  Current topics: {', '.join(cfg['topics'])}")
    v = _prompt("Topics (comma-separated, Enter to keep existing)")
    if v:
        cfg["topics"] = [t.strip() for t in v.split(",") if t.strip()]

    # -- Schedule -------------------------------------------------------
    print("\n[4/4] Schedule")
    v = _prompt("Daily send time (HH:MM, 24-hour)", cfg.get("send_time", "07:00"))
    if v:
        try:
            datetime.strptime(v, "%H:%M")
            cfg["send_time"] = v
        except ValueError:
            print("  Invalid time format — keeping existing value.")

    v = _prompt("Timezone (e.g. America/New_York, Europe/London)", cfg.get("timezone", "America/New_York"))
    if v:
        cfg["timezone"] = v

    save_config(cfg)
    print("\nConfiguration saved to config.json")

    if validate_config(cfg):
        print("Ready!  Run 'python main.py send --dry-run' to preview your first digest.")
    else:
        missing = []
        email = cfg.get("email", {})
        if not email.get("smtp_user"):
            missing.append("SMTP username")
        if not email.get("smtp_password"):
            missing.append("SMTP password")
        if not email.get("to_addresses"):
            missing.append("recipient address(es)")
        if not cfg.get("topics"):
            missing.append("at least one topic")
        print(f"  Still missing: {', '.join(missing)}")
        print("  Run 'python main.py setup' again to complete configuration.")


# ---------------------------------------------------------------------------
# Display helper
# ---------------------------------------------------------------------------

def display_config(cfg: dict) -> None:
    """Print config summary, redacting secrets."""
    email = cfg.get("email", {})
    print("Current configuration:")
    print(f"  SMTP host        : {email.get('smtp_host', 'not set')}")
    print(f"  SMTP port        : {email.get('smtp_port', 'not set')}")
    print(f"  SMTP user        : {email.get('smtp_user', 'not set')}")
    print(f"  SMTP password    : {'(set)' if email.get('smtp_password') else 'not set'}")
    print(f"  From address     : {email.get('from_address', 'not set')}")
    print(f"  To address(es)   : {', '.join(email.get('to_addresses', [])) or 'not set'}")
    print(f"  NewsAPI key      : {'(set)' if cfg.get('news_api_key') else 'not set'}")
    print(f"  Send time        : {cfg.get('send_time', '07:00')} ({cfg.get('timezone', 'America/New_York')})")
    print(f"  Topics           : {', '.join(cfg.get('topics', [])) or 'none'}")
    print(f"  Blacklist        : {', '.join(cfg.get('blacklist', [])) or 'none'}")
    print(f"  Whitelist        : {', '.join(cfg.get('whitelist', [])) or 'none'}")
    print(f"  Max per topic    : {cfg.get('max_articles_per_topic', 5)}")
