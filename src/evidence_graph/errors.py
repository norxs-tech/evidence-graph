# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""Errors that end the program with exit code 2."""


class InputError(Exception):
    """A file or an argument cannot be used. The message is meant for the user."""
