"""
app/repositories/base.py — Base repository with common CRUD operations.

Generic repository pattern for database access abstraction.
"""

from typing import TypeVar, Generic, Type, Optional
from sqlalchemy.orm import Session
from app.extensions import db

ModelType = TypeVar('ModelType')

# Image attribute names shared by Experiment (and indirectly by Journal
# through its experiments).  Centralised here so delete helpers in both
# JournalRepository and ExperimentRepository stay DRY.
_IMAGE_FIELDS: tuple[str, ...] = (
    'theory_image',
    'graph_image',
    'observation_image',
    'observation_image_2',
)


class BaseRepository(Generic[ModelType]):
    """
    Base repository with common CRUD operations.
    
    Usage:
        class UserRepository(BaseRepository[User]):
            def __init__(self, session: Session):
                super().__init__(User, session)
    """
    
    def __init__(self, model: Type[ModelType], session: Session = None):
        """
        Initialize repository.
        
        Args:
            model: SQLAlchemy model class
            session: Database session (defaults to db.session)
        """
        self.model = model
        self.session = session or db.session
    
    def get(self, id: int) -> Optional[ModelType]:
        """
        Get entity by ID.
        
        Args:
            id: Primary key
            
        Returns:
            Entity or None if not found
        """
        return self.session.get(self.model, id)
    
    def get_or_fail(self, id: int) -> ModelType:
        """
        Get entity by ID or raise exception.
        
        Args:
            id: Primary key
            
        Returns:
            Entity
            
        Raises:
            ResourceNotFoundError: If entity not found
        """
        entity = self.get(id)
        if not entity:
            from app.core import ResourceNotFoundError
            raise ResourceNotFoundError(self.model.__name__, id)
        return entity
    
    def all(self) -> list[ModelType]:
        """
        Get all entities.
        
        Returns:
            List of all entities
        """
        return self.session.query(self.model).all()
    
    def filter(self, **kwargs) -> list[ModelType]:
        """
        Filter entities by attributes.
        
        Args:
            **kwargs: Field=value pairs to filter by
            
        Returns:
            List of matching entities
        """
        return self.session.query(self.model).filter_by(**kwargs).all()
    
    def first(self, **kwargs) -> Optional[ModelType]:
        """
        Get first entity matching filter.
        
        Args:
            **kwargs: Field=value pairs to filter by
            
        Returns:
            First matching entity or None
        """
        return self.session.query(self.model).filter_by(**kwargs).first()
    
    def create(self, data: dict) -> ModelType:
        """
        Create new entity.
        
        Args:
            data: Dictionary of field values
            
        Returns:
            Created entity (not yet committed)
        """
        entity = self.model(**data)
        self.session.add(entity)
        return entity
    
    def update(self, entity: ModelType, data: dict) -> ModelType:
        """
        Update entity with new data.
        
        Args:
            entity: Entity to update
            data: Dictionary of field values to update
            
        Returns:
            Updated entity (not yet committed)
        """
        for key, value in data.items():
            if hasattr(entity, key):
                setattr(entity, key, value)
        return entity
    
    def delete(self, entity: ModelType) -> None:
        """
        Delete entity.
        
        Args:
            entity: Entity to delete
        """
        self.session.delete(entity)
    
    def commit(self) -> None:
        """Commit current transaction."""
        self.session.commit()
    
    def rollback(self) -> None:
        """Rollback current transaction."""
        self.session.rollback()
    
    def flush(self) -> None:
        """Flush pending changes without committing."""
        self.session.flush()
    
    def exists(self, id: int) -> bool:
        """
        Check if entity with ID exists.
        
        Args:
            id: Primary key
            
        Returns:
            True if exists, False otherwise
        """
        return self.get(id) is not None
    
    def count(self, **kwargs) -> int:
        """
        Count entities matching filter.
        
        Args:
            **kwargs: Field=value pairs to filter by
            
        Returns:
            Count of matching entities
        """
        query = self.session.query(self.model)
        if kwargs:
            query = query.filter_by(**kwargs)
        return query.count()


def delete_entity_images(entity: object, storage_handler: object) -> None:
    """Delete all image files attached to *entity* via the shared image fields.

    Args:
        entity: Any model instance that has the standard image attributes.
        storage_handler: Object with a ``delete(filename)`` method.
    """
    for attr in _IMAGE_FIELDS:
        filename = getattr(entity, attr, None)
        if filename:
            storage_handler.delete(filename)