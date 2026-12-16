"""Settings, read from environment variables (see .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PKG = Path(__file__).resolve().parent


def _bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    return default if v is None else v.strip().lower() in ('1', 'true', 'yes', 'on')


@dataclass
class Settings:
    base_url: str = field(default_factory=lambda: os.environ.get('AAGAH_BASE_URL', 'http://localhost:8000').rstrip('/'))
    dev_mode: bool = field(default_factory=lambda: _bool('AAGAH_DEV', True))
    database_url: str = field(default_factory=lambda: os.environ.get('AAGAH_DATABASE_URL',
                                                                     f'sqlite:///{PKG.parent / "aagah_user.sqlite"}'))
    static_db: Path = PKG / 'data' / 'aagah.sqlite'
    climate_npz: Path = PKG / 'data' / 'climate.npz'
    web_dist: Path = field(default_factory=lambda: Path(os.environ.get('AAGAH_WEB_DIST',
                                                                       PKG.parent.parent / 'web' / 'dist')))
    # sign-in
    google_client_id: str = field(default_factory=lambda: os.environ.get('GOOGLE_CLIENT_ID', ''))
    google_client_secret: str = field(default_factory=lambda: os.environ.get('GOOGLE_CLIENT_SECRET', ''))
    session_days: int = 30
    # email (magic links, check-in alerts). Empty host = print to the server log.
    smtp_host: str = field(default_factory=lambda: os.environ.get('SMTP_HOST', ''))
    smtp_port: int = field(default_factory=lambda: int(os.environ.get('SMTP_PORT', '587')))
    smtp_user: str = field(default_factory=lambda: os.environ.get('SMTP_USER', ''))
    smtp_password: str = field(default_factory=lambda: os.environ.get('SMTP_PASSWORD', ''))
    mail_from: str = field(default_factory=lambda: os.environ.get('MAIL_FROM', 'Aagah <no-reply@localhost>'))
    # live data
    open_meteo_url: str = field(default_factory=lambda: os.environ.get('OPEN_METEO_URL', 'https://api.open-meteo.com'))
    sachet_feed: str = field(default_factory=lambda: os.environ.get(
        'SACHET_FEED', 'https://sachet.ndma.gov.in/cap_public_website/rss/rss_india.xml'))
    osrm_url: str = field(default_factory=lambda: os.environ.get('OSRM_URL', 'https://router.project-osrm.org'))
    live_enabled: bool = field(default_factory=lambda: _bool('AAGAH_LIVE', True))
    background_jobs: bool = field(default_factory=lambda: _bool('AAGAH_JOBS', True))
    # web push
    vapid_private_key: str = field(default_factory=lambda: os.environ.get('VAPID_PRIVATE_KEY', ''))
    vapid_public_key: str = field(default_factory=lambda: os.environ.get('VAPID_PUBLIC_KEY', ''))
    vapid_contact: str = field(default_factory=lambda: os.environ.get('VAPID_CONTACT', 'mailto:alerts@localhost'))
    # Instamart (Swiggy MCP). Defaults point at the local stand-in.
    instamart_mcp_url: str = field(default_factory=lambda: os.environ.get('INSTAMART_MCP_URL',
                                                                          'http://127.0.0.1:8765/im'))

    # Phone sign-in. With no provider set, codes are logged (and shown on screen in development mode).
    # MSG91 needs a DLT-registered sender and an approved OTP template; put the template's ID here.
    sms_provider: str = field(default_factory=lambda: os.environ.get('SMS_PROVIDER', '').lower())
    msg91_auth_key: str = field(default_factory=lambda: os.environ.get('MSG91_AUTH_KEY', ''))
    msg91_template_id: str = field(default_factory=lambda: os.environ.get('MSG91_TEMPLATE_ID', ''))
    # AI planner (Claude). Without a key the AI parts are switched off and the rules planner works alone.
    anthropic_api_key: str = field(default_factory=lambda: os.environ.get('ANTHROPIC_API_KEY', ''))
    ai_model: str = field(default_factory=lambda: os.environ.get('AAGAH_AI_MODEL', 'claude-sonnet-5-5'))
    ai_url: str = field(default_factory=lambda: os.environ.get('ANTHROPIC_BASE_URL', 'https://api.anthropic.com').rstrip('/'))
    ai_daily_limit: int = field(default_factory=lambda: int(os.environ.get('AAGAH_AI_DAILY_LIMIT', '40')))

    # Play Store app (Trusted Web Activity): its package name and the SHA-256 fingerprints of the keys that sign it
    # (Play Console > App integrity: the app signing key, and the upload key if you test outside Play).
    android_package: str = field(default_factory=lambda: os.environ.get('ANDROID_PACKAGE', 'in.aagah.app'))
    android_cert_sha256: str = field(default_factory=lambda: os.environ.get('ANDROID_CERT_SHA256', ''))

    # Google Maps Platform key, for phone numbers and opening hours of a facility when a traveller taps (Places API
    # New, Text Search). Server-side only; restrict it to the Places API and your server's IP.
    google_maps_api_key: str = field(default_factory=lambda: os.environ.get('GOOGLE_MAPS_API_KEY', ''))
    # Operations page: comma-separated email:role pairs, e.g. "ops@example.com:super_admin,a@example.com:auditor".
    # Roles: super_admin, tech_ops, alert_ops, data_ops, support, moderator, auditor.
    admin_emails: str = field(default_factory=lambda: os.environ.get('AAGAH_ADMIN_EMAILS', ''))

    @property
    def admins(self) -> dict[str, str]:
        out = {}
        for pair in self.admin_emails.split(','):
            if ':' in pair:
                email, role = pair.rsplit(':', 1)
                out[email.strip().lower()] = role.strip()
        return out

    @property
    def instamart_test_mode(self) -> bool:
        return '127.0.0.1' in self.instamart_mcp_url or 'localhost' in self.instamart_mcp_url

    @property
    def secure_cookies(self) -> bool:
        return self.base_url.startswith('https://')


settings = Settings()
