"""Built-in SaaS Help Center knowledge base and lightweight token-overlap retriever."""

from __future__ import annotations

import math
import re
from collections import Counter

from app.models import KBArticle, RetrievedArticle

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "to", "of",
    "in", "for", "on", "with", "at", "by", "from", "as", "and", "or", "but",
    "i", "me", "my", "we", "our", "you", "your", "it", "this", "that", "can",
    "could", "would", "should", "do", "does", "did", "have", "has", "had",
    "not", "no", "please", "help", "hi", "hello", "thanks", "thank",
}

KB_ARTICLES: list[KBArticle] = [
    KBArticle(
        id="KB-001",
        title="How to request a refund or dispute a duplicate charge",
        category="billing",
        content=(
            "Duplicate charges are automatically refunded within 5–7 business days. "
            "For plan refunds under $100 within 14 days of renewal, go to Settings > Billing > Invoices "
            "and click Request Refund. Refunds over $100 or older than 14 days require manual billing team approval."
        ),
        tags=["refund", "charge", "duplicate", "invoice", "billing", "payment", "overcharged"],
    ),
    KBArticle(
        id="KB-002",
        title="Updating your payment method or fixing a failed invoice",
        category="billing",
        content=(
            "To update your credit card, open Settings > Billing > Payment Methods and add a new card. "
            "Failed invoices are automatically retried 3 times over 7 days. You can manually trigger a retry "
            "from the Invoices tab once a valid card is saved."
        ),
        tags=["card", "credit", "payment", "failed", "declined", "invoice", "subscription", "billing"],
    ),
    KBArticle(
        id="KB-003",
        title="Upgrading, downgrading, or canceling your plan",
        category="billing",
        content=(
            "Plan changes take effect immediately with prorated billing for upgrades and end-of-cycle "
            "changes for downgrades. You can cancel anytime from Settings > Billing > Cancel Plan; your data "
            "remains accessible until the end of the current billing period."
        ),
        tags=["upgrade", "downgrade", "cancel", "plan", "subscription", "prorated", "pricing"],
    ),
    KBArticle(
        id="KB-004",
        title="Resetting your password and recovering locked accounts",
        category="account",
        content=(
            "Click 'Forgot password' on the login screen to receive a reset link valid for 30 minutes. "
            "If you do not receive the email, check your spam folder and allowlist no-reply@ticketpilot.app. "
            "Accounts lock temporarily for 15 minutes after 5 consecutive failed sign-in attempts."
        ),
        tags=["password", "reset", "login", "locked", "sign in", "email", "account"],
    ),
    KBArticle(
        id="KB-005",
        title="Setting up Two-Factor Authentication (2FA) and SSO",
        category="account",
        content=(
            "Enable TOTP 2FA under Settings > Security > Two-Factor Authentication and store your backup codes safely. "
            "Enterprise workspaces can configure SAML 2.0 SSO with Okta or Azure AD by uploading the IdP metadata XML. "
            "If you lose access to your 2FA device and backup codes, contact support for identity verification."
        ),
        tags=["2fa", "mfa", "sso", "saml", "okta", "authenticator", "backup", "codes", "login"],
    ),
    KBArticle(
        id="KB-006",
        title="Troubleshooting HTTP 429 API rate limit errors",
        category="bug",
        content=(
            "Standard Pro plans allow 120 requests/minute per API key; Enterprise plans allow 1,000 requests/minute. "
            "When you hit HTTP 429, read the Retry-After header and apply exponential backoff with jitter. "
            "If you need a sustained higher quota, contact support with your workspace ID."
        ),
        tags=["429", "rate", "limit", "api", "throttle", "backoff", "quota", "error"],
    ),
    KBArticle(
        id="KB-007",
        title="Webhook deliveries failing or timing out",
        category="bug",
        content=(
            "Webhook endpoints must respond with HTTP 2xx within 5 seconds. Failed deliveries are retried "
            "5 times with exponential backoff. Verify your endpoint signature using the X-TicketPilot-Signature "
            "HMAC-SHA256 header and check the Webhook Logs tab for response status codes."
        ),
        tags=["webhook", "timeout", "500", "retry", "signature", "hmac", "delivery", "error", "failing"],
    ),
    KBArticle(
        id="KB-008",
        title="Dashboard loading slowly or showing blank screen (500 error)",
        category="bug",
        content=(
            "Clear your browser cache and disable conflicting extensions, then test in an incognito window. "
            "Check status.ticketpilot.app for any ongoing service incidents. If the 500 error persists, "
            "share your Request ID from the browser Network tab so engineering can inspect server logs."
        ),
        tags=["slow", "blank", "crash", "500", "dashboard", "loading", "bug", "error", "screen"],
    ),
    KBArticle(
        id="KB-009",
        title="Exporting workspace data (CSV / JSON) and GDPR deletion",
        category="account",
        content=(
            "Workspace admins can export all tickets and audit logs as CSV or JSON from Settings > Data Export. "
            "Exports larger than 100 MB are emailed as a signed download link that expires in 24 hours. "
            "For GDPR data deletion requests, submit a verified request through Settings > Privacy."
        ),
        tags=["export", "csv", "json", "gdpr", "delete", "data", "download", "privacy"],
    ),
    KBArticle(
        id="KB-010",
        title="Reporting a suspected security vulnerability or data breach",
        category="security",
        content=(
            "If you suspect unauthorized account access, immediately rotate all API keys in Settings > API Keys "
            "and revoke active sessions. Suspected security vulnerabilities or data breaches are escalated "
            "directly to our Security Team for priority investigation."
        ),
        tags=["security", "breach", "hacked", "unauthorized", "leak", "vulnerability", "compromised", "stolen"],
    ),
    KBArticle(
        id="KB-011",
        title="Submitting a product feature request",
        category="feature_request",
        content=(
            "We review feature requests weekly during product triage. Please include the problem you are trying "
            "to solve, your team size, and any current workarounds. Popular requests are added to our public roadmap."
        ),
        tags=["feature", "request", "roadmap", "suggestion", "integration", "enhancement", "dark mode"],
    ),
    KBArticle(
        id="KB-012",
        title="Managing team members, roles, and permissions",
        category="account",
        content=(
            "Admins can invite teammates under Settings > Team > Invite Member and assign Viewer, Agent, or Admin roles. "
            "Pending invitations expire after 7 days and can be resent from the Team page."
        ),
        tags=["invite", "team", "member", "role", "permission", "admin", "access", "seat"],
    ),
]


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return [t for t in tokens if len(t) > 1 and t not in STOPWORDS]


def retrieve_articles(query: str, top_k: int = 3) -> list[RetrievedArticle]:
    """Lightweight BM25-style TF-IDF retrieval over KB articles (no external vector DB needed)."""
    q_tokens = _tokenize(query)
    if not q_tokens:
        return []

    docs_tokens = [
        _tokenize(f"{a.title} {' '.join(a.tags)} {a.content}")
        for a in KB_ARTICLES
    ]
    n_docs = len(KB_ARTICLES)
    df: Counter[str] = Counter()
    for d in docs_tokens:
        for tok in set(d):
            df[tok] += 1

    scored: list[tuple[float, KBArticle]] = []
    for article, d_tokens in zip(KB_ARTICLES, docs_tokens):
        if not d_tokens:
            continue
        tf = Counter(d_tokens)
        raw_score = 0.0
        for tok in q_tokens:
            if tok in tf:
                idf = math.log((n_docs + 1) / (df[tok] + 1)) + 1.0
                # Slight boost for matches in tags/title
                tag_boost = 1.6 if tok in article.tags or tok in article.title.lower() else 1.0
                raw_score += (1.0 + math.log(tf[tok])) * idf * tag_boost

        # Normalize roughly into [0, 1] for easy threshold interpretation
        norm_score = round(min(1.0, raw_score / 12.0), 3)
        if norm_score > 0:
            scored.append((norm_score, article))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        RetrievedArticle(
            id=a.id,
            title=a.title,
            category=a.category,
            snippet=a.content[:220] + ("..." if len(a.content) > 220 else ""),
            score=score,
        )
        for score, a in scored[:top_k]
    ]
