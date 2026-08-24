#!/usr/bin/env python3
"""Mailchimp CLI — thin entrypoint. Implementation lives in the mchimp/ package.

SAFETY: Campaigns are always created as DRAFT. Sending is possible ONLY
through `campaign-send`, deferred sending ONLY through `campaign-schedule` —
both hard-gated: they refuse to run unless the caller passes
`--confirm-subject "<exact subject>"` matching the campaign's real subject
line, and they verify Mailchimp's send-checklist first.
"""
from mchimp.cli import main

if __name__ == "__main__":
    main()
