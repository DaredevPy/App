import re
import unicodedata
import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import ApiError
from app.models.category import Category
from app.repositories.audit import AuditRepository
from app.repositories.categories import CategoryRepository


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")
    return slug or "categoria"


class CategoryService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.categories = CategoryRepository(db)

    def list_all(self, *, include_inactive: bool = False) -> list[Category]:
        return self.categories.list_all(include_inactive=include_inactive)

    def list_filtered(
        self,
        *,
        include_inactive: bool,
        page: int,
        page_size: int,
        search: str | None = None,
    ) -> tuple[list[Category], int]:
        return self.categories.list_filtered(
            include_inactive=include_inactive,
            page=page,
            page_size=page_size,
            search=search,
        )

    def get(self, category_id: uuid.UUID) -> Category:
        category = self.categories.get_by_id(category_id)
        if category is None:
            raise ApiError(
                status_code=404,
                code="CATEGORY_NOT_FOUND",
                message="Categoria nao encontrada.",
            )
        return category

    def create(
        self,
        name: str,
        description: str | None,
        *,
        actor_id: uuid.UUID,
        actor_email: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> Category:
        clean_name = name.strip()
        slug = slugify(clean_name)
        if self.categories.get_by_slug(slug) is not None:
            raise ApiError(
                status_code=409,
                code="CATEGORY_SLUG_EXISTS",
                message="Ja existe categoria com este identificador.",
            )

        category = self.categories.add(
            Category(
                id=uuid.uuid4(),
                name=clean_name,
                slug=slug,
                description=self._clean_description(description),
            )
        )
        self._record(
            "CATEGORY_CREATED",
            category,
            actor_id,
            actor_email,
            ip_address,
            user_agent,
            details={"slug": category.slug},
        )
        return category

    def update(
        self,
        category_id: uuid.UUID,
        changes: dict[str, str | None],
        *,
        actor_id: uuid.UUID,
        actor_email: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> Category:
        category = self.get(category_id)

        if "name" in changes:
            clean_name = str(changes["name"]).strip()
            slug = slugify(clean_name)
            existing = self.categories.get_by_slug(slug)
            if existing is not None and existing.id != category.id:
                raise ApiError(
                    status_code=409,
                    code="CATEGORY_SLUG_EXISTS",
                    message="Ja existe categoria com este identificador.",
                )
            category.name = clean_name
            category.slug = slug

        if "description" in changes:
            category.description = self._clean_description(changes["description"])

        self._record(
            "CATEGORY_UPDATED",
            category,
            actor_id,
            actor_email,
            ip_address,
            user_agent,
            details={"fields": sorted(changes)},
        )
        return category

    def deactivate(
        self,
        category_id: uuid.UUID,
        *,
        actor_id: uuid.UUID,
        actor_email: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> Category:
        category = self.get(category_id)
        category.is_active = False
        self._record(
            "CATEGORY_DEACTIVATED",
            category,
            actor_id,
            actor_email,
            ip_address,
            user_agent,
            details={},
        )
        return category

    @staticmethod
    def _clean_description(value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    def _record(
        self,
        event_type: str,
        category: Category,
        actor_id: uuid.UUID,
        actor_email: str,
        ip_address: str | None,
        user_agent: str | None,
        *,
        details: dict,
    ) -> None:
        AuditRepository(self.db).record(
            event_type,
            actor_id=actor_id,
            actor_email=actor_email,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"category_id": str(category.id), **details},
        )
        self.db.commit()
