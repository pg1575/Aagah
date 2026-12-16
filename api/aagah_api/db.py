"""User data: accounts, sign-in sessions, trips, family links, emergency contacts, check-ins, push subscriptions.

SQLite by default (AAGAH_DATABASE_URL to use Postgres in production).
"""
from __future__ import annotations

import datetime as dt
import secrets
from contextlib import contextmanager

from sqlalchemy import (JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, create_engine, event, inspect, select)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

from .config import settings


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def token(n: int = 24) -> str:
    return secrets.token_urlsafe(n)


class Base(DeclarativeBase):
    type_annotation_map = {dict: JSON, list: JSON}


class User(Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str | None] = mapped_column(String(320), unique=True, index=True)    # email or phone, or both
    phone: Mapped[str | None] = mapped_column(String(16), unique=True, index=True)     # +91XXXXXXXXXX
    name: Mapped[str | None] = mapped_column(String(200))
    google_sub: Mapped[str | None] = mapped_column(String(64), unique=True)
    language: Mapped[str] = mapped_column(String(8), default='en')
    prefs: Mapped[dict | None] = mapped_column(JSON)      # notification preferences (see auth.DEFAULT_PREFS)
    created: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    trips: Mapped[list['Trip']] = relationship(back_populates='user', cascade='all, delete-orphan')
    contacts: Mapped[list['Contact']] = relationship(back_populates='user', cascade='all, delete-orphan')


class SessionRow(Base):
    __tablename__ = 'sessions'
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: token(32))
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    created: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    expires: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))


class LoginToken(Base):
    __tablename__ = 'login_tokens'
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: token(32))
    email: Mapped[str] = mapped_column(String(320))
    created: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    next_url: Mapped[str] = mapped_column(String(300), default='/')


class PhoneCode(Base):
    """A one-time sign-in code sent by SMS. Only a salted hash of the code is kept."""
    __tablename__ = 'phone_codes'
    id: Mapped[int] = mapped_column(primary_key=True)
    phone: Mapped[str] = mapped_column(String(16), index=True)
    salt: Mapped[str] = mapped_column(String(32))
    code_hash: Mapped[str] = mapped_column(String(64))
    created: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    next_url: Mapped[str] = mapped_column(String(300), default='/')


class Trip(Base):
    __tablename__ = 'trips'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    title: Mapped[str] = mapped_column(String(200))
    request: Mapped[dict] = mapped_column(JSON)          # what the traveller asked for
    plan: Mapped[dict] = mapped_column(JSON)             # what the planner produced
    start: Mapped[dt.date] = mapped_column()
    end: Mapped[dt.date] = mapped_column()
    lat: Mapped[float] = mapped_column()
    lon: Mapped[float] = mapped_column()
    share_token: Mapped[str | None] = mapped_column(String(64), unique=True)
    share_expires: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    plan_history: Mapped[dict | None] = mapped_column(JSON)     # {'versions': [...older plans], 'pending': proposal}
    created: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
    user: Mapped[User] = relationship(back_populates='trips')
    alerts: Mapped[list['TripAlert']] = relationship(back_populates='trip', cascade='all, delete-orphan')


class Contact(Base):
    __tablename__ = 'contacts'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(32))
    email: Mapped[str | None] = mapped_column(String(320))
    user: Mapped[User] = relationship(back_populates='contacts')


class CheckIn(Base):
    __tablename__ = 'checkins'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    trip_id: Mapped[int | None] = mapped_column(ForeignKey('trips.id', ondelete='SET NULL'))
    note: Mapped[str] = mapped_column(Text, default='')
    due: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), index=True)
    lat: Mapped[float | None] = mapped_column()
    lon: Mapped[float | None] = mapped_column()
    # open -> due (traveller reminded) -> alerted (contacts told after the grace period); or done / cancelled
    status: Mapped[str] = mapped_column(String(16), default='open')
    created: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    closed: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    grace_minutes: Mapped[int | None] = mapped_column(Integer, default=30)
    reminded: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    escalated: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class PushSub(Base):
    __tablename__ = 'push_subs'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    endpoint: Mapped[str] = mapped_column(Text, unique=True)
    keys: Mapped[dict] = mapped_column(JSON)
    created: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class TripAlert(Base):
    __tablename__ = 'trip_alerts'
    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey('trips.id', ondelete='CASCADE'), index=True)
    alert_id: Mapped[str] = mapped_column(String(64))
    headline: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(16))
    created: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    trip: Mapped[Trip] = relationship(back_populates='alerts')


class Notification(Base):
    """Every message Aagah tries to send. 'accepted' means the provider took it, not that a person read it."""
    __tablename__ = 'notifications'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    channel: Mapped[str] = mapped_column(String(12))         # email, push, sms
    purpose: Mapped[str] = mapped_column(String(32))         # checkin_reminder, checkin_overdue, checkin_safe, sos, ...
    target: Mapped[str] = mapped_column(String(80))          # masked address or endpoint host
    dedup_key: Mapped[str] = mapped_column(String(160), unique=True)
    status: Mapped[str] = mapped_column(String(16))          # accepted, logged_only, failed, gone
    detail: Mapped[str] = mapped_column(Text, default='')
    attempts: Mapped[int] = mapped_column(Integer, default=1)
    created: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class Report(Base):
    """A traveller's report of a local problem. Hidden until a moderator publishes it; never shown as official."""
    __tablename__ = 'reports'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey('users.id', ondelete='SET NULL'), index=True)
    kind: Mapped[str] = mapped_column(String(32))
    lat: Mapped[float] = mapped_column()
    lon: Mapped[float] = mapped_column()
    place: Mapped[str | None] = mapped_column(String(200))
    text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default='pending', index=True)   # pending, published, verified, rejected
    flags: Mapped[str] = mapped_column(String(120), default='')      # e.g. contains_phone, contains_email
    note: Mapped[str] = mapped_column(Text, default='')              # moderator's note, shown with verified reports
    created: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    reviewed: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    reviewer: Mapped[str | None] = mapped_column(String(320))
    expires: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))


class AuditLog(Base):
    """What staff did in the operations page: who, which action, when."""
    __tablename__ = 'audit_log'
    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[str] = mapped_column(String(320))
    role: Mapped[str] = mapped_column(String(32))
    action: Mapped[str] = mapped_column(String(64))
    detail: Mapped[str] = mapped_column(Text, default='')
    created: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class ImageMeta(Base):
    """Licence and credit for a Wikimedia Commons file, so pages do not ask Commons each time."""
    __tablename__ = 'image_meta'
    file: Mapped[str] = mapped_column(String(300), primary_key=True)
    data: Mapped[dict | None] = mapped_column(JSON)          # None: no usable free image
    fetched: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


engine = create_engine(settings.database_url, future=True,
                       connect_args={'check_same_thread': False} if settings.database_url.startswith('sqlite') else {})

if settings.database_url.startswith('sqlite'):
    @event.listens_for(engine, 'connect')
    def _fk_on(dbapi_con, _):
        dbapi_con.execute('PRAGMA foreign_keys=ON')
        dbapi_con.execute('PRAGMA journal_mode=WAL')

SessionLocal = sessionmaker(engine, expire_on_commit=False, future=True)


def _migrate() -> None:
    """Bring an older database up to date: users gained a phone column and email became optional."""
    insp = inspect(engine)
    if 'users' not in insp.get_table_names() or 'phone' in {c['name'] for c in insp.get_columns('users')}:
        return
    with engine.begin() as c:
        if engine.dialect.name == 'sqlite':
            c.exec_driver_sql('PRAGMA foreign_keys=OFF')
            c.exec_driver_sql('DROP INDEX IF EXISTS ix_users_email')
            c.exec_driver_sql('CREATE TABLE users_new (id INTEGER PRIMARY KEY, email VARCHAR(320) UNIQUE, '
                              'phone VARCHAR(16) UNIQUE, name VARCHAR(200), google_sub VARCHAR(64) UNIQUE, '
                              'language VARCHAR(8), created DATETIME)')
            c.exec_driver_sql('INSERT INTO users_new (id, email, name, google_sub, language, created) '
                              'SELECT id, email, name, google_sub, language, created FROM users')
            c.exec_driver_sql('DROP TABLE users')
            c.exec_driver_sql('ALTER TABLE users_new RENAME TO users')
            c.exec_driver_sql('CREATE INDEX ix_users_email ON users (email)')
            c.exec_driver_sql('CREATE INDEX ix_users_phone ON users (phone)')
            c.exec_driver_sql('PRAGMA foreign_keys=ON')
        else:
            c.exec_driver_sql('ALTER TABLE users ADD COLUMN phone VARCHAR(16) UNIQUE')
            c.exec_driver_sql('ALTER TABLE users ALTER COLUMN email DROP NOT NULL')
            c.exec_driver_sql('CREATE INDEX ix_users_phone ON users (phone)')


# columns added after the first release: (table, column, SQL type). New nullable columns only.
_ADDED = [('users', 'prefs', 'JSON'), ('trips', 'share_expires', 'TIMESTAMP'), ('trips', 'plan_history', 'JSON'),
          ('checkins', 'grace_minutes', 'INTEGER'), ('checkins', 'reminded', 'TIMESTAMP'),
          ('checkins', 'escalated', 'TIMESTAMP')]


def _add_columns() -> None:
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    with engine.begin() as c:
        for table, col, typ in _ADDED:
            if table in tables and col not in {x['name'] for x in insp.get_columns(table)}:
                if typ == 'JSON' and engine.dialect.name == 'postgresql':
                    typ = 'JSONB'
                if typ == 'TIMESTAMP' and engine.dialect.name == 'postgresql':
                    typ = 'TIMESTAMP WITH TIME ZONE'
                c.exec_driver_sql(f'ALTER TABLE {table} ADD COLUMN {col} {typ}')


def init_db() -> None:
    _migrate()
    _add_columns()
    Base.metadata.create_all(engine)


@contextmanager
def session() -> Session:
    s = SessionLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def get_or_create_phone_user(s: Session, phone: str) -> User:
    u = s.scalar(select(User).where(User.phone == phone))
    if u is None:
        u = User(phone=phone)
        s.add(u)
        s.flush()
    return u


def display_name(u: User) -> str:
    """How to name a traveller to family: their name, else their email's first part, else a masked phone."""
    if u.name:
        return u.name
    if u.email:
        return u.email.split('@')[0]
    return f'Traveller ({u.phone[:3]} ••••• {u.phone[-4:]})' if u.phone else 'Traveller'


def get_or_create_user(s: Session, email: str, name: str | None = None, google_sub: str | None = None) -> User:
    email = email.strip().lower()
    u = s.scalar(select(User).where(User.email == email))
    if u is None:
        u = User(email=email, name=name, google_sub=google_sub)
        s.add(u)
        s.flush()
    else:
        if name and not u.name:
            u.name = name
        if google_sub and not u.google_sub:
            u.google_sub = google_sub
    return u
