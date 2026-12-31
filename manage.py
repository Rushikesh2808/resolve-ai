#!/usr/bin/env python

import os
import sys
import secrets


def main():

    # Configure Django settings
    os.environ.setdefault(
        "DJANGO_SETTINGS_MODULE",
        "config.settings"
    )

    # Generate unique development server ID
    if sys.argv[1:2] == ["runserver"]:

        os.environ.setdefault(
            "RESOLVEAI_RUN_ID",
            secrets.token_hex(16)
        )

    try:

        from django.core.management import (
            execute_from_command_line
        )

    except ImportError as exc:

        raise ImportError(
            "Couldn't import Django. "
            "Check your virtual environment."
        ) from exc

    execute_from_command_line(sys.argv)


if __name__ == "__main__":

    main()