# -*- coding: utf-8 -*-
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import TransactionCase, tagged

from odoo.addons.cw_bcc_email.tests.common import skip_on_validation_error


@tagged("post_install", "-at_install", "cw_bcc_email")
class TestCwBccMailMail(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner_to = cls.env["res.partner"].create(
            {
                "name": "To Recipient",
                "email": "to.recipient@example.com",
            }
        )
        cls.partner_cc = cls.env["res.partner"].create(
            {
                "name": "Cc Recipient",
                "email": "cc.recipient@example.com",
            }
        )

    @skip_on_validation_error
    def test_sanitize_cc_bcc_on_create(self):
        mail = self.env["mail.mail"].sudo().create(
            {
                "body_html": "<p>Test</p>",
                "email_to": "to@example.com",
                "email_cc": '"Cc User" <cc@example.com>',
                "email_bcc": "bcc@example.com",
            }
        )
        self.assertEqual(mail.email_cc, "cc@example.com")
        self.assertEqual(mail.email_bcc, "bcc@example.com")

    @skip_on_validation_error
    def test_strip_cc_bcc_from_recipient_ids(self):
        mail = self.env["mail.mail"].sudo().create(
            {
                "body_html": "<p>Test</p>",
                "email_to": "to@example.com",
                "email_cc": "cc.recipient@example.com",
                "recipient_ids": [
                    (4, self.partner_to.id),
                    (4, self.partner_cc.id),
                ],
            }
        )
        self.assertIn(self.partner_to, mail.recipient_ids)
        self.assertNotIn(self.partner_cc, mail.recipient_ids)

    @skip_on_validation_error
    def test_prepare_outgoing_list_merges_to_and_sets_bcc_header(self):
        mail = self.env["mail.mail"].sudo().create(
            {
                "body_html": "<p>Test</p>",
                "email_to": "to@example.com",
                "email_cc": "cc@example.com",
                "email_bcc": "bcc@example.com",
                "recipient_ids": [(4, self.partner_to.id)],
            }
        )
        outgoing = mail._prepare_outgoing_list()
        self.assertEqual(len(outgoing), 1)
        self.assertIn("cc@example.com", outgoing[0]["email_cc"])
        self.assertEqual(outgoing[0]["headers"].get("Bcc"), "bcc@example.com")
        email_to = outgoing[0].get("email_to") or []
        if isinstance(email_to, str):
            email_to = [email_to]
        self.assertTrue(any("to@example.com" in (addr or "") for addr in email_to))
