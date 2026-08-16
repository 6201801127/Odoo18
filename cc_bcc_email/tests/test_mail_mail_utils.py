# -*- coding: utf-8 -*-
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import TransactionCase, tagged

from odoo.addons.cw_bcc_email.models.mail_mail import (
    format_address_header,
    safe_email_list,
)


@tagged("post_install", "-at_install", "cw_bcc_email")
class TestMailMailUtils(TransactionCase):
    def test_safe_email_list_plain_addresses(self):
        self.assertEqual(
            safe_email_list("alice@example.com, bob@example.com"),
            ["alice@example.com", "bob@example.com"],
        )

    def test_safe_email_list_display_names(self):
        emails = safe_email_list('"Alice" <alice@example.com>')
        self.assertIn("alice@example.com", emails)

    def test_safe_email_list_empty(self):
        self.assertEqual(safe_email_list(False), [])
        self.assertEqual(safe_email_list([]), [])

    def test_safe_email_list_deduplicates(self):
        value = "dup@example.com, dup@example.com"
        self.assertEqual(safe_email_list(value), ["dup@example.com"])

    def test_safe_email_list_regex_fallback(self):
        emails = safe_email_list("broken-address fallback@example.com,")
        self.assertEqual(emails, ["fallback@example.com"])

    def test_format_address_header(self):
        self.assertEqual(
            format_address_header('"Bob" <bob@example.com>, cc@example.com'),
            "bob@example.com, cc@example.com",
        )
