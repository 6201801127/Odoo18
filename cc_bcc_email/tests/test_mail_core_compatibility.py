# -*- coding: utf-8 -*-
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
#
# Regression tests: when CC/BCC are not used, cw_bcc_email must not alter
# standard Odoo mail behaviour (recipients, outgoing list, notifications).

from odoo.tests import TransactionCase, tagged

from odoo.addons.cw_bcc_email.tests.common import composer_res_ids, skip_on_validation_error


@tagged("post_install", "-at_install", "cw_bcc_email")
class TestCwBccCoreMailCompatibility(TransactionCase):
    """Ensure the addon is a no-op on plain mail flows (no CC/BCC)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner_to = cls.env["res.partner"].create(
            {"name": "Plain To", "email": "plain.to@example.com"}
        )
        cls.partner_extra = cls.env["res.partner"].create(
            {"name": "Plain Extra", "email": "plain.extra@example.com"}
        )
        cls.test_record = cls.env["res.partner"].create({"name": "Plain Record"})
        cls.partner_admin = cls.env.ref("base.partner_admin")

    @skip_on_validation_error
    def test_mail_mail_without_cc_bcc_keeps_recipients(self):
        mail = self.env["mail.mail"].sudo().create(
            {
                "body_html": "<p>Test</p>",
                "email_to": "plain.to@example.com",
                "recipient_ids": [
                    (4, self.partner_to.id),
                    (4, self.partner_extra.id),
                ],
            }
        )
        self.assertFalse(mail.email_cc)
        self.assertFalse(mail.email_bcc)
        self.assertEqual(
            mail.recipient_ids,
            self.partner_to + self.partner_extra,
        )

    @skip_on_validation_error
    def test_mail_mail_without_cc_bcc_uses_standard_outgoing_list(self):
        mail = self.env["mail.mail"].sudo().create(
            {
                "body_html": "<p>Test</p>",
                "email_to": "plain.to@example.com",
                "recipient_ids": [(4, self.partner_to.id)],
            }
        )
        outgoing = mail._prepare_outgoing_list()
        self.assertGreaterEqual(len(outgoing), 1)
        for entry in outgoing:
            self.assertFalse(entry.get("headers", {}).get("Bcc"))

    @skip_on_validation_error
    def test_compose_without_cc_bcc_keeps_all_to_partners(self):
        composer = self.env["mail.compose.message"].new(
            {
                "composition_mode": "comment",
                "model": self.test_record._name,
                "res_ids": composer_res_ids(self.test_record.id),
                "partner_ids": self.partner_to + self.partner_extra,
                "subject": "Test",
                "body": "<p>Test</p>",
            }
        )
        self.assertFalse(composer.partner_cc_ids)
        self.assertFalse(composer.partner_bcc_ids)
        self.assertEqual(
            set(composer._get_to_partner_ids()),
            {self.partner_to.id, self.partner_extra.id},
        )
        rendered = composer._prepare_mail_values_rendered([self.test_record.id])
        values = rendered[self.test_record.id]
        self.assertEqual(
            set(values["partner_ids"]),
            {self.partner_to.id, self.partner_extra.id},
        )
        self.assertFalse(values.get("recipient_cc_ids"))
        self.assertFalse(values.get("recipient_bcc_ids"))

    def test_thread_without_cc_bcc_context_does_not_filter_recipients(self):
        thread = self.test_record
        recipient_ids = [self.partner_to.id, self.partner_extra.id]
        self.assertEqual(
            thread._filter_cc_bcc_recipient_ids(recipient_ids),
            recipient_ids,
        )
        self.assertFalse(thread._should_merge_notification_groups())

    @skip_on_validation_error
    def test_simple_send_without_cc_bcc(self):
        """Without CC/BCC, outgoing preparation must not add a Bcc header."""
        mail = self.env["mail.mail"].sudo().create(
            {
                "body_html": "<p>Plain send</p>",
                "email_to": "plain.to@example.com",
                "author_id": self.partner_admin.id,
            }
        )
        outgoing = mail._prepare_outgoing_list()
        self.assertGreaterEqual(len(outgoing), 1)
        for entry in outgoing:
            self.assertFalse(entry.get("headers", {}).get("Bcc"))
        first = outgoing[0]
        recipients = first.get("email_to") or first.get("email_to_normalized") or []
        if isinstance(recipients, str):
            recipients = [recipients]
        self.assertTrue(
            any("plain.to@example.com" in (addr or "") for addr in recipients),
            f"Expected plain.to@example.com in {recipients!r}",
        )
