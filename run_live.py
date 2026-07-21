"""
run_live.py
-----------
Production entrypoint. Connects to a real mailbox (configured via
environment variables - see .env.example) and:

  1. Sends onboarding-initiation emails to any new hires you pass in.
  2. Continuously polls the inbox and processes replies (extraction,
     follow-ups, query answering, completion) - all within this file's
     poll loop, forever, until interrupted.

Usage:
    # one-off: kick off onboarding for a list of new hires
    python run_live.py --initiate new_hires.csv

    # start the polling loop that handles all replies/follow-ups
    python run_live.py --poll
"""

import argparse
import csv
import time

from onboarding_agent import config
from onboarding_agent.agent import OnboardingAgent
from onboarding_agent.email_client import get_transport


def initiate_from_csv(agent: OnboardingAgent, csv_path: str):
    """CSV format: email,name  (name column optional)"""
    with open(csv_path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            email_addr = row["email"].strip()
            name_hint = row.get("name", "").strip()
            print(f"Initiating onboarding for {email_addr} ...")
            agent.initiate_onboarding(email_addr, name_hint)


def poll_forever(agent: OnboardingAgent):
    print(f"Polling every {config.POLL_INTERVAL_SECONDS}s. Press control+C to stop.")
    while True:
        try:
            processed = agent.poll_once()
            for record in processed:
                print(f"Processed reply from {record['employee_email']} -> status={record['status']}")
        except Exception as exc:  # keep the loop alive on transient errors
            print(f"[warn] poll cycle failed: {exc}")
        time.sleep(config.POLL_INTERVAL_SECONDS)


def main():
    parser = argparse.ArgumentParser(description="Email onboarding agent - live mode")
    parser.add_argument("--initiate", metavar="CSV_PATH", help="CSV of new hires (email,name) to onboard")
    parser.add_argument("--poll", action="store_true", help="Start the inbox polling loop")
    args = parser.parse_args()

    transport = get_transport(mock=False)
    agent = OnboardingAgent(transport)

    if args.initiate:
        initiate_from_csv(agent, args.initiate)

    if args.poll:
        poll_forever(agent)

    if not args.initiate and not args.poll:
        parser.print_help()


if __name__ == "__main__":
    main()
