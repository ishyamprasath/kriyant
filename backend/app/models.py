from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Machine(Base):
    """Machine Twin registry for monitored shop-floor assets."""

    __tablename__ = "machines"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    line: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="nominal", nullable=False)
    approved_limits_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    allowed_actions_json: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AssetProfile(Base):
    __tablename__ = "asset_profiles"

    machine_id: Mapped[str] = mapped_column(ForeignKey("machines.id"), primary_key=True)
    site: Mapped[str] = mapped_column(String(100))
    industry: Mapped[str] = mapped_column(String(80))
    equipment_ref: Mapped[str | None] = mapped_column(String(80))
    source: Mapped[str] = mapped_column(String(16))


class MachineScope(Base):
    __tablename__ = "machine_scopes"
    machine_id: Mapped[str] = mapped_column(ForeignKey("machines.id"), primary_key=True)
    site_id: Mapped[str] = mapped_column(String(36))
    line_id: Mapped[str] = mapped_column(String(36))


class SensorReading(Base):
    """Machine Twin time-series telemetry (simulated for demo)."""

    __tablename__ = "sensor_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    machine_id: Mapped[str] = mapped_column(ForeignKey("machines.id"), index=True, nullable=False)
    metric: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="simulator", nullable=False)


class ExperienceRecord(Base):
    """Experience Twin: consented, reviewed repair history and operator lessons."""

    __tablename__ = "experience_records"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    machine_id: Mapped[str] = mapped_column(ForeignKey("machines.id"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    author_name: Mapped[str] = mapped_column(String(80), nullable=False)
    language_code: Mapped[str] = mapped_column(String(16), default="en-IN", nullable=False)
    record_type: Mapped[str] = mapped_column(String(32), default="reviewed_lesson", nullable=False)
    consent_granted: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reviewed_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    tags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MonitoringRule(Base):
    """Versioned voice-programmed monitoring rule with validation, replay, and supervisor approval."""

    __tablename__ = "monitoring_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    machine_id: Mapped[str] = mapped_column(ForeignKey("machines.id"), index=True, nullable=False)
    author_name: Mapped[str] = mapped_column(String(80), nullable=False)
    author_role: Mapped[str] = mapped_column(String(32), default="operator", nullable=False)
    language_code: Mapped[str] = mapped_column(String(16), default="hi-IN", nullable=False)

    raw_transcript: Mapped[str] = mapped_column(Text, nullable=False)
    corrected_transcript: Mapped[str] = mapped_column(Text, nullable=False)

    metric: Mapped[str | None] = mapped_column(String(64), nullable=True)
    operator: Mapped[str] = mapped_column(String(8), default=">", nullable=False)
    threshold: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_gap_seconds: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    actions_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    status: Mapped[str] = mapped_column(String(32), default="draft", index=True, nullable=False)
    validation_errors_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    readback_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    draft_provider: Mapped[str] = mapped_column(String(64), default="sarvam_105b", nullable=False)

    replay_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    replay_summary_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    approved_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Incident(Base):
    """Evidence-backed incident opened by the durable worker upon a sustained fresh signal."""

    __tablename__ = "incidents"
    __table_args__ = (UniqueConstraint("incident_key", name="uq_incidents_incident_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_key: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    rule_id: Mapped[int] = mapped_column(ForeignKey("monitoring_rules.id"), index=True, nullable=False)
    machine_id: Mapped[str] = mapped_column(ForeignKey("machines.id"), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open", index=True, nullable=False)

    metric: Mapped[str] = mapped_column(String(64), nullable=False)
    peak_value: Mapped[float] = mapped_column(Float, nullable=False)
    sustained_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    evidence_citations_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    alert_message: Mapped[str] = mapped_column(Text, nullable=False)
    assigned_shift: Mapped[str] = mapped_column(String(32), default="Shift A", nullable=False)
    owner_name: Mapped[str] = mapped_column(String(80), default="Unassigned", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DemoTicket(Base):
    """Idempotent demo ERP maintenance ticket tied 1:1 to an incident key."""

    __tablename__ = "demo_tickets"
    __table_args__ = (UniqueConstraint("ticket_key", name="uq_demo_tickets_ticket_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_key: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    ticket_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"), index=True, nullable=False)
    machine_id: Mapped[str] = mapped_column(ForeignKey("machines.id"), index=True, nullable=False)
    priority: Mapped[str] = mapped_column(String(32), default="high", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)
    external_system: Mapped[str] = mapped_column(String(64), default="Demo ERP (Simulated)", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ShiftHandover(Base):
    """Process Twin: unresolved shift handover with Token Factory grounded summary and Bulbul audio."""

    __tablename__ = "shift_handovers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    machine_id: Mapped[str] = mapped_column(ForeignKey("machines.id"), index=True, nullable=False)
    from_shift: Mapped[str] = mapped_column(String(32), nullable=False)
    to_shift: Mapped[str] = mapped_column(String(32), nullable=False)
    outgoing_owner: Mapped[str] = mapped_column(String(80), nullable=False)
    incoming_owner: Mapped[str] = mapped_column(String(80), nullable=False)
    language_code: Mapped[str] = mapped_column(String(16), default="hi-IN", nullable=False)

    unresolved_incident_ids_json: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)
    grounded_summary: Mapped[str] = mapped_column(Text, nullable=False)
    summary_provider: Mapped[str] = mapped_column(String(64), nullable=False)
    summary_model: Mapped[str] = mapped_column(String(64), nullable=False)

    spoken_text: Mapped[str] = mapped_column(Text, nullable=False)
    audio_base64: Mapped[str | None] = mapped_column(Text, nullable=True)
    audio_provider: Mapped[str] = mapped_column(String(64), nullable=False)
    citations_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DurableJob(Base):
    """PostgreSQL-backed durable job queue consumed by the background worker."""

    __tablename__ = "durable_jobs"
    __table_args__ = (UniqueConstraint("dedupe_key", name="uq_durable_jobs_dedupe_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    dedupe_key: Mapped[str | None] = mapped_column(String(160), nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    run_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    locked_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AuditLog(Base):
    """Append-only audit trail for rule drafting, approval, worker execution, and handover."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor: Mapped[str] = mapped_column(String(80), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

class Account(Base):
    __tablename__ = "accounts"

    email: Mapped[str] = mapped_column(String(254), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(20))
    password_hash: Mapped[str] = mapped_column(Text)


class SignupChallenge(Base):
    __tablename__ = "signup_challenges"

    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(254), index=True)
    expires: Mapped[int] = mapped_column(Integer, index=True)


class LoginSession(Base):
    __tablename__ = "login_sessions"

    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(ForeignKey("accounts.email"), index=True)
    expires: Mapped[int] = mapped_column(Integer, index=True)


class DemoMember(Base):
    __tablename__ = "demo_members"
    __table_args__ = (UniqueConstraint("organisation", "seat"),)
    visitor: Mapped[str] = mapped_column(String(64), primary_key=True)
    organisation: Mapped[str] = mapped_column(String(32))
    seat: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DemoUsage(Base):
    __tablename__ = "demo_daily_usage"
    visitor: Mapped[str] = mapped_column(ForeignKey("demo_members.visitor"), primary_key=True)
    day: Mapped[str] = mapped_column(String(10), primary_key=True)
    requests: Mapped[int] = mapped_column(Integer)
    last_used: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
