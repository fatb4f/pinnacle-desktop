"""Generated from pilot_ci CUE. CUE semantic validation remains authoritative."""
from __future__ import annotations

import re
from typing import Annotated, Literal
from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field


def _strict_int(value):
    if type(value) is not int:
        raise ValueError("integer required")
    return value


def _not_regex(pattern):
    def check(value):
        if re.search(pattern, value):
            raise ValueError("forbidden token")
        return value
    return check


class Wire(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


Digest = Annotated[str, Field(pattern='^sha256:[0-9a-f]{64}$'), AfterValidator(_not_regex('^sha256:0+$'))]


Nanos = Annotated[int, Field(gt=0, le=18446744073709551615)]


OID = Annotated[str, Field(pattern='^[0-9a-f]{40}$'), AfterValidator(_not_regex('^0+$'))]


class Binding(Wire):
    repository: str
    pr: Annotated[int, Field(gt=0)]
    baseRef: str
    base: OID
    headRef: str
    head: OID
    tree: OID
    workflowRevision: OID
    runId: Annotated[str, Field(pattern='^[A-Za-z0-9_-]{1,96}$')]
    attempt: Annotated[int, Field(gt=0)]
    mode: Literal['local', 'hosted', 'synthetic']
    contractDigest: Digest
    artifactDigest: Digest
    toolchainDigest: Digest
    harnessDigest: Digest
    profile: Literal['schema', 'adapter', 'verification']


class Check(Wire):
    name: str
    scratchExecutable: bool
    cwd: str
    argv: list[str]
    requiredFiles: list[str]
    tests: list[str]


class EvidenceResult(Wire):
    consistent: bool
    reasons: list[str]
    required: list[str]


class Measured(Wire):
    contractDigest: Digest
    artifactDigest: Digest
    toolchainDigest: Digest
    harnessDigest: Digest


class Observation(Wire):
    binding: Binding
    check: Annotated[str, Field(pattern='^[a-z][a-z0-9_.-]{0,63}$')]
    traceId: Annotated[str, Field(pattern='^[0-9a-f]{32}$'), AfterValidator(_not_regex('^0+$'))]
    spanId: Annotated[str, Field(pattern='^[0-9a-f]{16}$'), AfterValidator(_not_regex('^0+$'))]
    startNs: Nanos
    endNs: Nanos
    status: Annotated[Literal[0, 1, 2], BeforeValidator(_strict_int)]
    passed: bool


class Profile(Wire):
    pr: int
    issue: int
    name: Literal['schema', 'adapter', 'verification']
    enabled: bool
    repository: str
    baseRef: str
    approvedBase: str
    headRef: str
    checks: list[Check]


class Request(Wire):
    repository: str
    pr: Annotated[int, Field(gt=0)]
    baseRef: str
    base: OID
    headRef: str
    head: OID
    tree: OID
    workflowRevision: OID
    runId: Annotated[str, Field(pattern='^[A-Za-z0-9_-]{1,96}$')]
    attempt: Annotated[int, Field(gt=0)]
    mode: Literal['local', 'hosted', 'synthetic']


class Review(Wire):
    target: Binding
    observations: list[Observation]
    nowNs: Nanos
    trust: Trust
    measured: Measured


class Trust(Wire):
    discoveryComplete: bool
    approval: bool
    harnessApproved: bool
    observerAuthenticated: bool
    replayFree: bool
    identityCurrent: bool
    workflowVerified: bool
    isolated: bool
    cancelled: bool
    observerFailed: bool


class Verdict(Wire):
    decision: Literal['eligible', 'hold']
    pilotDecision: Literal['hold']
    reasons: list[str]
    required: list[str]


Binding.model_rebuild()
Check.model_rebuild()
EvidenceResult.model_rebuild()
Measured.model_rebuild()
Observation.model_rebuild()
Profile.model_rebuild()
Request.model_rebuild()
Review.model_rebuild()
Trust.model_rebuild()
Verdict.model_rebuild()
