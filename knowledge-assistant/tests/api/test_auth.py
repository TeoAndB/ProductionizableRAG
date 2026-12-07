"""Who is asking: groups and caller id are read in one place (stage 05), closed by default outside dev."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from rag.service.auth import get_caller_groups, get_caller_id


def request(env: str = "dev", **state: object) -> SimpleNamespace:
    return SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(settings=SimpleNamespace(app_env=env))),
        state=SimpleNamespace(**state),
    )


def test_dev_reads_the_header_and_always_adds_all_employees() -> None:
    assert get_caller_groups(request(), " Trading-Desk ,compliance") == [
        "all-employees",
        "compliance",
        "trading-desk",
    ]
    assert get_caller_groups(request(), None) == ["all-employees"]


def test_outside_dev_the_header_is_ignored_and_no_session_is_401() -> None:
    with pytest.raises(HTTPException) as e:
        get_caller_groups(request("hosted"), "compliance")
    assert e.value.status_code == 401


def test_outside_dev_groups_come_from_the_session() -> None:
    r = request("hosted", user_groups=["investment-committee"])
    assert get_caller_groups(r, "compliance") == ["all-employees", "investment-committee"]


def test_caller_id_is_the_login_name_or_dev() -> None:
    assert get_caller_id(request(user_name="trading")) == "trading"
    assert get_caller_id(request()) == "dev"
