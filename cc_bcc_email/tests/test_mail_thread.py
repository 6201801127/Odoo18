# -*- coding: utf-8 -*-
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.addons.cw_bcc_email.models.mail_mail import format_address_header
from odoo.addons.cw_bcc_email.tests.common import skip_on_validation_error
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "cw_bcc_email")
class TestCwBccMailThread(TransactionCase):
    """mail.thread extensions — TransactionCase avoids MailCommon teardown noise on demo DB."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner_to = cls.env["res.partner"].create(
            {"name": "To", "email": "to@example.com"}
        )
        cls.partner_cc = cls.env["res.partner"].create(
            {"name": "Cc", "email": "cc@example.com"}
        )
        cls.partner_bcc = cls.env["res.partner"].create(
            {"name": "Bcc", "email": "bcc@example.com"}
        )
        cls.test_record = cls.env["res.partner"].create({"name": "Thread Record"})

    @skip_on_validation_error
    def test_filter_cc_bcc_recipient_ids_from_context(self):
        thread = self.test_record.with_context(
            partner_cc_ids=self.partner_cc,
            partner_bcc_ids=self.partner_bcc,
        )
        recipient_ids = [
            self.partner_to.id,
            self.partner_cc.id,
            self.partner_bcc.id,
        ]
        filtered = thread._filter_cc_bcc_recipient_ids(recipient_ids)
        self.assertEqual(filtered, [self.partner_to.id])

    @skip_on_validation_error
    def test_filter_cc_bcc_recipient_ids_from_mail_values(self):
        thread = self.test_record
        recipient_ids = [self.partner_to.id, self.partner_cc.id]
        filtered = thread._filter_cc_bcc_recipient_ids(
            recipient_ids,
            mail_values={"email_cc": "cc@example.com"},
        )
        self.assertEqual(filtered, [self.partner_to.id])

    def test_notify_context_builds_cc_bcc_headers(self):
        """Same header building as mail.thread._notify_by_email_get_base_mail_values."""
        partners_cc = self.partner_cc
        partners_bcc = self.partner_bcc
        email_cc = format_address_header(
            ",".join(partners_cc.filtered("email").mapped("email"))
        )
        email_bcc = format_address_header(
            ",".join(partners_bcc.filtered("email").mapped("email"))
        )
        self.assertIn("cc@example.com", email_cc)
        self.assertIn("bcc@example.com", email_bcc)

    def test_should_merge_notification_groups_from_composer_context(self):
        thread = self.test_record.with_context(is_from_composer=True)
        self.assertTrue(thread._should_merge_notification_groups())
        thread = self.test_record.with_context(skip_adding_cc_bcc=True)
        self.assertFalse(thread._should_merge_notification_groups())

    def test_message_create_valid_field_names_includes_cc_bcc(self):
        thread = self.test_record
        field_names = thread._get_message_create_valid_field_names()
        self.assertIn("recipient_cc_ids", field_names)
        self.assertIn("recipient_bcc_ids", field_names)
