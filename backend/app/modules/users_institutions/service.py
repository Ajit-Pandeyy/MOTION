from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.background_jobs.models import AuditLog
from app.modules.users_institutions.models import Institution, User, UserProfile
from app.modules.users_institutions.schemas import (
    PreferencesResponse,
    PreferencesUpdateRequest,
    ProfileResponse,
    ProfileUpdateRequest,
)


class UserProfileService:
    """Owner-scoped student profile & preferences service."""

    def _get_or_create_profile(self, db: Session, user: User) -> UserProfile:
        profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
        if profile is None:
            profile = UserProfile(
                user_id=user.id,
                interests_json=[],
                skills_json=[],
                preferences_json={},
                digest_enabled=False,
            )
            db.add(profile)
            db.commit()
            db.refresh(profile)
        return profile

    def get_profile(self, db: Session, current_user: User) -> ProfileResponse:
        profile = self._get_or_create_profile(db, current_user)
        inst = db.get(Institution, current_user.institution_id)
        return ProfileResponse(
            full_name=current_user.display_name,
            institution_name=inst.name if inst else "Institution",
            degree_program=profile.degree_program,
            branch=profile.branch,
            academic_year=profile.academic_year,
            semester=profile.semester,
            graduation_year=profile.graduation_year,
            skills=list(profile.skills_json or []),
            career_goals=profile.career_goals,
            updated_at=profile.updated_at,
        )

    def update_profile(
        self,
        db: Session,
        current_user: User,
        payload: ProfileUpdateRequest,
    ) -> ProfileResponse:
        profile = self._get_or_create_profile(db, current_user)
        fields = payload.model_fields_set

        prev_academic = (
            profile.degree_program,
            profile.branch,
            profile.academic_year,
            profile.semester,
            profile.graduation_year,
        )

        if "full_name" in fields and payload.full_name is not None:
            current_user.display_name = payload.full_name.strip()
        if "degree_program" in fields:
            profile.degree_program = payload.degree_program.strip() if payload.degree_program else None
        if "branch" in fields:
            profile.branch = payload.branch.strip() if payload.branch else None
        if "academic_year" in fields:
            profile.academic_year = payload.academic_year
        if "semester" in fields:
            profile.semester = payload.semester
        if "graduation_year" in fields:
            profile.graduation_year = payload.graduation_year
        if "skills" in fields and payload.skills is not None:
            profile.skills_json = payload.skills
        if "career_goals" in fields:
            profile.career_goals = payload.career_goals.strip() if payload.career_goals else None

        new_academic = (
            profile.degree_program,
            profile.branch,
            profile.academic_year,
            profile.semester,
            profile.graduation_year,
        )
        if profile.cohort_verified and new_academic != prev_academic:
            profile.cohort_verified = False
            db.add(
                AuditLog(
                    institution_id=current_user.institution_id,
                    actor_user_id=current_user.id,
                    action="cohort_verification_invalidated",
                    resource_type="user_profile",
                    resource_id=str(profile.id),
                    metadata_json={
                        "user_id": str(current_user.id),
                        "previous_verified": True,
                        "new_verified": False,
                    },
                )
            )

        db.commit()
        db.refresh(current_user)
        db.refresh(profile)
        return self.get_profile(db, current_user)

    def get_preferences(self, db: Session, current_user: User) -> PreferencesResponse:
        profile = self._get_or_create_profile(db, current_user)
        prefs = profile.preferences_json or {}
        return PreferencesResponse(
            preferred_categories=list(prefs.get("preferred_categories", [])),
            opportunity_interests=list(prefs.get("opportunity_interests", [])),
            technology_interests=list(prefs.get("technology_interests", [])),
            career_domains=list(prefs.get("career_domains", [])),
            learning_interests=list(prefs.get("learning_interests", [])),
        )

    def update_preferences(
        self,
        db: Session,
        current_user: User,
        payload: PreferencesUpdateRequest,
    ) -> PreferencesResponse:
        profile = self._get_or_create_profile(db, current_user)
        profile.preferences_json = {
            "preferred_categories": list(payload.preferred_categories),
            "opportunity_interests": list(payload.opportunity_interests),
            "technology_interests": list(payload.technology_interests),
            "career_domains": list(payload.career_domains),
            "learning_interests": list(payload.learning_interests),
        }
        # Keep flat interests_json synchronized
        flat = list(
            dict.fromkeys(
                [
                    *payload.opportunity_interests,
                    *payload.technology_interests,
                    *payload.career_domains,
                    *payload.learning_interests,
                ]
            )
        )
        profile.interests_json = flat
        db.commit()
        db.refresh(profile)
        return self.get_preferences(db, current_user)
