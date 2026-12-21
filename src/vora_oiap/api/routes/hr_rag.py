"""HR grounded answer endpoint.

The route owns HTTP concerns only: contract validation, collaborator
injection, and mapping known failures onto stable status codes. Every
retrieval, prompting, and grounding decision stays in ``vora_oiap.services.hr_rag``.
"""

from __future__ import annotations

from typing import Annotated, NoReturn

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError

from vora_oiap.api.dependencies import (
    CurrentSessionContext,
    get_current_session,
    get_embedding_provider,
    get_embedding_repository,
    get_llm_provider,
)
from vora_oiap.core.logging import get_logger
from vora_oiap.core.rate_limit import enforce_rate_limit
from vora_oiap.domain.authorization import AccessContext, evaluate_permission
from vora_oiap.domain.identity import PermissionKey
from vora_oiap.providers.embeddings import EmbeddingProvider
from vora_oiap.providers.llm import LLMProvider
from vora_oiap.providers.openai_embeddings import (
    OpenAIEmbeddingError,
    OpenAIEmbeddingErrorCode,
)
from vora_oiap.providers.openai_llm import OpenAILLMError, OpenAILLMErrorCode
from vora_oiap.repositories.embeddings import EmbeddingRepository
from vora_oiap.schemas.hr_rag import HRAskRequest, HRAskResponse
from vora_oiap.services.hr_rag import HRRAGError, HRRAGErrorCode, answer_hr_question
from vora_oiap.services.hr_retrieval import HRRetrievalError, HRRetrievalErrorCode

router = APIRouter(prefix="/hr", tags=["hr-rag"])

logger = get_logger("api.hr_rag")

INVALID_QUESTION_MESSAGE = "The question could not be answered as submitted."
ANSWER_SERVICE_MESSAGE = "The answering service could not produce a grounded answer."
EVIDENCE_STORE_MESSAGE = "The approved HR evidence store is unavailable."
CONFIGURATION_MESSAGE = "The answering service is not configured."
AUTHORIZATION_MESSAGE = "You are not authorized to use the HR assistant."

_REQUEST_RETRIEVAL_CODES = frozenset(
    {
        HRRetrievalErrorCode.BLANK_QUERY,
        HRRetrievalErrorCode.BLANK_TENANT_ID,
        HRRetrievalErrorCode.INVALID_TOP_K,
    }
)
_SERVER_RAG_CODES = frozenset(
    {
        HRRAGErrorCode.INVALID_MAX_CONTEXT_CHARS,
        HRRAGErrorCode.CONTEXT_BUDGET_TOO_SMALL,
    }
)
_PROVIDER_CONFIGURATION_CODES = frozenset(
    {
        OpenAIEmbeddingErrorCode.MISSING_API_KEY.value,
        OpenAIEmbeddingErrorCode.MISSING_MODEL.value,
        OpenAILLMErrorCode.MISSING_API_KEY.value,
        OpenAILLMErrorCode.MISSING_MODEL.value,
    }
)


def _fail(
    status_code: int,
    message: str,
    *,
    failure_code: str,
    error: Exception,
) -> NoReturn:
    """Log the real failure and return a stable, non-revealing response.

    Only the curated message reaches the client. Provider and service messages
    are never interpolated, so no request, credential, or schema detail can
    leak through an error body.
    """
    logger.warning(
        "HR grounded answer request failed",
        extra={"failure_code": failure_code, "status_code": status_code},
    )
    raise HTTPException(status_code=status_code, detail=message) from error


@router.post(
    "/ask",
    response_model=HRAskResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(enforce_rate_limit)],
)
def ask_hr_question(
    payload: HRAskRequest,
    session_context: Annotated[
        CurrentSessionContext,
        Depends(get_current_session),
    ],
    embedding_provider: Annotated[EmbeddingProvider, Depends(get_embedding_provider)],
    llm_provider: Annotated[LLMProvider, Depends(get_llm_provider)],
    repository: Annotated[EmbeddingRepository, Depends(get_embedding_repository)],
) -> HRAskResponse:
    """Answer one HR question strictly from that tenant's approved HR sources.

    Declared with ``def`` rather than ``async def`` on purpose: the grounded
    answer service performs blocking database and provider I/O, so FastAPI runs
    it in a worker thread instead of stalling the event loop.

    An answer with no supporting evidence is a normal 200 response carrying
    ``insufficient_evidence``; it is not an error.
    """
    principal = session_context.resolved.principal
    permission = evaluate_permission(
        AccessContext.from_principal(principal),
        PermissionKey.HR_CHAT_USE,
    )
    if not permission.allowed or payload.tenant_id != principal.tenant_key:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=AUTHORIZATION_MESSAGE,
        )

    try:
        answer = answer_hr_question(
            question=payload.question,
            tenant_id=principal.tenant_key,
            embedding_provider=embedding_provider,
            llm_provider=llm_provider,
            repository=repository,
        )
    except HRRetrievalError as error:
        if error.code in _REQUEST_RETRIEVAL_CODES:
            _fail(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                INVALID_QUESTION_MESSAGE,
                failure_code=error.code.value,
                error=error,
            )
        _fail(
            status.HTTP_502_BAD_GATEWAY,
            ANSWER_SERVICE_MESSAGE,
            failure_code=error.code.value,
            error=error,
        )
    except HRRAGError as error:
        if error.code is HRRAGErrorCode.BLANK_QUESTION:
            _fail(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                INVALID_QUESTION_MESSAGE,
                failure_code=error.code.value,
                error=error,
            )
        if error.code in _SERVER_RAG_CODES:
            _fail(
                status.HTTP_500_INTERNAL_SERVER_ERROR,
                ANSWER_SERVICE_MESSAGE,
                failure_code=error.code.value,
                error=error,
            )
        _fail(
            status.HTTP_502_BAD_GATEWAY,
            ANSWER_SERVICE_MESSAGE,
            failure_code=error.code.value,
            error=error,
        )
    except (OpenAIEmbeddingError, OpenAILLMError) as error:
        if error.code.value in _PROVIDER_CONFIGURATION_CODES:
            _fail(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                CONFIGURATION_MESSAGE,
                failure_code=error.code.value,
                error=error,
            )
        _fail(
            status.HTTP_502_BAD_GATEWAY,
            ANSWER_SERVICE_MESSAGE,
            failure_code=error.code.value,
            error=error,
        )
    except SQLAlchemyError as error:
        _fail(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            EVIDENCE_STORE_MESSAGE,
            failure_code="evidence_store_unavailable",
            error=error,
        )

    return HRAskResponse.from_domain(answer)
