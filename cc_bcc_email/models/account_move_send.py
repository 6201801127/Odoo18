from odoo import api, models, tools


class AccountMoveSend(models.AbstractModel):
    _inherit = "account.move.send"

    @api.model
    def _get_default_mail_partner_ids(self, move, mail_template, mail_lang):
        """Return To partners only; Cc/Bcc are handled separately."""
        partners = self.env["res.partner"].with_company(move.company_id)
        if mail_template.email_to:
            email_to = self._get_mail_default_field_value_from_template(
                mail_template, mail_lang, move, "email_to"
            )
            for mail_data in tools.email_split(email_to):
                partners |= partners.find_or_create(mail_data)
        if mail_template.partner_to:
            partner_to = self._get_mail_default_field_value_from_template(
                mail_template, mail_lang, move, "partner_to"
            )
            partner_ids = mail_template._parse_partner_to(partner_to)
            partners |= self.env["res.partner"].sudo().browse(partner_ids).exists()
        return partners.filtered("email")

    @api.model
    def _get_default_sending_settings(self, move, from_cron=False, **custom_settings):
        vals = super()._get_default_sending_settings(
            move,
            from_cron=from_cron,
            **custom_settings,
        )

        def _get_partner_ids(key):
            if key in custom_settings:
                return custom_settings.get(key) or []
            if from_cron:
                return (move.sending_data or {}).get(key) or []
            return []

        vals.update(
            {
                "partner_cc_ids": _get_partner_ids("partner_cc_ids"),
                "partner_bcc_ids": _get_partner_ids("partner_bcc_ids"),
            }
        )
        return vals

    @api.model
    def _send_mail(self, move, mail_template, **kwargs):
        partner_ids = kwargs.get("partner_ids", [])
        author_id = kwargs.pop("author_id")
        partner_cc_ids = kwargs.pop("partner_cc_ids", [])
        partner_bcc_ids = kwargs.pop("partner_bcc_ids", [])

        partner_model = self.env["res.partner"]
        partners_cc = partner_model.browse(partner_cc_ids).filtered("email")
        partners_bcc = partner_model.browse(partner_bcc_ids).filtered("email")
        from .mail_mail import format_address_header

        email_cc = (
            format_address_header(",".join(partners_cc.mapped("email")))
            if partners_cc
            else False
        )
        email_bcc = (
            format_address_header(",".join(partners_bcc.mapped("email")))
            if partners_bcc
            else False
        )
        cc_bcc_partner_ids = set(partners_cc.ids) | set(partners_bcc.ids)
        kwargs["partner_ids"] = [
            pid for pid in partner_ids if pid not in cc_bcc_partner_ids
        ]

        new_message = move.with_context(
            no_document=True,
            no_new_invoice=True,
            mail_notify_author=author_id in partner_ids,
            email_notification_allow_footer=True,
            mail_only_explicit_recipients=True,
            partner_cc_ids=partners_cc,
            partner_bcc_ids=partners_bcc,
        ).message_post(
            message_type="comment",
            **kwargs,
            **{
                "email_layout_xmlid": self._get_mail_layout(),
                "email_add_signature": not mail_template,
                "mail_auto_delete": mail_template.auto_delete,
                "mail_server_id": mail_template.mail_server_id.id,
                "reply_to_force_new": False,
            },
        )

        mail_mails = self.env["mail.mail"].search(
            [("mail_message_id", "=", new_message.id)]
        )
        for mail_mail in mail_mails:
            mail_vals = {}
            if email_cc:
                mail_vals["email_cc"] = email_cc
            if email_bcc:
                mail_vals["email_bcc"] = email_bcc
            if cc_bcc_partner_ids:
                mail_vals["recipient_ids"] = [
                    (3, partner_id) for partner_id in cc_bcc_partner_ids
                ]
            if mail_vals:
                mail_mail.write(mail_vals)
        if mail_mails:
            self.env.flush_all()

        # ---------------------------------
        # ATTACHMENTS
        # ---------------------------------

        new_message.attachment_ids.invalidate_recordset(
            ['res_id', 'res_model'],
            flush=False,
        )

        if new_message.attachment_ids.ids:
            self.env.cr.execute(
                "UPDATE ir_attachment SET res_id = NULL WHERE id IN %s",
                [tuple(new_message.attachment_ids.ids)]
            )

        new_message.attachment_ids.write({
            'res_model': new_message._name,
            'res_id': new_message.id,
        })

    @api.model
    def _get_mail_params(self, move, move_data):
        params = super()._get_mail_params(move, move_data)
        params.update(
            {
                "partner_cc_ids": move_data.get("partner_cc_ids", []),
                "partner_bcc_ids": move_data.get("partner_bcc_ids", []),
            }
        )
        return params