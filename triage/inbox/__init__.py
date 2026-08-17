"""
inbox — Adapters that normalise diverse message sources into Message objects.

Business problem: customer messages arrive through multiple channels — a CSV
export from a helpdesk, a JSON webhook payload, or raw .eml files forwarded
from an email server. Unifying them here means the classifier never needs to
know where a message came from.
"""

from triage.inbox.base import InboxReader
from triage.inbox.csv_inbox import CsvInbox
from triage.inbox.json_inbox import JsonInbox
from triage.inbox.eml_inbox import EmlInbox

__all__ = ["InboxReader", "CsvInbox", "JsonInbox", "EmlInbox"]
