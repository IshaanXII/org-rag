import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import models, schemas
from ..agents.orchestrator import get_orchestrator
from ..agents.types import AgentError
from ..db import get_db
from ..models import utcnow
from ..security import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=schemas.ChatResponse)
def chat(
    payload: schemas.ChatRequest,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    message = payload.message.strip()
    if not message:
        raise HTTPException(status_code=422, detail="Message cannot be empty")

    conversation: models.Conversation | None = None
    if payload.conversation_id is not None:
        conversation = db.get(models.Conversation, payload.conversation_id)
        if conversation is None or conversation.user_id != user.id:
            raise HTTPException(status_code=404, detail="Conversation not found")

    if conversation is None:
        title = message.replace("\n", " ")[:80]
        conversation = models.Conversation(user_id=user.id, title=title)
        db.add(conversation)
        db.flush()

    history = [
        {"role": item.role, "content": item.content}
        for item in conversation.messages[-8:]
        if item.role in ("user", "assistant")
    ]

    db.add(
        models.Message(conversation_id=conversation.id, role="user", content=message)
    )
    db.commit()

    departments = list(
        db.scalars(select(models.Department).order_by(models.Department.name)).all()
    )
    if payload.department_slugs is not None:
        wanted = {slug.strip().lower() for slug in payload.department_slugs if slug.strip()}
        departments = [department for department in departments if department.slug in wanted]

    try:
        result = get_orchestrator().answer(
            question=message,
            departments=departments,
            user=user,
            history=history,
        )
    except AgentError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception("Unexpected error while answering a chat request")
        raise HTTPException(
            status_code=502,
            detail="The assistant could not complete the request. Check the server logs.",
        ) from exc

    assistant_message = models.Message(
        conversation_id=conversation.id,
        role="assistant",
        content=result.answer,
        sources=result.sources,
        agents_used=result.agents_used,
        warnings=result.warnings,
    )
    db.add(assistant_message)
    conversation.updated_at = utcnow()
    db.commit()

    return schemas.ChatResponse(
        conversation_id=conversation.id,
        answer=result.answer,
        sources=result.sources,
        agents_used=result.agents_used,
        warnings=result.warnings,
    )


@router.get("/conversations", response_model=list[schemas.ConversationOut])
def list_conversations(
    user: models.User = Depends(get_current_user), db: Session = Depends(get_db)
):
    conversations = db.scalars(
        select(models.Conversation)
        .where(models.Conversation.user_id == user.id)
        .options(selectinload(models.Conversation.messages))
        .order_by(models.Conversation.updated_at.desc())
    ).all()
    return [
        schemas.ConversationOut(
            id=conversation.id,
            title=conversation.title,
            created_at=conversation.created_at,
            updated_at=conversation.updated_at,
            message_count=len(conversation.messages),
        )
        for conversation in conversations
    ]


@router.get("/conversations/{conversation_id}", response_model=schemas.ConversationDetail)
def get_conversation(
    conversation_id: int,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conversation = db.get(models.Conversation, conversation_id)
    if conversation is None or conversation.user_id != user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return schemas.ConversationDetail(
        id=conversation.id,
        title=conversation.title,
        messages=[schemas.MessageOut.model_validate(message) for message in conversation.messages],
    )


@router.delete(
    "/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_conversation(
    conversation_id: int,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conversation = db.get(models.Conversation, conversation_id)
    if conversation is None or conversation.user_id != user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    db.delete(conversation)
    db.commit()
