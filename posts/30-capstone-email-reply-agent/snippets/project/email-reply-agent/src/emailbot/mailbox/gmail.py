"""Gmail mailbox driver: STUB.

To implement live:
  1. Enable the Gmail API in a Google Cloud project.
  2. Create OAuth 2.0 credentials for a web application, because the worker runs on a server.
  3. Request scopes:
       https://www.googleapis.com/auth/gmail.readonly
       https://www.googleapis.com/auth/gmail.compose
     (gmail.compose can also send: Google lists it as "Manage drafts and send emails". If the drafts stay
      in your own database, the worker needs gmail.readonly only, and the service that sends needs more.)
  4. Keep the refresh token in a secret manager.
  5. Implement the three methods below using google-api-python-client:
       - users().threads().list / .get for the threads
       - users().drafts().create for write_draft, or your own database
       - a local ledger with the id of the last message that was handled in each thread. The thread id alone
         is not enough, because a customer's next email arrives in the same thread
       - skip a thread whose last message is the user's own reply

See https://developers.google.com/workspace/gmail/api/quickstart/python for
Google's quickstart.
"""
from __future__ import annotations


class GmailMailbox:
    def __init__(self) -> None:
        raise NotImplementedError(
            "Gmail driver not implemented in the starter. See module docstring "
            "for the steps. Use EMAILBOT_MAILBOX=fake for offline development."
        )

    def list_new_threads(self) -> list[dict]:
        raise NotImplementedError

    def mark_processed(self, thread: dict) -> None:
        raise NotImplementedError

    def write_draft(self, thread_id: str, body: str, meta: dict) -> str:
        raise NotImplementedError
