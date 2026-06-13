from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ChildProfileModel(Base):
    __tablename__ = "child_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    child_id: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    modality_weights: Mapped[dict] = mapped_column(JSONB, default=dict)
    concept_mastery: Mapped[dict] = mapped_column(JSONB, default=dict)
    avg_session_depth_s: Mapped[float] = mapped_column(Float, default=0.0)
    time_of_day_pattern: Mapped[dict] = mapped_column(JSONB, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    total_xp: Mapped[int] = mapped_column(Integer, default=0)
    streak_days: Mapped[int] = mapped_column(Integer, default=0)
    last_session_date: Mapped[str | None] = mapped_column(String(20), nullable=True)


class SessionRecordModel(Base):
    __tablename__ = "session_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    child_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    ended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    baseline: Mapped[float] = mapped_column(Float, default=0.0)
    engagement_timeseries: Mapped[list] = mapped_column(JSONB, default=list)
    intervention_log: Mapped[list] = mapped_column(JSONB, default=list)
    concept_log: Mapped[list] = mapped_column(JSONB, default=list)
    grade_results: Mapped[list] = mapped_column(JSONB, default=list)


class TeacherSummaryModel(Base):
    __tablename__ = "teacher_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    child_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    elof_mappings: Mapped[list] = mapped_column(JSONB, default=list)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class ParentUpdateModel(Base):
    __tablename__ = "parent_updates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    child_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
