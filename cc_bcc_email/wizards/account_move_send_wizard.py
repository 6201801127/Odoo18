from odoo import api, fields, models, tools


class AccountMoveSendWizard(models.TransientModel):
    _inherit = "account.move.send.wizard"

    @api.model
    def _partners_from_email_list(self, emails):
        """One partner per email address (avoids duplicate CC/Bcc tags)."""
        Partner = self.env["res.partner"]
        partners = Partner
        seen = set()
        for email in tools.email_split(emails if isinstance(emails, str) else ""):
            normalized = tools.email_normalize(email)
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            found = Partner.search(
                [("email", "in", [email, normalized])],
                limit=1,
            )
            if found:
                partners |= found
            else:
                partners |= Partner.find_or_create(email)
        return partners

    partner_cc_ids = fields.Many2many(
        "res.partner",
        "account_move_send_wizard_res_partner_cc_rel",
        "wizard_id",
        "partner_id",
        string="CC",
    )

    partner_bcc_ids = fields.Many2many(
        "res.partner",
        "account_move_send_wizard_res_partner_bcc_rel",
        "wizard_id",
        "partner_id",
        string="BCC",
    )

    @api.depends('mail_template_id', 'mail_lang')
    def _compute_mail_subject_body_partners(self):
        super()._compute_mail_subject_body_partners()

        for wizard in self:
            wizard.partner_cc_ids = False
            wizard.partner_bcc_ids = False

            template = wizard.mail_template_id

            if not template:
                continue

            if template.email_cc:
                wizard.partner_cc_ids = [
                    (6, 0, self._partners_from_email_list(template.email_cc).ids)
                ]

            if template.email_bcc:
                wizard.partner_bcc_ids = [
                    (6, 0, self._partners_from_email_list(template.email_bcc).ids)
                ]

    def _get_sending_settings(self):
        settings = super()._get_sending_settings()
        settings.update(
            {
                "partner_cc_ids": self.partner_cc_ids.ids,
                "partner_bcc_ids": self.partner_bcc_ids.ids,
            }
        )
        cc_bcc_partner_ids = set(settings["partner_cc_ids"]) | set(
            settings["partner_bcc_ids"]
        )
        if cc_bcc_partner_ids and settings.get("mail_partner_ids"):
            settings["mail_partner_ids"] = [
                partner_id
                for partner_id in settings["mail_partner_ids"]
                if partner_id not in cc_bcc_partner_ids
            ]
        return settings
