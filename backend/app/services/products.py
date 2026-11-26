import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import ApiError
from app.models.product import Product
from app.repositories.audit import AuditRepository
from app.repositories.categories import CategoryRepository
from app.repositories.products import ProductRepository

STATUSES = {"ativo", "inativo", "arquivado"}


class ProductService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.products = ProductRepository(db)
        self.categories = CategoryRepository(db)

    def list_all(
        self,
        *,
        category_id: uuid.UUID | None = None,
        status: str | None = None,
        include_archived: bool = False,
    ) -> list[Product]:
        return self.products.list_all(
            category_id=category_id, status=status, include_archived=include_archived
        )

    def list_filtered(
        self,
        *,
        category_id: uuid.UUID | None,
        status: str | None,
        include_archived: bool,
        page: int,
        page_size: int,
        search: str | None = None,
    ) -> tuple[list[Product], int]:
        return self.products.list_filtered(
            category_id=category_id,
            status=status,
            include_archived=include_archived,
            page=page,
            page_size=page_size,
            search=search,
        )

    def get(self, product_id: uuid.UUID) -> Product:
        product = self.products.get_by_id(product_id)
        if product is None:
            raise ApiError(
                status_code=404,
                code="PRODUCT_NOT_FOUND",
                message="Produto nao encontrado.",
            )
        return product

    def create(
        self,
        name: str,
        description: str | None,
        category_id: uuid.UUID,
        *,
        actor_id: uuid.UUID,
        actor_email: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> Product:
        self._ensure_category(category_id)
        product = self.products.add(
            Product(
                id=uuid.uuid4(),
                category_id=category_id,
                name=name.strip(),
                description=self._clean_description(description),
                status="ativo",
            )
        )
        self._record(
            "PRODUCT_CREATED",
            product,
            actor_id,
            actor_email,
            ip_address,
            user_agent,
            details={"category_id": str(category_id)},
        )
        return product

    def update(
        self,
        product_id: uuid.UUID,
        changes: dict,
        *,
        actor_id: uuid.UUID,
        actor_email: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> Product:
        product = self.get(product_id)

        if "name" in changes:
            product.name = str(changes["name"]).strip()
        if "description" in changes:
            product.description = self._clean_description(changes["description"])
        if "category_id" in changes:
            category_id = uuid.UUID(str(changes["category_id"]))
            self._ensure_category(category_id)
            product.category_id = category_id
        if "status" in changes:
            status = str(changes["status"])
            if status not in STATUSES:
                raise ApiError(
                    status_code=422,
                    code="INVALID_STATUS",
                    message="Status de produto invalido.",
                )
            product.status = status

        self._record(
            "PRODUCT_UPDATED",
            product,
            actor_id,
            actor_email,
            ip_address,
            user_agent,
            details={"fields": sorted(changes)},
        )
        return product

    def archive(
        self,
        product_id: uuid.UUID,
        *,
        actor_id: uuid.UUID,
        actor_email: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> Product:
        product = self.get(product_id)
        product.status = "arquivado"
        self._record(
            "PRODUCT_ARCHIVED",
            product,
            actor_id,
            actor_email,
            ip_address,
            user_agent,
            details={},
        )
        return product

    def _ensure_category(self, category_id: uuid.UUID) -> None:
        if self.categories.get_by_id(category_id) is None:
            raise ApiError(
                status_code=404,
                code="CATEGORY_NOT_FOUND",
                message="Categoria nao encontrada.",
            )

    @staticmethod
    def _clean_description(value: object) -> str | None:
        if value is None:
            return None
        cleaned = str(value).strip()
        return cleaned or None

    def _record(
        self,
        event_type: str,
        product: Product,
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
            details={"product_id": str(product.id), **details},
        )
        self.db.commit()
