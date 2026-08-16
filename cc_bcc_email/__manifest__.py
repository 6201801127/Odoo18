{
    "name": "Email CC and BCC",
    "summary": "This module enables sending mail to CC and BCC partners in mail composer form.",  # noqa: E501
    "version": "18.0.1.0.12",
    "development_status": "Alpha",
    "category": "Social",
    "website": "",
    "author": "Ajay umar Ravidas",
    "maintainers": ["Ajay Kumar Ravidas"],
    "license": "AGPL-3",
    "application": False,
    "installable": True,
    "preloadable": True,
    "depends": [
        "mail",
        "account",
        "sale",
        # "cw_sale"
    ],
    "data": [
        "views/mail_mail_views.xml",
        "views/mail_message_views.xml",
        "views/mail_template_views.xml",
        "wizards/mail_compose_message_view.xml",
        "wizards/mail_template_preview_view.xml",
        "wizards/account_move_send_wizard_view.xml",
    ],
}