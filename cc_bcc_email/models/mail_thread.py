from odoo import models, tools
from .mail_mail import format_address_header


class MailThread(models.AbstractModel):
    _inherit = "mail.thread"

    def _get_message_create_valid_field_names(self):
        field_names = super()._get_message_create_valid_field_names()
        field_names.update({"recipient_cc_ids", "recipient_bcc_ids"})
        return field_names

    def _get_cc_bcc_partner_ids_from_context(self):
        partner_ids = set()
        for key in ("partner_cc_ids", "partner_bcc_ids"):
            partners = self.env.context.get(key)
            if partners:
                partner_ids.update(partners.ids)
        return partner_ids

    def _filter_cc_bcc_recipient_ids(self, recipient_ids, mail_values=None):
        mail_values = mail_values or {}
        exclude_ids = self._get_cc_bcc_partner_ids_from_context()
        exclude_emails = set()
        for field_name in ("email_cc", "email_bcc"):
            if mail_values.get(field_name):
                exclude_emails.update(
                    tools.mail.email_normalize_all(mail_values[field_name])
                )
        if not exclude_ids and not exclude_emails:
            return recipient_ids

        partners = self.env["res.partner"].browse(recipient_ids).exists()
        filtered = []
        for partner in partners:
            if partner.id in exclude_ids:
                continue
            partner_emails = tools.mail.email_normalize_all(partner.email or "")
            if partner_emails and all(email in exclude_emails for email in partner_emails):
                continue
            filtered.append(partner.id)
        return filtered

    def _should_merge_notification_groups(self):
        if self.env.context.get("skip_adding_cc_bcc"):
            return False
        if self.env.context.get("is_from_composer"):
            return True
        return bool(
            self.env.context.get("partner_cc_ids")
            or self.env.context.get("partner_bcc_ids")
        )

    def _notify_by_email_get_base_mail_values(self, message, additional_values=None):
        res = super()._notify_by_email_get_base_mail_values(
            message, additional_values=additional_values
        )
        if self.env.context.get("skip_adding_cc_bcc"):
            return res

        partners_cc = self.env.context.get("partner_cc_ids")
        if partners_cc:
            res["email_cc"] = format_address_header(
                ",".join(partners_cc.filtered("email").mapped("email"))
            )

        partners_bcc = self.env.context.get("partner_bcc_ids")
        if partners_bcc:
            res["email_bcc"] = format_address_header(
                ",".join(partners_bcc.filtered("email").mapped("email"))
            )

        return res

    def _notify_by_email_get_final_mail_values(
        self, recipient_ids, mail_values, additional_values=None
    ):
        recipient_ids = self._filter_cc_bcc_recipient_ids(recipient_ids, mail_values)
        return super()._notify_by_email_get_final_mail_values(
            recipient_ids,
            mail_values,
            additional_values=additional_values,
        )

    def _get_explicit_mail_partner_ids(self, message, msg_vals):
        if msg_vals and msg_vals.get("partner_ids"):
            return set(msg_vals["partner_ids"])
        if message:
            return set(message.sudo().partner_ids.ids)
        return set()

    def _notify_get_recipients(self, message, msg_vals, **kwargs):
        rdata = super()._notify_get_recipients(message, msg_vals, **kwargs)

        # Composer / send wizard: only To partners chosen in the form,
        # not every follower on the document (fixes 3 SMTP sends in MailHog).
        if self.env.context.get("is_from_composer") or self.env.context.get(
            "mail_only_explicit_recipients"
        ):
            explicit_pids = self._get_explicit_mail_partner_ids(message, msg_vals)
            if explicit_pids:
                rdata = [r for r in rdata if r.get("id") in explicit_pids]

        if not self._should_merge_notification_groups():
            return rdata
        for pdata in rdata:
            pdata["type"] = "customer"
        return rdata

    def _notify_get_recipients_classify(
        self, message, recipients_data, model_description, msg_vals=None
    ):
        res = super()._notify_get_recipients_classify(
            message, recipients_data, model_description, msg_vals=msg_vals
        )
        if not self._should_merge_notification_groups():
            return res

        ids = []
        customer_data = None
        for rcpt_data in res:
            if rcpt_data["notification_group_name"] == "customer":
                customer_data = rcpt_data
            else:
                ids += rcpt_data["recipients"]
        if not customer_data:
            customer_data = res[0]
            customer_data["notification_group_name"] = "customer"
            customer_data["recipients"] = ids
        else:
            customer_data["recipients"] += ids
        return [customer_data]

    def _notify_thread(self, message, msg_vals=False, **kwargs):
        if message.message_type == "notification":
            self = self.with_context(skip_adding_cc_bcc=True)
        return super()._notify_thread(message, msg_vals, **kwargs)
