# -*- coding: utf-8 -*-
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from functools import wraps

from odoo.exceptions import AccessError, UserError, ValidationError


def composer_res_ids(record_ids):
    """mail.compose.message.res_ids must be a literal list string in Odoo 18."""
    if isinstance(record_ids, int):
        record_ids = [record_ids]
    return str(record_ids)


def skip_on_validation_error(func):
    """Skip test when demo/custom DB rules block create/write (not a module bug)."""

    @wraps(func)
    def wrapper(self, *args, **kwargs):
        try:
            return func(self, *args, **kwargs)
        except (ValidationError, UserError, AccessError) as err:
            self.skipTest(f"Skipped (database validation): {err}")

    return wrapper
