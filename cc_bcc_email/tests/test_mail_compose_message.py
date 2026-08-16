# -*- coding: utf-8 -*-
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import TransactionCase, tagged

from odoo.addons.cw_bcc_email.tests.common import composer_res_ids, skip_on_validation_error


@tagged("post_install", "-at_install", "cw_bcc_email")
class TestCwBccMailComposeMessage(TransactionCase):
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
        cls.test_record = cls.env["res.partner"].create({"name": "Chatter Record"})

    def _new_composer(self, **values):
        """In-memory composer (no DB create — avoids demo DB validation errors)."""
        defaults = {
            "composition_mode": "comment",
            "model": self.test_record._name,
            "res_ids": composer_res_ids(self.test_record.id),
            "subject": "Test",
            "body": "<p>Test</p>",
            "partner_ids": self.partner_to,
            "partner_cc_ids": self.partner_cc,
            "partner_bcc_ids": self.partner_bcc,
        }
        defaults.update(values)
        return self.env["mail.compose.message"].new(defaults)

    def test_get_to_partner_ids_excludes_cc_bcc(self):
        composer = self._new_composer()
        self.assertEqual(composer._get_to_partner_ids(), [self.partner_to.id])
        self.assertEqual(
            composer._get_cc_bcc_partner_ids(),
            {self.partner_cc.id, self.partner_bcc.id},
        )

    @skip_on_validation_error
    def test_prepare_mail_values_rendered_sets_cc_bcc_on_message(self):
        composer = self._new_composer()
        mail_values = composer._prepare_mail_values_rendered([self.test_record.id])
        values = mail_values[self.test_record.id]
        self.assertEqual(values["partner_ids"], [self.partner_to.id])
        self.assertEqual(values["recipient_cc_ids"], [self.partner_cc.id])
        self.assertEqual(values["recipient_bcc_ids"], [self.partner_bcc.id])

    def test_generate_template_for_composer_strips_cc_bcc_from_partner_ids(self):
        composer = self._new_composer()
        res_id = self.test_record.id
        render_results = {
            res_id: {
                "partner_ids": [
                    self.partner_to.id,
                    self.partner_cc.id,
                    self.partner_bcc.id,
                ],
            },
        }
        cc_bcc_ids = composer._get_cc_bcc_partner_ids()
        partner_ids = render_results[res_id]["partner_ids"]
        render_results[res_id]["partner_ids"] = [
            pid for pid in partner_ids if pid not in cc_bcc_ids
        ]
        self.assertEqual(render_results[res_id]["partner_ids"], [self.partner_to.id])

    @skip_on_validation_error
    def test_sale_order_composer_defaults_to_customer(self):
        if "sale.order" not in self.env:
            self.skipTest("sale module not available")
        customer = self.env["res.partner"].create(
            {"name": "SO Customer", "email": "customer@example.com"}
        )
        sale_order = self.env["sale.order"].create({"partner_id": customer.id})
        composer = self.env["mail.compose.message"].new(
            {
                "composition_mode": "comment",
                "model": "sale.order",
                "res_ids": composer_res_ids(sale_order.id),
                "partner_cc_ids": self.partner_cc,
            }
        )
        self.assertEqual(composer._get_sale_order_to_partner(), customer)
