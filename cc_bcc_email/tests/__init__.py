# Tests are read-only: they never change module or core code.
# On demo/custom DBs, @skip_on_validation_error skips tests blocked by Odoo
# validation (not cw_bcc_email bugs). Core logic tests use .new() where possible.

from . import test_mail_core_compatibility
from . import test_mail_mail_utils
from . import test_mail_mail
from . import test_mail_compose_message
from . import test_mail_thread
from . import test_account_move_send_wizard
