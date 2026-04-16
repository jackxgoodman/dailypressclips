#!/usr/bin/env python3
"""
Daily Press Clips
=================
Automated daily news digest delivered by email.

Quick start
-----------
  python main.py setup                        # First-time configuration
  python main.py topics add "climate change"  # Add a topic
  python main.py whitelist add reuters.com    # Require Reuters every day
  python main.py blacklist add example.com    # Never include this domain
  python main.py send --dry-run               # Preview without sending
  python main.py run                          # Start the daily scheduler
"""

import argparse
import sys
from datetime import datetime

import config as cfg_module
import composer
import fetcher
import sender
import scheduler


# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------


def cmd_setup(args: argparse.Namespace) -> None:
    cfg_module.run_setup_wizard()


def cmd_send(args: argparse.Namespace) -> None:
    cfg = cfg_module.load_config()

    if not cfg_module.validate_config(cfg):
        print("Configuration is incomplete. Run 'python main.py setup' first.")
        sys.exit(1)

    print("Fetching articles…")
    articles = fetcher.fetch_all_articles(cfg)

    total = sum(len(v) for v in articles.values())
    active_topics = len([k for k in articles if k != "__whitelist__" and articles[k]])
    print(f"Found {total} article(s) across {active_topics} topic(s).")

    if total == 0:
        print("No articles found. Check your topics, API key, or network connection.")
        sys.exit(1)

    subject, html_body, text_body = composer.compose_email(articles, cfg)

    if args.dry_run:
        print(f"\nSubject : {subject}")
        print("\n" + "=" * 60)
        print(text_body)
        print("=" * 60)
        print("\n(Dry run — email was NOT sent.)")
    else:
        print("Sending email…")
        sender.send_email(cfg, subject, html_body, text_body)
        to = ", ".join(cfg.get("email", {}).get("to_addresses", []))
        print(f"Sent to {to}")


def cmd_run(args: argparse.Namespace) -> None:
    cfg = cfg_module.load_config()

    if not cfg_module.validate_config(cfg):
        print("Configuration is incomplete. Run 'python main.py setup' first.")
        sys.exit(1)

    scheduler.start(cfg)


def cmd_topics(args: argparse.Namespace) -> None:
    cfg = cfg_module.load_config()
    action = args.action or "list"

    if action == "list":
        topics = cfg.get("topics", [])
        if topics:
            print("Topics:")
            for t in topics:
                print(f"  • {t}")
        else:
            print("No topics configured.")
            print("  Add one: python main.py topics add \"artificial intelligence\"")

    elif action == "add":
        topic = " ".join(args.value).strip()
        if not topic:
            print("Usage: python main.py topics add <topic>")
            sys.exit(1)
        if cfg_module.add_topic(cfg, topic):
            print(f"Added topic: {topic}")
        else:
            print(f"Topic already exists: {topic}")

    elif action == "remove":
        topic = " ".join(args.value).strip()
        if not topic:
            print("Usage: python main.py topics remove <topic>")
            sys.exit(1)
        if cfg_module.remove_topic(cfg, topic):
            print(f"Removed topic: {topic}")
        else:
            print(f"Topic not found: {topic}")
            _print_topics(cfg)


def cmd_blacklist(args: argparse.Namespace) -> None:
    _cmd_domain_list(args, "blacklist")


def cmd_whitelist(args: argparse.Namespace) -> None:
    _cmd_domain_list(args, "whitelist")


def _cmd_domain_list(args: argparse.Namespace, list_name: str) -> None:
    cfg = cfg_module.load_config()
    action = args.action or "list"
    label = list_name.capitalize()

    if action == "list":
        domains = cfg.get(list_name, [])
        if domains:
            print(f"{label}:")
            for d in domains:
                print(f"  • {d}")
        else:
            print(f"No {list_name} entries.")

    elif action == "add":
        domain = (args.value[0] if args.value else "").strip()
        if not domain:
            print(f"Usage: python main.py {list_name} add <domain>")
            sys.exit(1)
        if cfg_module.add_to_list(cfg, list_name, domain):
            normed = cfg_module.normalize_domain(domain)
            print(f"Added to {list_name}: {normed}")
        else:
            print(f"Already in {list_name}: {cfg_module.normalize_domain(domain)}")

    elif action == "remove":
        domain = (args.value[0] if args.value else "").strip()
        if not domain:
            print(f"Usage: python main.py {list_name} remove <domain>")
            sys.exit(1)
        if cfg_module.remove_from_list(cfg, list_name, domain):
            print(f"Removed from {list_name}: {cfg_module.normalize_domain(domain)}")
        else:
            normed = cfg_module.normalize_domain(domain)
            print(f"Not found in {list_name}: {normed}")


def cmd_schedule(args: argparse.Namespace) -> None:
    cfg = cfg_module.load_config()
    action = args.action or "show"

    if action == "show":
        print(f"Send time : {cfg.get('send_time', '07:00')}")
        print(f"Timezone  : {cfg.get('timezone', 'America/New_York')}")

    elif action == "set":
        if not args.value:
            print("Usage: python main.py schedule set HH:MM [--timezone TZ]")
            sys.exit(1)
        time_str = args.value[0]
        try:
            datetime.strptime(time_str, "%H:%M")
        except ValueError:
            print(f"Invalid time format '{time_str}'. Use HH:MM (e.g. 07:30).")
            sys.exit(1)
        cfg["send_time"] = time_str
        if args.timezone:
            cfg["timezone"] = args.timezone
        cfg_module.save_config(cfg)
        print(f"Schedule updated: {time_str} ({cfg['timezone']})")


def cmd_config(args: argparse.Namespace) -> None:
    cfg = cfg_module.load_config()
    cfg_module.display_config(cfg)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _print_topics(cfg: dict) -> None:
    topics = cfg.get("topics", [])
    if topics:
        print("Current topics: " + ", ".join(topics))


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python main.py",
        description="Daily Press Clips — automated news digest by email.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  python main.py setup
  python main.py topics add "artificial intelligence"
  python main.py topics remove "sports"
  python main.py whitelist add reuters.com
  python main.py blacklist add buzzfeed.com
  python main.py schedule set 08:00 --timezone America/Chicago
  python main.py send --dry-run
  python main.py run
        """,
    )

    sub = parser.add_subparsers(dest="command", metavar="<command>")

    # setup
    sub.add_parser("setup", help="Run the interactive setup wizard")

    # send
    p_send = sub.add_parser("send", help="Fetch and send the digest now")
    p_send.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the digest to stdout instead of sending it",
    )

    # run
    sub.add_parser("run", help="Start the daily scheduler (blocking)")

    # topics
    p_topics = sub.add_parser("topics", help="List, add, or remove topics")
    p_topics.add_argument(
        "action",
        nargs="?",
        choices=["list", "add", "remove"],
        default="list",
        metavar="list|add|remove",
    )
    p_topics.add_argument("value", nargs="*", metavar="TOPIC")

    # blacklist
    p_bl = sub.add_parser("blacklist", help="Manage blacklisted domains")
    p_bl.add_argument(
        "action",
        nargs="?",
        choices=["list", "add", "remove"],
        default="list",
        metavar="list|add|remove",
    )
    p_bl.add_argument("value", nargs="*", metavar="DOMAIN")

    # whitelist
    p_wl = sub.add_parser("whitelist", help="Manage whitelisted (must-include) domains")
    p_wl.add_argument(
        "action",
        nargs="?",
        choices=["list", "add", "remove"],
        default="list",
        metavar="list|add|remove",
    )
    p_wl.add_argument("value", nargs="*", metavar="DOMAIN")

    # schedule
    p_sched = sub.add_parser("schedule", help="View or change the send schedule")
    p_sched.add_argument(
        "action",
        nargs="?",
        choices=["show", "set"],
        default="show",
        metavar="show|set",
    )
    p_sched.add_argument("value", nargs="*", metavar="HH:MM")
    p_sched.add_argument(
        "--timezone", "-tz",
        metavar="TZ",
        help="IANA timezone name, e.g. America/Los_Angeles",
    )

    # config
    sub.add_parser("config", help="Show current configuration")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    dispatch = {
        "setup": cmd_setup,
        "send": cmd_send,
        "run": cmd_run,
        "topics": cmd_topics,
        "blacklist": cmd_blacklist,
        "whitelist": cmd_whitelist,
        "schedule": cmd_schedule,
        "config": cmd_config,
    }

    handler = dispatch.get(args.command)
    if handler is None:
        parser.print_help()
        sys.exit(0)

    try:
        handler(args)
    except (ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
