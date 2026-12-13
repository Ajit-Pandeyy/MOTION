from dataclasses import dataclass, field


@dataclass(frozen=True)
class FilterPolicy:
    trusted_senders: list[str] = field(default_factory=list)
    trusted_domains: list[str] = field(default_factory=list)
    subject_include_keywords: list[str] = field(
        default_factory=lambda: [
            "hackathon",
            "internship",
            "placement",
            "workshop",
            "seminar",
            "open source",
            "gsoc",
            "notice",
            "scholarship",
            "competition",
            "drive",
            "registration",
            "achievement",
        ]
    )
    subject_exclude_keywords: list[str] = field(
        default_factory=lambda: [
            "unsubscribe",
            "otp",
            "password reset",
            "verification code",
            "newsletter digest",
        ]
    )
    body_keywords: list[str] = field(
        default_factory=lambda: [
            "register",
            "deadline",
            "eligible",
            "eligibility",
            "apply",
            "b.tech",
            "btech",
            "semester",
        ]
    )

    @classmethod
    def from_institution_settings(cls, settings_json: dict | None) -> "FilterPolicy":
        cfg = (settings_json or {}).get("sender_filter") or {}
        defaults = cls()
        return cls(
            trusted_senders=[s.lower() for s in cfg.get("trusted_senders", defaults.trusted_senders)],
            trusted_domains=[d.lower() for d in cfg.get("trusted_domains", defaults.trusted_domains)],
            subject_include_keywords=[
                k.lower() for k in cfg.get("subject_include_keywords", defaults.subject_include_keywords)
            ],
            subject_exclude_keywords=[
                k.lower() for k in cfg.get("subject_exclude_keywords", defaults.subject_exclude_keywords)
            ],
            body_keywords=[k.lower() for k in cfg.get("body_keywords", defaults.body_keywords)],
        )


@dataclass(frozen=True)
class FilterDecision:
    is_relevant: bool
    reason: str
    matched_rules: list[str]


def evaluate_message_relevance(
    sender_email: str,
    subject: str,
    normalized_text: str,
    policy: FilterPolicy,
) -> FilterDecision:
    sender_lower = sender_email.strip().lower()
    domain = sender_lower.split("@", 1)[1] if "@" in sender_lower else ""
    subject_lower = subject.strip().lower()
    body_lower = normalized_text.lower()
    matched: list[str] = []

    for excluded in policy.subject_exclude_keywords:
        if excluded in subject_lower:
            return FilterDecision(
                is_relevant=False,
                reason=f"excluded_subject_keyword:{excluded}",
                matched_rules=[],
            )

    if sender_lower in policy.trusted_senders:
        matched.append(f"trusted_sender:{sender_lower}")
    if domain and domain in policy.trusted_domains:
        matched.append(f"trusted_domain:{domain}")

    for kw in policy.subject_include_keywords:
        if kw in subject_lower:
            matched.append(f"subject_keyword:{kw}")

    for kw in policy.body_keywords:
        if kw in body_lower:
            matched.append(f"body_keyword:{kw}")

    if matched:
        return FilterDecision(is_relevant=True, reason="matched_filter_rules", matched_rules=matched)

    return FilterDecision(is_relevant=False, reason="no_relevance_match", matched_rules=[])
