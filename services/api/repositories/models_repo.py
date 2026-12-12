"""ML model registry repository."""
from __future__ import annotations

from typing import List, Optional

from sqlalchemy.orm import Session

from database.models import MLModel, ModelDeployment, Prediction


class ModelRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, **kwargs) -> MLModel:
        m = MLModel(**kwargs)
        self.db.add(m)
        self.db.commit()
        self.db.refresh(m)
        return m

    def get(self, model_id: str) -> Optional[MLModel]:
        return self.db.get(MLModel, model_id)

    def get_by_name_version(self, name: str, version: str) -> Optional[MLModel]:
        return (
            self.db.query(MLModel)
            .filter(MLModel.name == name, MLModel.version == version)
            .first()
        )

    def get_deployed(self) -> Optional[MLModel]:
        """Return the currently active deployed model."""
        dep = (
            self.db.query(ModelDeployment)
            .filter(ModelDeployment.is_active == True)
            .order_by(ModelDeployment.deployed_at.desc())
            .first()
        )
        return dep.model if dep else None

    def list(self, status: Optional[str] = None) -> List[MLModel]:
        q = self.db.query(MLModel)
        if status:
            q = q.filter(MLModel.status == status)
        return q.order_by(MLModel.created_at.desc()).all()

    def update_status(self, model_id: str, new_status: str) -> Optional[MLModel]:
        m = self.get(model_id)
        if m:
            m.status = new_status
            self.db.commit()
            self.db.refresh(m)
        return m

    def deploy(self, model_id: str, deployed_by: str, environment: str = "production") -> ModelDeployment:
        # Retire current active deployments
        active = (
            self.db.query(ModelDeployment)
            .filter(ModelDeployment.is_active == True, ModelDeployment.environment == environment)
            .all()
        )
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        for d in active:
            d.is_active = False
            d.retired_at = now

        dep = ModelDeployment(
            model_id=model_id,
            environment=environment,
            deployed_by=deployed_by,
        )
        self.db.add(dep)
        self.db.commit()
        self.db.refresh(dep)
        return dep

    def save_prediction(self, **kwargs) -> Prediction:
        p = Prediction(**kwargs)
        self.db.add(p)
        self.db.commit()
        self.db.refresh(p)
        return p

    def get_predictions(self, recording_id: str) -> List[Prediction]:
        return (
            self.db.query(Prediction)
            .filter(Prediction.recording_id == recording_id)
            .order_by(Prediction.created_at.desc())
            .all()
        )
