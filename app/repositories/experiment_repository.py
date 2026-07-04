"""
app/repositories/experiment_repository.py — Experiment data access.

Repository for Experiment operations.
"""

from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models import Experiment
from app.repositories.base import BaseRepository, delete_entity_images


class ExperimentRepository(BaseRepository[Experiment]):
    """Repository for Experiment operations."""
    
    def __init__(self, session: Session = None):
        super().__init__(Experiment, session)
    
    def find_by_journal(self, journal_id: int) -> list[Experiment]:
        """
        Find all experiments in a journal, ordered by order_index.
        
        Args:
            journal_id: Journal ID
            
        Returns:
            List of experiments
        """
        return (
            self.session.query(Experiment)
            .filter_by(journal_id=journal_id)
            .order_by(Experiment.order_index)
            .all()
        )
    
    def get_max_order_index(self, journal_id: int) -> int:
        """
        Get maximum order_index for a journal.
        
        Args:
            journal_id: Journal ID
            
        Returns:
            Maximum order_index or 0 if no experiments
        """
        result = (
            self.session.query(func.max(Experiment.order_index))
            .filter_by(journal_id=journal_id)
            .scalar()
        )
        return result or 0
    
    def create_with_order(self, journal_id: int, data: dict) -> Experiment:
        """
        Create experiment with automatic order_index assignment.

        Args:
            journal_id: Journal ID
            data: Experiment data

        Returns:
            Created experiment (not yet committed)
        """
        # M-01: Keep the MAX-read and INSERT in the same DB transaction to
        # shrink the TOCTOU window as much as possible without locking (SQLite
        # does not support SELECT FOR UPDATE; the session-level serialization
        # SQLite uses makes the window small in practice).
        max_order = self.get_max_order_index(journal_id)
        data['journal_id'] = journal_id
        data['order_index'] = max_order + 1
        return self.create(data)
    
    def reorder(self, journal_id: int, experiment_ids: list[int]) -> None:
        """
        Reorder experiments in a journal.
        
        Updates order_index based on position in the list.
        
        Args:
            journal_id: Journal ID
            experiment_ids: List of experiment IDs in desired order
        """
        for index, exp_id in enumerate(experiment_ids, start=1):
            self.session.query(Experiment).filter_by(
                id=exp_id,
                journal_id=journal_id  # Security: ensure it belongs to this journal
            ).update({'order_index': index})
    
    def delete_with_images(self, experiment: Experiment, storage_handler: object) -> None:
        """Delete experiment and all associated images.

        Args:
            experiment: Experiment to delete.
            storage_handler: Storage handler with ``delete()`` method.
        """
        delete_entity_images(experiment, storage_handler)
        self.delete(experiment)
    
    def bulk_create(
        self, 
        journal_id: int, 
        experiments_data: list[dict]
    ) -> list[Experiment]:
        """
        Bulk create experiments for CSV import.
        
        Args:
            journal_id: Journal ID
            experiments_data: List of experiment data dictionaries
            
        Returns:
            List of created experiments (not yet committed)
        """
        # M-01: Read max once before the loop so all new rows are assigned
        # monotonically increasing indices within this batch, avoiding any
        # risk of duplicate indices from parallel single-creates.
        max_order = self.get_max_order_index(journal_id)
        experiments = []
        
        for index, data in enumerate(experiments_data, start=1):
            data['journal_id'] = journal_id
            data['order_index'] = max_order + index
            exp = self.create(data)
            experiments.append(exp)
        
        return experiments
    
