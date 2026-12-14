"""The baseline only expects failures for explicitly recognized prototype behavior."""
import pytest


class KnownGap(AssertionError):
    pass


def known_gap(reason):
    return pytest.mark.xfail(strict=True, raises=KnownGap, reason=reason)
