"""Persistence for claim packages and owner approval decisions."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from claimpaw.config import workflow_store_dir
from claimpaw.schemas.claim import ClaimPackage, ClaimStatus
from claimpaw.security.authz import require_owner


class WorkflowStore:
    def __init__(self, root: Path | None = None, table_name: str | None = None) -> None:
        self.table_name = table_name if table_name is not None else (
            None if root is not None else os.getenv("CLAIMPAW_WORKFLOW_TABLE")
        )
        self._table = None
        self.root = root
        if self.table_name:
            import boto3

            self._table = boto3.resource("dynamodb").Table(self.table_name)
            return
        self.root = root or workflow_store_dir()
        self.root.mkdir(parents=True, exist_ok=True)

    def _owner_dir(self, owner_id: str) -> Path:
        path = self.root / owner_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _package_path(self, owner_id: str, package_id: str) -> Path:
        return self._owner_dir(owner_id) / "packages" / f"{package_id}.json"

    def _approval_path(self, owner_id: str, package_id: str) -> Path:
        return self._owner_dir(owner_id) / "approvals" / f"{package_id}.json"

    def _approval_key(self, package_id: str) -> str:
        return f"{package_id}#approval"

    def save_package(self, package: ClaimPackage | dict) -> dict:
        payload = package.model_dump(mode="json") if hasattr(package, "model_dump") else dict(package)
        owner_id = payload["owner_id"]
        package_id = payload["package_id"]
        if self._table is not None:
            self._table.put_item(
                Item={
                    "owner_id": owner_id,
                    "package_id": package_id,
                    "record_type": "package",
                    "payload": json.dumps(payload),
                }
            )
            return payload
        path = self._package_path(owner_id, package_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload

    def get_package(self, package_id: str, owner_id: str) -> dict:
        if self._table is not None:
            item = self._table.get_item(
                Key={"owner_id": owner_id, "package_id": package_id}
            ).get("Item")
            if item and item.get("record_type") == "package":
                return json.loads(item["payload"])
            try:
                response = self._table.query(
                    IndexName="package_id-index",
                    KeyConditionExpression="package_id = :package_id",
                    ExpressionAttributeValues={":package_id": package_id},
                )
            except Exception:
                raise FileNotFoundError(f"Package {package_id} was not found.") from None
            items = [row for row in response.get("Items", []) if row.get("record_type") == "package"]
            if not items:
                raise FileNotFoundError(f"Package {package_id} was not found.")
            payload = json.loads(items[0]["payload"])
            require_owner(payload["owner_id"], owner_id, f"package {package_id}")
            return payload
        for path in self.root.glob(f"*/packages/{package_id}.json"):
            payload = json.loads(path.read_text(encoding="utf-8"))
            require_owner(payload["owner_id"], owner_id, f"package {package_id}")
            return payload
        raise FileNotFoundError(f"Package {package_id} was not found.")

    def list_packages(self, owner_id: str) -> list[dict]:
        if self._table is not None:
            response = self._table.query(
                KeyConditionExpression="owner_id = :owner_id",
                ExpressionAttributeValues={":owner_id": owner_id},
            )
            packages = [
                json.loads(item["payload"])
                for item in response.get("Items", [])
                if item.get("record_type") == "package"
            ]
            return sorted(packages, key=lambda item: item["package_id"])
        folder = self._owner_dir(owner_id) / "packages"
        if not folder.exists():
            return []
        return [
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(folder.glob("*.json"))
        ]

    def save_approval(self, approval: dict) -> dict:
        owner_id = approval["owner_id"]
        package_id = approval["package_id"]
        if self._table is not None:
            self._table.put_item(
                Item={
                    "owner_id": owner_id,
                    "package_id": self._approval_key(package_id),
                    "record_type": "approval",
                    "payload": json.dumps(approval),
                }
            )
            return approval
        path = self._approval_path(owner_id, package_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(approval, indent=2), encoding="utf-8")
        return approval

    def get_approval(self, package_id: str, owner_id: str) -> dict:
        self.get_package(package_id, owner_id)
        if self._table is not None:
            item = self._table.get_item(
                Key={"owner_id": owner_id, "package_id": self._approval_key(package_id)}
            ).get("Item")
            if not item:
                raise FileNotFoundError(f"No approval request exists for {package_id}.")
            return json.loads(item["payload"])
        path = self._approval_path(owner_id, package_id)
        if not path.exists():
            raise FileNotFoundError(f"No approval request exists for {package_id}.")
        return json.loads(path.read_text(encoding="utf-8"))

    def decide(
        self,
        package_id: str,
        owner_id: str,
        *,
        approved: bool,
        note: str | None = None,
    ) -> dict:
        package = self.get_package(package_id, owner_id)
        approval = self.get_approval(package_id, owner_id)
        status = (
            ClaimStatus.APPROVED_FOR_OWNER_SUBMISSION
            if approved
            else ClaimStatus.REJECTED_BY_OWNER
        )
        package["owner_review_status"] = status.value
        approval.update(
            {
                "status": status.value,
                "submitted_to_insurer": False,
                "decided_at": datetime.now(timezone.utc).isoformat(),
                "note": note,
                "message": (
                    "Owner approved the package for their own records. "
                    "ClaimPaw does not submit claims to an insurer."
                    if approved
                    else "Owner rejected the package. ClaimPaw does not submit claims."
                ),
            }
        )
        self.save_package(package)
        self.save_approval(approval)
        return approval
