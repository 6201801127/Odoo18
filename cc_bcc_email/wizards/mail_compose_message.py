import itertools
from odoo import api, fields, models, tools


class MailComposeMessage(models.TransientModel):
    _inherit = "mail.compose.message"

    partner_cc_ids = fields.Many2many(
        "res.partner",
        "mail_compose_message_res_partner_cc_rel",
        "wizard_id",
        "partner_id",
        string="Cc",
        compute="_compute_partner_cc_bcc_ids",
        readonly=False,
        store=True,
    )
    partner_bcc_ids = fields.Many2many(
        "res.partner",
        "mail_compose_message_res_partner_bcc_rel",
        "wizard_id",
        "partner_id",
        string="Bcc",
        compute="_compute_partner_cc_bcc_ids",
        readonly=False,
        store=True,
    )

    @api.depends(
        "composition_mode", "model", "parent_id", "res_domain", "res_ids", "template_id"
    )
    def _compute_partner_cc_bcc_ids(self):
        for composer in self:
            if (
                composer.template_id
                and composer.composition_mode == "comment"
                and not composer.composition_batch
            ):
                res_ids = composer._evaluate_res_ids() or [0]
                rendered_values = composer._generate_template_for_composer(
                    res_ids,
                    {"email_cc"},
                    find_or_create_partners=False,
                )[res_ids[0]]
                composer._set_partner_ids_from_mails(
                    rendered_values.get("email_cc"),
                    "partner_cc_ids",
                    replace=True,
                )
                rendered_values = composer._generate_template_for_composer(
                    res_ids,
                    {"email_bcc"},
                    find_or_create_partners=False,
                )[res_ids[0]]
                composer._set_partner_ids_from_mails(
                    rendered_values.get("email_bcc"),
                    "partner_bcc_ids",
                    replace=True,
                )
            elif composer.parent_id and composer.composition_mode == "comment":
                composer.partner_cc_ids = composer.parent_id.partner_cc_ids
                composer.partner_bcc_ids = composer.parent_id.partner_bcc_ids
            elif not composer.template_id:
                composer.partner_cc_ids = False
                composer.partner_bcc_ids = False

    @api.onchange("partner_cc_ids", "partner_bcc_ids")
    def _onchange_partner_cc_bcc_ids(self):
        cc_bcc_ids = self._get_cc_bcc_partner_ids()
        if cc_bcc_ids and self.partner_ids:
            self.partner_ids = self.partner_ids.filtered(
                lambda partner: partner.id not in cc_bcc_ids
            )

    def _set_partner_ids_from_mails(self, email_field, partner_field, replace=False):
        if not email_field:
            if replace:
                setattr(self, partner_field, [(5, 0, 0)])
            return
        mails = tools.email_split(email_field)
        partner_ids = self.env["res.partner"]._find_or_create_from_emails(
            mails,
            additional_values={
                email: {
                    "company_id": self.record_company_id.id,
                }
                for email in itertools.chain(mails, [False])
            },
        )
        if not isinstance(partner_ids, list):
            partner_ids = [partner_ids]
        # One partner per normalized email (no duplicate tags).
        unique_ids = []
        seen = set()
        for partner in partner_ids:
            if not partner:
                continue
            normalized = tools.email_normalize(partner.email)
            if normalized and normalized not in seen:
                seen.add(normalized)
                unique_ids.append(partner.id)
        if replace:
            setattr(self, partner_field, [(6, 0, unique_ids)])
        else:
            for partner_id in unique_ids:
                setattr(self, partner_field, [(4, partner_id)])

    def _get_cc_bcc_partner_ids(self):
        return set(self.partner_cc_ids.ids) | set(self.partner_bcc_ids.ids)

    def _get_to_partner_ids(self):
        cc_bcc_ids = self._get_cc_bcc_partner_ids()
        return [pid for pid in self.partner_ids.ids if pid not in cc_bcc_ids]

    def _generate_template_for_composer(
        self, res_ids, render_fields, find_or_create_partners=True
    ):
        render_results = super()._generate_template_for_composer(
            res_ids,
            render_fields,
            find_or_create_partners=find_or_create_partners,
        )
        cc_bcc_ids = self._get_cc_bcc_partner_ids()
        if not cc_bcc_ids:
            return render_results
        for res_id in res_ids:
            partner_ids = render_results.get(res_id, {}).get("partner_ids")
            if partner_ids:
                render_results[res_id]["partner_ids"] = [
                    partner_id
                    for partner_id in partner_ids
                    if partner_id not in cc_bcc_ids
                ]
        return render_results

    # RENDERING / VALUES GENERATION
    def _prepare_mail_values_rendered(self, res_ids):
        """
        add cc and bcc when send to mail.message
        """
        mail_values = super()._prepare_mail_values_rendered(res_ids)

        for res_id in mail_values:
            mail_values[res_id].update(
                {
                    "partner_ids": self._get_to_partner_ids(),
                    "recipient_cc_ids": self.partner_cc_ids.ids,
                    "recipient_bcc_ids": self.partner_bcc_ids.ids,
                }
            )
        return mail_values

    def _prepare_mail_values(self, res_ids):
        mail_values_all = super()._prepare_mail_values(res_ids)
        to_ids = self._get_to_partner_ids()
        if to_ids:
            for mail_values in mail_values_all.values():
                mail_values["partner_ids"] = to_ids
        cc_bcc_ids = self._get_cc_bcc_partner_ids()
        if not cc_bcc_ids:
            return mail_values_all
        for mail_values in mail_values_all.values():
            if mail_values.get("partner_ids"):
                mail_values["partner_ids"] = [
                    partner_id
                    for partner_id in mail_values["partner_ids"]
                    if partner_id not in cc_bcc_ids
                ]
            if mail_values.get("recipient_ids"):
                mail_values["recipient_ids"] = [
                    command
                    for command in mail_values["recipient_ids"]
                    if command[0] != 4 or command[1] not in cc_bcc_ids
                ]
        return mail_values_all

    # ACTIONS
    def _action_send_mail_comment(self, res_ids):
        """Add context is_from_composer"""
        self.ensure_one()
        # self._set_sale_order_default_to()  # COMMENTED OUT (sale order To): cw_sale
        context = {
            "is_from_composer": True,
            "mail_only_explicit_recipients": True,
            "partner_cc_ids": self.partner_cc_ids,
            "partner_bcc_ids": self.partner_bcc_ids,
        }
        self = self.with_context(**context)
        return super()._action_send_mail_comment(res_ids)   