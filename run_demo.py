"""
run_demo.py
-----------
End-to-end demonstration of the onboarding agent using the in-memory
MockTransport (no real mailbox / network needed). It simulates a realistic,
messy back-and-forth:

  1. Agent sends the initial onboarding request.
  2. Employee replies with partial details AND a question.
  3. Agent answers the question and follows up on missing details.
  4. Employee replies with the remaining details.
  5. Agent detects everything is complete and sends a confirmation email.

Run with:  python run_demo.py
"""

from onboarding_agent.agent import OnboardingAgent
from onboarding_agent.email_client import MockTransport


def print_email(direction: str, msg):
    arrow = "HR -> Employee" if direction == "out" else "Employee -> HR"
    print("=" * 78)
    print(f"[{arrow}]  Subject: {msg.subject}")
    print("-" * 78)
    print(msg.body)
    print("=" * 78)
    print()


def main():
    transport = MockTransport()
    agent = OnboardingAgent(transport)

    employee_email = "riya.sharma@example.com"

    #Step 1: Initiate onboarding
    record = agent.initiate_onboarding(employee_email, employee_name_hint="Riya")
    print_email("out", transport.outbox[-1])

    root_msg_id = record["root_message_id"]

    #Step 2: Employee replies with partial info + a question
    employee_reply_1 = (
        "Hi,\n\n"
        "Name: Riya Sharma\n"
        "Qualification: B.Tech in Information Technology\n\n"
        "Also, what documents should I carry on my joining day?\n\n"
        "Thanks,\nRiya"
    )
    transport.inject_reply(
        from_addr=employee_email,
        subject=f"Re: {record['thread_subject']}",
        body=employee_reply_1,
        in_reply_to=root_msg_id,
        references=[root_msg_id],
    )
    print_email("in", transport._pending_inbound[-1])

    for msg in transport.fetch_new():
        agent.process_incoming(msg)
    print_email("out", transport.outbox[-1])

    #Step 3: Employee sends remaining details
    record = None
    from onboarding_agent import state_store
    record = state_store.get(employee_email)
    last_msg_id = record["message_ids_seen"][-1]

    employee_reply_2 = (
        "Hi,\n\n"
        "Sure, here are the rest:\n"
        "DOB: 15-08-1998\n"
        "Location: Pune\n\n"
        "Thanks!"
    )
    transport.inject_reply(
        from_addr=employee_email,
        subject=f"Re: {record['thread_subject']}",
        body=employee_reply_2,
        in_reply_to=last_msg_id,
        references=record["message_ids_seen"],
    )
    print_email("in", transport._pending_inbound[-1])

    for msg in transport.fetch_new():
        agent.process_incoming(msg)
    print_email("out", transport.outbox[-1])

    # --- Final state ---------------------------------------------------------
    final_record = state_store.get(employee_email)
    print("FINAL STATE:")
    print(f"  Status : {final_record['status']}")
    print(f"  Fields : {final_record['fields']}")


if __name__ == "__main__":
    main()
