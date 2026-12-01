from datetime import date
from typing import Optional

from sqlalchemy import BigInteger, Date, ForeignKey, String, Text, ForeignKeyConstraint
from sqlalchemy.orm import Mapped, mapped_column

from connection import Base

class Meeting(Base):
    __tablename__ = 'meetings'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    meeting_date: Mapped[date] = mapped_column(Date, nullable=False)
    decision: Mapped[str] = mapped_column(Text, nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    next_meeting: Mapped[Optional[date]] = mapped_column(Date)

class MeetingAttendee(Base):
    __tablename__ = 'meeting_attendees'

    meeting_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('meetings.id', ondelete='CASCADE'), primary_key=True)
    username: Mapped[str] = mapped_column(String(20), primary_key=True)

class TodoItem(Base):
    __tablename__ = 'todo_items'
    __table_args__ = (
        ForeignKeyConstraint(
            ['meeting_id', 'assignee_name'],
            ['meeting_attendees.meeting_id', 'meeting_attendees.username'],
            ondelete='CASCADE'
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    meeting_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('meetings.id', ondelete='CASCADE'), nullable=False)
    # NULL이면 FK 검사 안 함 → 담당자 없는 할 일 가능
    task: Mapped[str] = mapped_column(Text)
    assignee_name: Mapped[Optional[str]] = mapped_column(String(20))
    due_date: Mapped[Optional[date]] = mapped_column(Date)
