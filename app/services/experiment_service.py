"""app/services/experiment_service.py — Experiment management service.

Framework-free business logic for experiment operations.
Handles creation, updates, deletion, reordering, and bulk import.
"""

from __future__ import annotations

import base64
import json
import os
import re as _re
import uuid
from typing import Optional, Union

from app.models import Experiment
from app.repositories import ExperimentRepository
from app.schemas import (
    ExperimentSchema,
    ExperimentUpdateSchema,
    BulkExperimentSchema,
    ReorderExperimentsSchema,
)
from app.core import (
    ExperimentServiceError,
    ResourceNotFoundError,
    sanitize_markdown,
)
from app.core.logging_config import get_logger
from app.infrastructure.storage.base import StorageInterface

logger = get_logger(__name__)

# Rich-text fields that require Markdown sanitization before storage.
_RICH_TEXT_FIELDS: tuple[str, ...] = (
    'requirements', 'formulation', 'theory', 'procedure',
    'observation_text', 'reaction', 'result', 'conclusion',
)

# JSON blob fields that must contain valid JSON strings.
_JSON_FIELDS: tuple[str, ...] = (
    'tables_json', 'procedure_json',
    'observation_json', 'study_questions_json',
    'formulation_tables_json',
)

# Image attribute names on the Experiment model.
_IMAGE_FIELDS: dict[str, str] = {
    'theory_image': 'theory_image',
    'graph_image': 'graph_image',
    'observation_image': 'observation_image',
    'observation_image_2': 'observation_image_2',
}

_DATA_URI_RE = _re.compile(r'data:image/[^;]+;base64,(.+)', _re.DOTALL)


class ExperimentService:
    """
    Experiment management service.
    
    Handles experiment CRUD, reordering, and bulk operations.
    Framework-independent - no Flask imports.
    """
    
    def __init__(
        self,
        experiment_repo: Optional[ExperimentRepository] = None,
        storage: Optional[StorageInterface] = None,
    ):
        """
        Initialize experiment service.
        
        Args:
            experiment_repo: Experiment repository
            storage: Storage handler for file operations
        """
        self.experiment_repo = experiment_repo or ExperimentRepository()
        self.storage = storage
    
    def create_experiment(
        self,
        journal_id: int,
        data: ExperimentSchema,
        images: dict = None,
    ) -> Experiment:
        """
        Create a new experiment.
        
        Args:
            journal_id: Parent journal ID
            data: Validated experiment data
            images: Dict of image field names to file objects
                    e.g., {'theory_image': file, 'graph_image': file}
            
        Returns:
            Created experiment
        """
        # Prepare data dict
        exp_data = self._prepare_experiment_data(data)
        
        # Create experiment with auto-ordering
        experiment = self.experiment_repo.create_with_order(journal_id, exp_data)
        self.experiment_repo.flush()  # Get experiment.id

        # Extract any chart PNG data from tables and save as image files
        if self.storage:
            self._save_table_graphs(exp_data, experiment.id)
            self.experiment_repo.update(experiment, {'tables_json': exp_data.get('tables_json')})

        # Handle image uploads
        if images and self.storage:
            self._save_images(experiment, images)
        
        self.experiment_repo.commit()
        
        return experiment
    
    def update_experiment(
        self,
        experiment: Experiment,
        data: ExperimentUpdateSchema,
        images: dict = None,
        delete_images: set = None,
    ) -> Experiment:
        """
        Update an existing experiment.
        
        Args:
            experiment: Experiment to update
            data: Validated update data
            images: Dict of image field names to file objects
            delete_images: Set of image field names to delete
            
        Returns:
            Updated experiment
        """
        # Prepare data dict — exclude None values and image fields so that
        # unsubmitted form fields don't overwrite existing database values.
        exp_data = self._prepare_experiment_data(data, is_update=True)

        # Extract any chart PNG data from tables and save as image files
        if self.storage:
            self._save_table_graphs(exp_data, experiment.id)

        # Update experiment
        experiment = self.experiment_repo.update(experiment, exp_data)
        
        # Handle image deletions
        if delete_images and self.storage:
            self._delete_images(experiment, delete_images)
        
        # Handle image uploads
        if images and self.storage:
            self._save_images(experiment, images)
        
        self.experiment_repo.commit()
        
        return experiment
    
    def delete_experiment(self, experiment: Experiment) -> None:
        """
        Delete experiment and all associated files.
        
        Args:
            experiment: Experiment to delete
        """
        if self.storage:
            self.experiment_repo.delete_with_images(experiment, self.storage)
        else:
            self.experiment_repo.delete(experiment)
        
        self.experiment_repo.commit()
    
    def get_experiment(self, experiment_id: int) -> Experiment:
        """
        Get experiment by ID.
        
        Args:
            experiment_id: Experiment ID
            
        Returns:
            Experiment
            
        Raises:
            ResourceNotFoundError: If experiment not found
        """
        return self.experiment_repo.get_or_fail(experiment_id)
    
    def copy_experiment(self, experiment_id: int, target_journal_id: int) -> Experiment:
        """
        Duplicate an experiment into a target journal.
        Image fields are cleared to prevent shared file-system references between
        the original and the copy (deleting one would otherwise delete the file
        for the other).
        """
        original = self.get_experiment(experiment_id)

        omit = {
            'id', 'journal_id', 'order_index', 'created_at', 'updated_at',
            'theory_image', 'graph_image', 'observation_image', 'observation_image_2',
        }
        exp_data = {
            col.name: getattr(original, col.name)
            for col in original.__table__.columns
            if col.name not in omit
        }

        if exp_data.get('experiment_title'):
            exp_data['experiment_title'] = f"{exp_data['experiment_title']} (Copy)"

        new_exp = self.experiment_repo.create_with_order(target_journal_id, exp_data)
        self.experiment_repo.commit()
        return new_exp

    def get_journal_experiments(self, journal_id: int) -> list[Experiment]:
        """
        Get all experiments in a journal, ordered by order_index.
        
        Args:
            journal_id: Journal ID
            
        Returns:
            List of experiments
        """
        return self.experiment_repo.find_by_journal(journal_id)
    
    def reorder_experiments(
        self,
        journal_id: int,
        data: ReorderExperimentsSchema,
    ) -> None:
        """
        Reorder experiments in a journal.
        
        Args:
            journal_id: Journal ID
            data: Validated reorder data with experiment IDs in desired order
        """
        self.experiment_repo.reorder(journal_id, data.order)
        self.experiment_repo.commit()
    
    def bulk_create_experiments(
        self,
        journal_id: int,
        experiments_data: list[BulkExperimentSchema],
    ) -> list[Experiment]:
        """
        Bulk create experiments from CSV import.
        
        Args:
            journal_id: Parent journal ID
            experiments_data: List of validated experiment data
            
        Returns:
            List of created experiments
        """
        # Convert schemas to dicts
        data_dicts = [self._prepare_experiment_data(exp) for exp in experiments_data]
        
        # Bulk create
        experiments = self.experiment_repo.bulk_create(journal_id, data_dicts)
        self.experiment_repo.commit()
        
        return experiments
    
    def _prepare_experiment_data(
        self,
        data: Union[ExperimentSchema, ExperimentUpdateSchema, BulkExperimentSchema],
        is_update: bool = False,
    ) -> dict:
        """Prepare experiment data dict from schema.

        Sanitizes rich-text fields and validates JSON blobs.

        Args:
            data: Validated experiment schema.
            is_update: When True, None-valued fields and image fields are
                excluded so that unsubmitted form values do not overwrite
                existing database values.

        Returns:
            Dict ready for database insertion or update.
        """
        if is_update:
            # Exclude None values so unsubmitted fields don't wipe the DB.
            # Also exclude image fields — those are managed exclusively by
            # _save_images / _delete_images to prevent accidental erasure.
            _IMAGE_FIELD_NAMES = set(_IMAGE_FIELDS.keys())
            exp_data = {
                k: v for k, v in data.model_dump().items()
                if v is not None and k not in _IMAGE_FIELD_NAMES
            }
        else:
            exp_data = data.model_dump(exclude_none=False)

        for field in _RICH_TEXT_FIELDS:
            if field in exp_data and exp_data[field]:
                exp_data[field] = sanitize_markdown(exp_data[field])

        for field in _JSON_FIELDS:
            if field in exp_data and exp_data[field]:
                try:
                    json.loads(exp_data[field])
                except (ValueError, TypeError):
                    exp_data[field] = '[]'

        return exp_data
    
    def _save_images(self, experiment: Experiment, images: dict) -> None:
        """Save uploaded images for experiment.

        Args:
            experiment: Experiment to attach images to.
            images: Dict of field names to file objects.
        """
        for field_name, attr_name in _IMAGE_FIELDS.items():
            file_obj = images.get(field_name)
            if not file_obj:
                continue

            old_filename = getattr(experiment, attr_name)
            if old_filename:
                self.storage.delete(old_filename)

            filename = self.storage.save(file_obj, f'{field_name}_{experiment.id}')
            setattr(experiment, attr_name, filename)
    
    def _save_table_graphs(self, exp_data: dict, exp_id: int) -> None:
        """Decode base64 chart PNGs embedded in tables_json and persist them.

        Updates ``exp_data['tables_json']`` in-place so the caller stores the
        resolved path rather than the raw base64 blob.

        Args:
            exp_data: Mutable experiment data dict.
            exp_id: Experiment ID (used in filename).
        """
        raw = exp_data.get('tables_json')
        if not raw:
            return
        try:
            tables: list = json.loads(raw)
        except (ValueError, TypeError):
            return

        changed = False
        for i, tbl in enumerate(tables):
            g = tbl.get('graph')
            if not isinstance(g, dict):
                continue
            png_data = g.pop('png_data', None)
            if png_data and isinstance(png_data, str):
                changed |= self._persist_graph_png(tbl, png_data, exp_id, i)
            tbl['graph'] = g

        if changed:
            exp_data['tables_json'] = json.dumps(tables)

    def _persist_graph_png(
        self, tbl: dict, png_data: str, exp_id: int, index: int,
    ) -> bool:
        """Decode and save a single base64 PNG to disk.

        Args:
            tbl: Table dict to annotate with ``graph_path``.
            png_data: Data-URI string.
            exp_id: Experiment ID.
            index: Table index.

        Returns:
            True if a file was written, False otherwise.
        """
        match = _DATA_URI_RE.match(png_data)
        if not match:
            return False
        try:
            raw_bytes = base64.b64decode(match.group(1))
            # C-07: Reject oversized PNG blobs to prevent disk exhaustion.
            # 5 MB is generous for a chart thumbnail; real chart PNGs are
            # rarely larger than a few hundred KB.
            _MAX_PNG_BYTES = 5 * 1024 * 1024
            if len(raw_bytes) > _MAX_PNG_BYTES:
                logger.warning(
                    "Chart PNG rejected: exceeds size limit",
                    extra={"exp_id": exp_id, "index": index,
                            "size_bytes": len(raw_bytes), "limit": _MAX_PNG_BYTES},
                )
                return False
            filename = f'tbl_graph_{exp_id}_{index}_{uuid.uuid4().hex[:8]}.png'
            filepath = os.path.join(self.storage.upload_folder, filename)
            old = tbl.get('graph_path')
            if old:
                self.storage.delete(old)
            with open(filepath, 'wb') as fh:
                fh.write(raw_bytes)
            tbl['graph_path'] = filename
            return True
        except (OSError, ValueError) as exc:
            logger.warning(
                "Failed to persist chart PNG",
                extra={"exp_id": exp_id, "index": index, "error": str(exc)},
            )
            return False

    def _delete_images(self, experiment: Experiment, delete_fields: set[str]) -> None:
        """Delete specified images from experiment.

        Args:
            experiment: Experiment to delete images from.
            delete_fields: Set of image field names to delete.
        """
        for field in _IMAGE_FIELDS:
            if field in delete_fields:
                filename = getattr(experiment, field)
                if filename:
                    self.storage.delete(filename)
                    setattr(experiment, field, None)
    