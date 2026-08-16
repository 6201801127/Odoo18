import re

from odoo import api, fields, models, tools

# Fallback when Python's legacy parseaddr/getaddresses recurses on bad input.
_EMAIL_FALLBACK_RE = re.compile(
    r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,63}"
)


def safe_email_list(value):
    """Extract plain email addresses without triggering parseaddr recursion."""
    if not value:
        return []
    if isinstance(value, (list, tuple)):
        parts = value
    else:
        parts = [value]
    emails = []
    for part in parts:
        if not part:
            continue
        part = tools.ustr(part)
        try:
            found = tools.mail.email_normalize_all(part)
        except RecursionError:
            found = []
        if not found:
            found = _EMAIL_FALLBACK_RE.findall(part)
        emails.extend(email for email in found if email and "@" in email)
    return list(dict.fromkeys(emails))


def format_address_header(value):
    return ", ".join(safe_email_list(value))


class MailMail(models.Model):
    _inherit = "mail.mail"

    email_bcc = fields.Char("Bcc")

    def _get_cc_bcc_exclude_emails(self):
        return set(safe_email_list(self.email_cc) + safe_email_list(self.email_bcc))

    def _strip_cc_bcc_from_recipient_ids(self):
        exclude_emails = self._get_cc_bcc_exclude_emails()
        if not exclude_emails:
            return
        to_remove = self.recipient_ids.filtered(
            lambda partner: partner.email
            and safe_email_list(partner.email)
            and all(email in exclude_emails for email in safe_email_list(partner.email))
        )
        if to_remove:
            self.with_context(cw_bcc_skip_strip=True).write(
                {"recipient_ids": [(3, partner.id) for partner in to_remove]}
            )

    @api.model
    def _sanitize_cc_bcc_vals(self, vals):
        if vals.get("email_cc"):
            vals["email_cc"] = format_address_header(vals["email_cc"])
        if vals.get("email_bcc"):
            vals["email_bcc"] = format_address_header(vals["email_bcc"])

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._sanitize_cc_bcc_vals(vals)
        mails = super().create(vals_list)
        mails.filtered(
            lambda mail: mail.email_cc or mail.email_bcc
        ).with_context(cw_bcc_skip_strip=True)._strip_cc_bcc_from_recipient_ids()
        return mails

    def write(self, vals):
        if self.env.context.get("cw_bcc_skip_strip"):
            return super().write(vals)
        vals = dict(vals)
        self._sanitize_cc_bcc_vals(vals)
        res = super().write(vals)
        if {"email_cc", "email_bcc", "recipient_ids"} & set(vals.keys()):
            self.filtered(
                lambda mail: mail.email_cc or mail.email_bcc
            )._strip_cc_bcc_from_recipient_ids()
        return res

    def _prepare_outgoing_list(
        self,
        mail_server=False,
        recipients_follower_status=None,
    ):
        self.ensure_one()
        outgoing_list = super()._prepare_outgoing_list(
            mail_server=mail_server,
            recipients_follower_status=recipients_follower_status,
        )
        if not (self.email_cc or self.email_bcc):
            return outgoing_list

        exclude_emails = self._get_cc_bcc_exclude_emails()
        to_entries = []
        for entry in outgoing_list:
            if not entry.get("email_to"):
                continue
            partner = entry.get("partner_id")
            if partner and partner.email:
                partner_emails = safe_email_list(partner.email)
                if partner_emails and all(
                    email in exclude_emails for email in partner_emails
                ):
                    continue
            to_entries.append(entry)

        if not to_entries:
            to_entries = [outgoing_list[0]]

        merged = to_entries[0].copy()
        merged_to = []
        merged_normalized = []
        for entry in to_entries:
            for formatted in entry.get("email_to") or []:
                merged_to.extend(safe_email_list(formatted))
            merged_normalized.extend(entry.get("email_to_normalized") or [])

        merged["email_to"] = list(dict.fromkeys(merged_to))
        cc_emails = safe_email_list(self.email_cc)
        merged["email_cc"] = cc_emails
        merged_normalized = list(
            dict.fromkeys(merged_normalized + cc_emails + safe_email_list(self.email_bcc))
        )
        merged["email_to_normalized"] = merged_normalized

        if self.email_bcc:
            merged.setdefault("headers", {})
            # Plain addresses only — display names break email._parseaddr.
            merged["headers"]["Bcc"] = ", ".join(safe_email_list(self.email_bcc))

        return [merged]
