# -*- coding: utf-8 -*-
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import TransactionCase, tagged

from odoo.addons.cw_bcc_email.tests.common import skip_on_validation_error


@tagged("post_install", "-at_install", "cw_bcc_email")
class TestCwBccAccountMoveSendWizard(TransactionCase):
    """Account send wizard tests; skip when demo DB validation blocks wizard/invoice."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner_cc = cls.env["res.partner"].create(
            {"name": "Invoice Cc", "email": "invoice.cc@example.com"}
        )
        cls.partner_bcc = cls.env["res.partner"].create(
            {"name": "Invoice Bcc", "email": "invoice.bcc@example.com"}
        )
        cls.mail_template = cls.env["mail.template"].create(
            {
                "name": "Invoice Cc Bcc",
                "model_id": cls.env["ir.model"]._get_id("account.move"),
                "subject": "Invoice",
                "body_html": "<p>Invoice</p>",
                "email_cc": "invoice.cc@example.com",
                "email_bcc": "invoice.bcc@example.com",
            }
        )

    def _get_posted_customer_invoice(self):
        invoice = self.env["account.move"].search(
            [
                ("move_type", "=", "out_invoice"),
                ("state", "=", "posted"),
            ],
            limit=1,
        )
        if not invoice:
            self.skipTest("No posted customer invoice in database")
        return invoice

    def test_partners_from_email_list_deduplicates(self):
        Wizard = self.env["account.move.send.wizard"]
        partners = Wizard._partners_from_email_list(
            "dedupe.wizard@example.com, dedupe.wizard@example.com"
        )
        self.assertEqual(len(partners), 1)
        self.assertEqual(partners.email, "dedupe.wizard@example.com")

    @skip_on_validation_error
    def test_get_sending_settings_excludes_cc_bcc_from_mail_partner_ids(self):
        invoice = self._get_posted_customer_invoice()
        to_partner = invoice.partner_id
        wizard = (
            self.env["account.move.send.wizard"]
            .with_context(active_model="account.move", active_ids=invoice.ids)
            .create(
                {
                    "move_id": invoice.id,
                    "sending_methods": ["email"],
                    "mail_template_id": self.mail_template.id,
                }
            )
        )
        wizard.write(
            {
                "partner_cc_ids": [(6, 0, [self.partner_cc.id])],
                "partner_bcc_ids": [(6, 0, [self.partner_bcc.id])],
                "mail_partner_ids": [
                    (6, 0, [to_partner.id, self.partner_cc.id, self.partner_bcc.id])
                ],
            }
        )
        settings = wizard._get_sending_settings()
        self.assertIn(self.partner_cc.id, settings["partner_cc_ids"])
        self.assertIn(self.partner_bcc.id, settings["partner_bcc_ids"])
        mail_partner_ids = settings.get("mail_partner_ids")
        self.assertTrue(mail_partner_ids)
        self.assertNotIn(self.partner_cc.id, mail_partner_ids)
        self.assertNotIn(self.partner_bcc.id, mail_partner_ids)

    @skip_on_validation_error
    def test_get_default_sending_settings_includes_cc_bcc(self):
        invoice = self._get_posted_customer_invoice()
        invoice.sending_data = {
            "partner_cc_ids": [self.partner_cc.id],
            "partner_bcc_ids": [self.partner_bcc.id],
        }
        settings = self.env["account.move.send"]._get_default_sending_settings(
            invoice,
            from_cron=True,
        )
        self.assertEqual(settings["partner_cc_ids"], [self.partner_cc.id])
        self.assertEqual(settings["partner_bcc_ids"], [self.partner_bcc.id])
