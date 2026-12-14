from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.modules.classification_extraction.schemas import AnnouncementCategory


def _dedupe_str_list(values: list[str] | None) -> list[str]:
    if not values:
        return []
    seen: set[str] = set()
    out: list[str] = []
    for raw in values:
        cleaned = raw.strip()
        if not cleaned:
            continue
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            out.append(cleaned)
    return out


class ProfileResponse(BaseModel):
    full_name: str
    institution_name: str
    degree_program: str | None
    branch: str | None
    academic_year: int | None
    semester: int | None
    graduation_year: int | None
    skills: list[str]
    career_goals: str | None
    updated_at: datetime | None


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    degree_program: str | None = Field(default=None, max_length=100)
    branch: str | None = Field(default=None, max_length=100)
    academic_year: int | None = Field(default=None, ge=1, le=5)
    semester: int | None = Field(default=None, ge=1, le=8)
    graduation_year: int | None = Field(default=None, ge=2020, le=2035)
    skills: list[str] | None = Field(default=None, max_length=50)
    career_goals: str | None = Field(default=None, max_length=1000)

    @field_validator("skills")
    @classmethod
    def clean_skills(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        return _dedupe_str_list(v)


class PreferencesResponse(BaseModel):
    preferred_categories: list[AnnouncementCategory]
    opportunity_interests: list[str]
    technology_interests: list[str]
    career_domains: list[str]
    learning_interests: list[str]


class PreferencesUpdateRequest(BaseModel):
    preferred_categories: list[AnnouncementCategory] = Field(default_factory=list, max_length=8)
    opportunity_interests: list[str] = Field(default_factory=list, max_length=30)
    technology_interests: list[str] = Field(default_factory=list, max_length=30)
    career_domains: list[str] = Field(default_factory=list, max_length=30)
    learning_interests: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("preferred_categories")
    @classmethod
    def dedupe_categories(cls, v: list[AnnouncementCategory]) -> list[AnnouncementCategory]:
        seen: set[str] = set()
        out: list[AnnouncementCategory] = []
        for cat in v:
            if cat not in seen:
                seen.add(cat)
                out.append(cat)
        return out

    @field_validator(
        "opportunity_interests",
        "technology_interests",
        "career_domains",
        "learning_interests",
    )
    @classmethod
    def clean_interest_lists(cls, v: list[str]) -> list[str]:
        return _dedupe_str_list(v)
