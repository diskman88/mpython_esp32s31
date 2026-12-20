# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Message selection without changing the system locale."""
try:
    from firmware_language import IS_ENGLISH
except ImportError:
    IS_ENGLISH = False


def localized_text(chinese, english):
    return (chinese, english)[bool(IS_ENGLISH)]


def print_i18n(chinese, english, *args, **kwargs):
    output = kwargs.pop("printer", print)
    output(localized_text(chinese, english), *args, **kwargs)
