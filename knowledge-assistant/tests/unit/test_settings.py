"""Settings (pydantic-settings): defaults, derived URLs, and secrets that never show up in logs or reprs."""

from __future__ import annotations

import pytest

from rag.common.settings import Settings


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Settings read environment variables first: start every test from none of ours."""
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)


def make(**kw: object) -> Settings:
    return Settings(_env_file=None, postgres_password="pw-123", litellm_master_key="sk-local-x", **kw)


def test_defaults_are_the_local_stack_and_tracing_off() -> None:
    s = make()
    assert (s.postgres_host, s.postgres_port, s.litellm_base_url) == (
        "localhost",
        5432,
        "http://localhost:4000",
    )
    assert s.app_env == "dev" and s.retrieval_top_k == 5
    assert s.langfuse_public_key == "" and s.trace_salt.get_secret_value() == ""
    assert s.langfuse_host == "https://cloud.langfuse.com" and s.trace_restricted_content is False


def test_database_urls_are_built_from_the_parts() -> None:
    s = make(postgres_host="postgres", postgres_port=5433, postgres_db="kb", postgres_user="u")
    assert s.database_url == "postgresql+psycopg://u:pw-123@postgres:5433/kb"
    assert s.psycopg_dsn == "host=postgres port=5433 dbname=kb user=u password=pw-123"


def test_tracing_secrets_never_appear_in_repr_or_str() -> None:
    s = make(langfuse_secret_key="sk-lf-supersecret", trace_salt="salt-value")
    for text in (repr(s), str(s), str(s.model_dump())):
        assert "sk-lf-supersecret" not in text and "salt-value" not in text
    assert s.langfuse_secret_key.get_secret_value() == "sk-lf-supersecret"


def test_environment_variables_override_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "hosted")
    monkeypatch.setenv("RETRIEVAL_TOP_K", "3")
    s = make()
    assert s.app_env == "hosted" and s.retrieval_top_k == 3


def test_required_secrets_must_be_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    with pytest.raises(ValueError, match="postgres_password"):
        Settings(_env_file=None, litellm_master_key="x")
