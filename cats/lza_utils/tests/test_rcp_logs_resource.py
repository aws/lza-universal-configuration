# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
#
# Licensed under the Apache License, Version 2.0 (the "License"). You may not use this file except in compliance
# with the License. A copy of the License is located at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# or in the "license" file accompanying this file. This file is distributed on an "AS IS" BASIS, WITHOUT WARRANTIES
# OR CONDITIONS OF ANY KIND, either express or implied. See the License for the specific language governing
# permissions and limitations under the License.

"""Regression tests for the Control Tower log-bucket RCP resource."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest
from cats.config import Settings

if TYPE_CHECKING:
    from types import ModuleType

_ROOT = Path(__file__).resolve().parents[2]
_LOG_ARCHIVE_ID = "222222222222"


def _rcp_controls() -> ModuleType:
    spec = importlib.util.spec_from_file_location("lza_rcp_controls", _ROOT / "tests" / "test_rcp.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def rcp_controls(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    module = _rcp_controls()
    monkeypatch.setattr(module, "get_organization", lambda _: {"Id": "o-exampleorgid"})
    return module


def _current_resource() -> str:
    partition = Settings().cats_deployment_settings.partition
    return f"arn:{partition}:s3:::aws-controltower-*logs-{_LOG_ARCHIVE_ID}-*/*"


def test_log_bucket_fixture_matches_current_policy(rcp_controls: ModuleType) -> None:
    log_archive = SimpleNamespace(account_id=_LOG_ARCHIVE_ID)
    statements = rcp_controls._expected_statements(SimpleNamespace(), log_archive)
    assert statements["GRS3OBJ"]["Resource"] == [_current_resource()]


def test_control_tower_logs_accepts_current_resource(rcp_controls: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    log_archive = SimpleNamespace(account_id=_LOG_ARCHIVE_ID)
    management = SimpleNamespace()
    statements = rcp_controls._expected_statements(management, log_archive)
    statements["GRS3OBJ"]["Resource"] = [_current_resource()]
    monkeypatch.setattr(rcp_controls, "_deployed_statements", lambda _: statements)

    rcp_controls.test_control_tower_logs_protection(management, log_archive)


def test_control_tower_logs_rejects_old_region_specific_resource(rcp_controls: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    log_archive = SimpleNamespace(account_id=_LOG_ARCHIVE_ID)
    management = SimpleNamespace()
    statements = rcp_controls._expected_statements(management, log_archive)
    partition = Settings().cats_deployment_settings.partition
    statements["GRS3OBJ"]["Resource"] = [f"arn:{partition}:s3:::aws-controltower-logs-{_LOG_ARCHIVE_ID}-us-east-1/*"]
    monkeypatch.setattr(rcp_controls, "_deployed_statements", lambda _: statements)

    with pytest.raises(AssertionError, match="Deployed GRS3OBJ is not scoped"):
        rcp_controls.test_control_tower_logs_protection(management, log_archive)
