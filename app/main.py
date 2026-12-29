import logging
from datetime import datetime
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.auth import (create_token, get_current_user, hash_password,
                      require_admin, require_support, verify_password)
from app.database import get_db
from app.models import Comment, Ticket, User
from app.notify import send_status_email
from app.rules import can_change

app = FastAPI(title="Helpdesk")
logger = logging.getLogger(__name__)


class UserCreate(BaseModel):
    email: str = Field(min_length=5)
    password: str = Field(min_length=8)

    @field_validator("password")
    @classmethod
    def not_too_long(cls, value: str) -> str:
        if len(value.encode()) > 72:
            raise ValueError("Password too long")
        return value


class UserOut(BaseModel):
    id: int
    email: str


class TicketCreate(BaseModel):
    title: str = Field(min_length=3)


class TicketUpdate(BaseModel):
    status: Literal["open", "in_progress", "closed"]


class TicketAssign(BaseModel):
    support_id: int


class TicketOut(BaseModel):
    id: int
    title: str
    status: str
    owner_id: int
    assigned_to: int | None


class CommentCreate(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class CommentOut(BaseModel):
    id: int
    text: str
    ticket_id: int
    author_id: int
    created_at: datetime


@app.post("/register", status_code=201)
def register(data: UserCreate, db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="Email already used")
    db.add(User(email=email, password_hash=hash_password(data.password)))
    db.commit()
    return {"message": "Registered"}


@app.post("/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == form.username.lower()))
    if user is None or not verify_password(form.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Wrong email or password")
    return {"access_token": create_token(user.id), "token_type": "bearer"}


@app.get("/support-users", response_model=list[UserOut],
         dependencies=[Depends(require_admin)])
def list_support_users(db: Session = Depends(get_db)):
    query = select(User).where(User.role == "support").order_by(User.id)
    return db.scalars(query).all()


def find_ticket(
    ticket_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None or (user.role == "employee" and ticket.owner_id != user.id):
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


@app.post("/tickets", response_model=TicketOut, status_code=201)
def create_ticket(
    data: TicketCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ticket = Ticket(title=data.title, owner_id=user.id)
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


@app.get("/tickets", response_model=list[TicketOut])
def list_tickets(
    search: str | None = None,
    status: Literal["open", "in_progress", "closed"] | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(Ticket)
    # Employee sees own only. Keep this first.
    if user.role == "employee":
        query = query.where(Ticket.owner_id == user.id)
    if search:
        # lower() on both sides: LAPTOP and laptop both match.
        word = search.lower()
        query = query.where(func.lower(Ticket.title).contains(word, autoescape=True))
    if status:
        query = query.where(Ticket.status == status)
    # Page 1 skips 0, page 2 skips one page, and so on.
    query = query.order_by(Ticket.id).offset((page - 1) * size).limit(size)
    return db.scalars(query).all()


@app.get("/tickets/{ticket_id}", response_model=TicketOut)
def get_ticket(ticket: Ticket = Depends(find_ticket)):
    return ticket


@app.patch("/tickets/{ticket_id}", response_model=TicketOut,
           dependencies=[Depends(require_support)])
def update_ticket(
    data: TicketUpdate,
    ticket: Ticket = Depends(find_ticket),
    db: Session = Depends(get_db),
):
    if not can_change(ticket.status, data.status):
        raise HTTPException(
            status_code=409,
            detail=f"Cannot change {ticket.status} to {data.status}",
        )
    ticket.status = data.status
    db.commit()
    db.refresh(ticket)

    owner = db.get(User, ticket.owner_id)
    # Put a note on the Redis board. Worker sends the email.
    try:
        send_status_email.delay(owner.email, ticket.id, ticket.status)
    except Exception:
        # Status is already saved, so do not fail the request.
        logger.exception("Could not queue email for ticket %s", ticket.id)
    return ticket


@app.patch("/tickets/{ticket_id}/assign", response_model=TicketOut,
           dependencies=[Depends(require_admin)])
def assign_ticket(
    data: TicketAssign,
    ticket: Ticket = Depends(find_ticket),
    db: Session = Depends(get_db),
):
    if ticket.status == "closed":
        raise HTTPException(status_code=409, detail="Ticket is closed")
    person = db.get(User, data.support_id)
    if person is None or person.role != "support":
        raise HTTPException(status_code=400, detail="Not a support person")
    ticket.assigned_to = person.id
    db.commit()
    db.refresh(ticket)
    return ticket


@app.delete("/tickets/{ticket_id}", status_code=204,
            dependencies=[Depends(require_support)])
def delete_ticket(ticket: Ticket = Depends(find_ticket), db: Session = Depends(get_db)):
    # Remove sticky notes first, or Postgres says no.
    db.execute(delete(Comment).where(Comment.ticket_id == ticket.id))
    db.delete(ticket)
    db.commit()


@app.post("/tickets/{ticket_id}/comments", response_model=CommentOut, status_code=201)
def add_comment(
    data: CommentCreate,
    ticket: Ticket = Depends(find_ticket),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if ticket.status == "closed":
        raise HTTPException(status_code=409, detail="Ticket is closed")
    comment = Comment(text=data.text, ticket_id=ticket.id, author_id=user.id)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment


@app.get("/tickets/{ticket_id}/comments", response_model=list[CommentOut])
def list_comments(
    ticket: Ticket = Depends(find_ticket),
    db: Session = Depends(get_db),
):
    query = select(Comment).where(Comment.ticket_id == ticket.id).order_by(Comment.id)
    return db.scalars(query).all()