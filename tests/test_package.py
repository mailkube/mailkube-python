"""Package surface: version, exports, and the py.typed marker."""

from __future__ import annotations

import asyncio
import importlib.metadata
import pathlib

import httpx
import pytest

import mailkube
from conftest import make_async_client, make_client, ok_handler


def test_version_matches_the_installed_distribution():
    """The reported version must be the released one, not a literal that can drift from it."""
    assert mailkube.__version__ == importlib.metadata.version("mailkube")
    assert mailkube.__version__ != "0.0.0", "the distribution metadata was not found"


def test_user_agent_carries_the_real_version():
    client = mailkube.Mailkube(api_key="mk_test")

    assert client._default_headers()["User-Agent"] == f"mailkube-python/{mailkube.__version__}"


def test_the_user_agent_version_segment_starts_with_a_digit():
    """The contract is `mailkube-<lang>/<version>` — a `v` prefix from the git tag would violate it.

    Deliberately NOT written as `== f"mailkube-python/{__version__}"`: that form is tautological
    and would happily pass on `mailkube-python/v1.0.0`. Asserting the shape is what catches a
    version resolved from the raw tag instead of from PEP 440 distribution metadata.
    """
    user_agent = mailkube.Mailkube(api_key="mk_test")._default_headers()["User-Agent"]
    prefix, slash, version_segment = user_agent.partition("/")

    assert (prefix, slash) == ("mailkube-python", "/")
    assert version_segment[:1].isdigit(), f"stray non-numeric version prefix in {user_agent!r}"


def test_user_agent_suffix_follows_the_sdk_token():
    """A wrapping tool gets attribution without hiding which SDK made the call."""
    client = mailkube.Mailkube(api_key="mk_test", user_agent_suffix="my-cli/1.0.0")
    agent = client._default_headers()["User-Agent"]

    assert agent == f"mailkube-python/{mailkube.__version__} my-cli/1.0.0"


def test_the_async_client_carries_the_user_agent_suffix_too():
    """The option is on both flavours, or an async caller is silently unattributed."""
    client = mailkube.AsyncMailkube(api_key="mk_test", user_agent_suffix="my-cli/1.0.0")

    assert client._default_headers()["User-Agent"] == f"mailkube-python/{mailkube.__version__} my-cli/1.0.0"


_UNSENDABLE_SUFFIXES = [
    "",
    "   ",
    "cli/1.0\ninjected: yes",
    "cli/1.0\rinjected: yes",
    "cli/1.0 \u00e9",
    "cli/1.0 \u00ff",
    "cli/1.0 \U0001f4e7",
]


@pytest.mark.parametrize("client_class", [mailkube.Mailkube, mailkube.AsyncMailkube])
@pytest.mark.parametrize("suffix", _UNSENDABLE_SUFFIXES)
def test_an_unusable_user_agent_suffix_leaves_the_header_untouched(client_class, suffix: str):
    """Blank is a no-op; CR/LF or non-ASCII is dropped rather than cleaned, so no header is unsendable."""
    client = client_class(api_key="mk_test", user_agent_suffix=suffix)

    assert client._default_headers()["User-Agent"] == f"mailkube-python/{mailkube.__version__}"


_UNSENDABLE_VALUES = ["mk_test_\u00e9", "mk_test_\u00ff", "mk_test_\U0001f4e7", "mk_test\nx", "mk_test\rx"]


@pytest.mark.parametrize("client_class", [mailkube.Mailkube, mailkube.AsyncMailkube])
@pytest.mark.parametrize("key", _UNSENDABLE_VALUES)
def test_an_unsendable_api_key_argument_is_refused_without_echoing_it(client_class, key: str):
    with pytest.raises(mailkube.MailkubeError) as raised:
        client_class(api_key=key)

    assert key not in str(raised.value)
    assert "api_key" in str(raised.value)


@pytest.mark.parametrize("client_class", [mailkube.Mailkube, mailkube.AsyncMailkube])
@pytest.mark.parametrize("key", _UNSENDABLE_VALUES)
def test_an_unsendable_api_key_from_the_environment_is_refused(client_class, key: str, monkeypatch):
    monkeypatch.setenv("MAILKUBE_API_KEY", key)

    with pytest.raises(mailkube.MailkubeError) as raised:
        client_class()

    assert key not in str(raised.value)
    assert "MAILKUBE_API_KEY" in str(raised.value)


_SEND = {"from_": "a@example.com", "to": "b@example.com", "subject": "s", "text": "t"}


@pytest.mark.parametrize("key", ["key-\u00e9", "key-\u00ff", "key-\U0001f4e7", "key\nx", "key\rx"])
def test_an_unsendable_idempotency_key_is_refused_before_any_request(key: str):
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return ok_handler(request)

    with pytest.raises(mailkube.MailkubeError) as raised:
        make_client(handler).emails.send(**_SEND, idempotency_key=key)

    assert calls == []
    assert key not in str(raised.value)
    assert "idempotency_key" in str(raised.value)


@pytest.mark.parametrize("key", ["key-\u00e9", "key-\u00ff", "key-\U0001f4e7", "key\nx", "key\rx"])
def test_an_unsendable_idempotency_key_is_refused_before_any_request_async(key: str):
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return ok_handler(request)

    with pytest.raises(mailkube.MailkubeError) as raised:
        asyncio.run(make_async_client(handler).emails.send(**_SEND, idempotency_key=key))

    assert calls == []
    assert key not in str(raised.value)


def test_a_surrounding_space_in_the_user_agent_suffix_is_trimmed():
    client = mailkube.Mailkube(api_key="mk_test", user_agent_suffix="  my-cli/1.0.0  ")

    assert client._default_headers()["User-Agent"].endswith(" my-cli/1.0.0")


def test_public_symbols_are_exported():
    exported = (
        "Mailkube",
        "AsyncMailkube",
        "verify",
        "verify_signature",
        "sign",
        "parse_event",
        "Email",
        "MailkubeError",
        "ErrorName",
        "ScheduledEmail",
        "ScheduledEmailPage",
        "ScheduledEmailListParams",
        "ScheduledEmailUpdateParams",
        "ScheduledEmailBatchUpdateParams",
        "ScheduledEmailBatchCancel",
        "ScheduledEmailBatchUpdate",
        "CanceledScheduledEmail",
        "Pagination",
        "PageSteps",
        "APIKey",
        "APIKeyDomain",
        "APIKeyOrganization",
        "APIKeyPlan",
        "APIKeyQuota",
    )
    for name in exported:
        assert hasattr(mailkube, name)
        assert name in mailkube.__all__


def test_py_typed_marker_ships():
    marker = pathlib.Path(mailkube.__file__).parent / "py.typed"
    assert marker.exists()
