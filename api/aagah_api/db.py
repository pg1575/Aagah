"""User data: accounts, sign-in sessions, trips, family links, emergency contacts, check-ins, push subscriptions.

SQLite by default (AAGAH_DATABASE_URL to use Postgres in production).
"""
from __future__ import annotations

import datetime as dt
import secrets
from contextlib import contextmanager

from sqlalchemy import (JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, create_engine, event, inspect, select)
from sqlalchemy.types import TypeDecorator
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

from .config import settings


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def token(n: int = 24) -> str:
    return secrets.token_urlsafe(n)


class UTCDateTime(TypeDecorator):
    """A timestamp that always comes back with its UTC offset. SQLite drops the offset when it stores a datetime,
    which made times read back as naive and shown 5h30m off in the app."""
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None and value.tzinfo is not None:
            value = value.astimezone(dt.timezone.utc)
            if dialect.name == 'sqlite':
                value = value.replace(tzinfo=None)
        return value

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None:
            value = value.replace(tzinfo=dt.timezone.utc)
        return value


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
    role: Mapped[str | None] = mapped_column(String(16))     # None, 'moderator' or 'admin'
    created: Mapped[dt.datetime] = mapped_column(UTCDateTime(), default=now)
    trips: Mapped[list['Trip']] = relationship(back_populates='user', cascade='all, delete-orphan')
    contacts: Mapped[list['Contact']] = relationship(back_populates='user', cascade='all, delete-orphan')


class SessionRow(Base):
    __tablename__ = 'sessions'
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: token(32))
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    created: Mapped[dt.datetime] = mapped_column(UTCDateTime(), default=now)
    expires: Mapped[dt.datetime] = mapped_column(UTCDateTime())


class LoginToken(Base):
    __tablename__ = 'login_tokens'
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: token(32))
    email: Mapped[str] = mapped_column(String(320))
    created: Mapped[dt.datetime] = mapped_column(UTCDateTime(), default=now)
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    next_url: Mapped[str] = mapped_column(String(300), default='/')


class PhoneCode(Base):
    """A one-time sign-in code sent by SMS. Only a salted hash of the code is kept."""
    __tablename__ = 'phone_codes'
    id: Mapped[int] = mapped_column(primary_key=True)
    phone: Mapped[str] = mapped_column(String(16), index=True)
    salt: Mapped[str] = mapped_column(String(32))
    code_hash: Mapped[str] = mapped_column(String(64))
    created: Mapped[dt.datetime] = mapped_column(UTCDateTime(), default=now)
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
    share_expires: Mapped[dt.datetime | None] = mapped_column(UTCDateTime())   # family link stops working after this
    share_views: Mapped[int | None] = mapped_column(Integer, default=0)
    share_last_viewed: Mapped[dt.datetime | None] = mapped_column(UTCDateTime())
    created: Mapped[dt.datetime] = mapped_column(UTCDateTime(), default=now)
    updated: Mapped[dt.datetime] = mapped_column(UTCDateTime(), default=now, onupdate=now)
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
    due: Mapped[dt.datetime] = mapped_column(UTCDateTime(), index=True)
    lat: Mapped[float | None] = mapped_column()
    lon: Mapped[float | None] = mapped_column()
    status: Mapped[str] = mapped_column(String(16), default='open')     # open, reminded, done, alerted, cancelled
    reminded_at: Mapped[dt.datetime | None] = mapped_column(UTCDateTime())   # traveller nudged before family
    alerted_at: Mapped[dt.datetime | None] = mapped_column(UTCDateTime())
    contacts_emailed: Mapped[int | None] = mapped_column(Integer)      # emails the mail server accepted
    contacts_attempted: Mapped[int | None] = mapped_column(Integer)
    created: Mapped[dt.datetime] = mapped_column(UTCDateTime(), default=now)
    closed: Mapped[dt.datetime | None] = mapped_column(UTCDateTime())


class PushSub(Base):
    __tablename__ = 'push_subs'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    endpoint: Mapped[str] = mapped_column(Text, unique=True)
    keys: Mapped[dict] = mapped_column(JSON)
    created: Mapped[dt.datetime] = mapped_column(UTCDateTime(), default=now)


class TripAlert(Base):
    __tablename__ = 'trip_alerts'
    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey('trips.id', ondelete='CASCADE'), index=True)
    alert_id: Mapped[str] = mapped_column(String(64))
    headline: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(16))
    created: Mapped[dt.datetime] = mapped_column(UTCDateTime(), default=now)
    trip: Mapped[Trip] = relationship(back_populates='alerts')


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


class AlertRecord(Base):
    """Every official warning Aagah has seen, kept after it leaves the live feed.

    The official fields are stored exactly as issued and never edited. Only the lifecycle columns change:
    last_seen, and replaced_by / replaced_how when a later Update or Cancel names this message.
    """
    __tablename__ = 'alert_records'
    id: Mapped[str] = mapped_column(String(40), primary_key=True)          # SACHET feed identifier
    cap_id: Mapped[str] = mapped_column(String(80), index=True, default='')
    msg_type: Mapped[str] = mapped_column(String(12), default='Alert')
    cap_status: Mapped[str] = mapped_column(String(12), default='Actual')
    references: Mapped[list] = mapped_column(default=list)
    event: Mapped[str] = mapped_column(String(200), default='')
    severity: Mapped[str] = mapped_column(String(12), index=True, default='Unknown')
    urgency: Mapped[str] = mapped_column(String(20), default='')
    certainty: Mapped[str] = mapped_column(String(20), default='')
    headline: Mapped[str] = mapped_column(Text, default='')
    description: Mapped[str] = mapped_column(Text, default='')
    instruction: Mapped[str] = mapped_column(Text, default='')
    sender: Mapped[str] = mapped_column(String(200), index=True, default='')
    area: Mapped[str] = mapped_column(Text, default='')
    language: Mapped[str] = mapped_column(String(12), default='')
    sent: Mapped[str | None] = mapped_column(String(40))
    effective: Mapped[str | None] = mapped_column(String(40))
    expires: Mapped[str | None] = mapped_column(String(40), index=True)
    bbox: Mapped[list] = mapped_column(default=list)                         # [min_lon, min_lat, max_lon, max_lat]
    first_seen: Mapped[dt.datetime] = mapped_column(UTCDateTime(), default=now, index=True)
    last_seen: Mapped[dt.datetime] = mapped_column(UTCDateTime(), default=now)
    replaced_by: Mapped[str | None] = mapped_column(String(40))
    replaced_how: Mapped[str | None] = mapped_column(String(12))             # 'updated' or 'cancelled'


class Report(Base):
    """A traveller's report of conditions (road blocked, landslide, flooding...). Never official.

    Shown to others only after a moderator approves it, and only until it expires (conditions change fast).
    """
    __tablename__ = 'reports'
    id: Mapped[int] = mapped_column(primary_key=True)
    created: Mapped[dt.datetime] = mapped_column(UTCDateTime(), default=now, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey('users.id', ondelete='SET NULL'), index=True)
    kind: Mapped[str] = mapped_column(String(24))
    text: Mapped[str] = mapped_column(Text, default='')
    lat: Mapped[float] = mapped_column()
    lon: Mapped[float] = mapped_column()
    place: Mapped[str] = mapped_column(String(200), default='')
    status: Mapped[str] = mapped_column(String(12), default='pending', index=True)   # pending, approved, rejected, resolved
    expires: Mapped[dt.datetime] = mapped_column(UTCDateTime(), index=True)
    moderated_by: Mapped[int | None] = mapped_column(Integer)
    moderated_at: Mapped[dt.datetime | None] = mapped_column(UTCDateTime())
    reason: Mapped[str] = mapped_column(String(300), default='')


class AuditLog(Base):
    """Who did what in admin and moderation. Rows are only ever added, never edited or deleted by the app."""
    __tablename__ = 'audit_log'
    id: Mapped[int] = mapped_column(primary_key=True)
    created: Mapped[dt.datetime] = mapped_column(UTCDateTime(), default=now, index=True)
    actor_id: Mapped[int | None] = mapped_column(Integer, index=True)
    actor: Mapped[str] = mapped_column(String(80), default='')       # masked, so the log can be shown safely
    action: Mapped[str] = mapped_column(String(40), index=True)
    target: Mapped[str] = mapped_column(String(80), default='')
    detail: Mapped[dict] = mapped_column(default=dict)


class NotificationLog(Base):
    """Every message Aagah tried to send, and what became of it as far as Aagah can know.

    status: sent (handed to the mail server), accepted (the push service took it; delivery to the phone is not
    confirmed), failed, not_sent (no provider set up, written to the server log only), no_device (no push
    subscription for that person). Recipients are stored masked.
    """
    __tablename__ = 'notification_log'
    id: Mapped[int] = mapped_column(primary_key=True)
    created: Mapped[dt.datetime] = mapped_column(UTCDateTime(), default=now, index=True)
    user_id: Mapped[int | None] = mapped_column(Integer, index=True)
    channel: Mapped[str] = mapped_column(String(12))        # email, push, sms
    purpose: Mapped[str] = mapped_column(String(32), index=True)
    to_masked: Mapped[str] = mapped_column(String(80), default='')
    status: Mapped[str] = mapped_column(String(16), index=True)
    detail: Mapped[str] = mapped_column(String(300), default='')


def _add_missing_columns() -> None:
    """create_all makes new tables but never adds columns to old ones; add any nullable column that is missing."""
    insp = inspect(engine)
    for table in Base.metadata.sorted_tables:
        if not insp.has_table(table.name):
            continue
        have = {c['name'] for c in insp.get_columns(table.name)}
        for col in table.columns:
            if col.name in have or not col.nullable:
                continue
            ddl = col.type.compile(dialect=engine.dialect)
            with engine.begin() as c:
                c.exec_driver_sql(f'ALTER TABLE {table.name} ADD COLUMN "{col.name}" {ddl}')


def init_db() -> None:
    from . import images  # noqa: F401  (registers the image_meta table)
    _migrate()
    Base.metadata.create_all(engine)
    _add_missing_columns()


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
