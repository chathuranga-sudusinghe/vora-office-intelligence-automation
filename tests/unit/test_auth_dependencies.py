"""Focused composition tests for authentication HTTP dependencies."""

from typing import Any, cast
from unittest.mock import Mock

from sqlalchemy.orm import Session

from vora_oiap.api.dependencies import get_authentication_service
from vora_oiap.core.config import Settings


def test_authentication_repositories_share_the_request_transaction() -> None:
    session = Mock(spec=Session)

    authentication = get_authentication_service(session, Settings(app_env="test"))

    internal = cast(Any, authentication)
    assert internal._identities._session is session
    assert internal._sessions._session is session
