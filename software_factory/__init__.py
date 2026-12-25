"""Software Factory v2 — one queue, one job record, every intake source.

Steps 1-2: core (job record, queue, ledger), intake (chat, folder,
restate-and-confirm), intake_sources (webhook :8085, GitHub issues
labelled hermes-job, scheduled jobs). Plus DESIGN section 12: the
troubleshooter (failure memory in the ledger, model-order chain,
sandbox fix loop, one escalation) in troubleshooter.py.
"""
