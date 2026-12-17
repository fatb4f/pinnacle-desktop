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


class CandidateApproval(Wire):
    review: EffectiveReview
    repository: str
    pr: Annotated[int, Field(gt=0)]
    head: OID
    base: OID
    tree: OID


class Check(Wire):
    name: str
    scratchExecutable: bool
    cwd: str
    argv: list[str]
    requiredFiles: list[str]
    tests: list[str]


class EffectiveReview(Wire):
    reviewer: Digest
    state: Literal['approved', 'dismissed', 'superseded', 'rejected', 'unknown']
    reviewedNs: Nanos


class EvidenceResult(Wire):
    consistent: bool
    reasons: list[str]
    required: list[str]


class HarnessApproval(Wire):
    head: OID
    base: OID
    review: EffectiveReview
    repository: str
    workflowRevision: OID
    harnessDigest: Digest
    workflowPath: str


class IsolationCheck(Wire):
    freshContainer: bool
    privateTmpfs: bool
    noHostSockets: bool
    noHostSecrets: bool
    check: str
    scratchExecutable: bool
    scratchNosuid: bool
    scratchNodev: bool
    scratchMiB: int
    sourceReadOnly: bool
    gitReadOnly: bool
    rootReadOnly: bool
    networkDisabled: bool
    capabilitiesDropped: bool
    noNewPrivileges: bool
    uid: int
    gid: int
    pidsLimit: int
    memoryMiB: int
    cpus: int


class IsolationProof(Wire):
    observationsDigest: Digest
    signer: Digest
    target: Binding
    imageDigest: Digest
    issuedNs: Nanos
    expiresNs: Nanos
    checks: list[IsolationCheck]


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


class ObserverProof(Wire):
    signer: Digest
    target: Binding
    archiveDigest: Digest
    imageDigest: Digest
    observationsDigest: Digest
    issuedNs: Nanos
    expiresNs: Nanos


class PlatformFacts(Wire):
    target: Binding
    activatedNs: Nanos
    candidateApprovals: list[CandidateApproval]
    harnessApprovals: list[HarnessApproval]
    discoveryComplete: bool
    identityCurrent: bool
    workflowVerified: bool
    cancelled: bool
    observerFailed: bool
    candidateAuthors: list[Digest]
    harnessAuthors: list[Digest]
    imageDigest: Digest
    archiveDigest: Digest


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


class ReplayClaim(Wire):
    contextDigest: Digest
    ledger: Digest
    nonce: Digest
    requestedNs: Nanos
    target: Binding
    archiveDigest: Digest
    imageDigest: Digest
    observationsDigest: Digest
    keys: list[str]


class ReplayReceipt(Wire):
    ledger: Digest
    claim: ReplayClaim
    outcome: Literal['committed', 'conflict', 'unavailable', 'partial', 'unknown']
    atomic: bool
    durable: bool
    respondedNs: Nanos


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


class TrustPlan(Wire):
    verdict: Verdict
    claims: list[ReplayClaim]


class TrustPolicy(Wire):
    candidateReviewers: list[Digest]
    harnessReviewers: list[Digest]
    observers: list[Digest]
    attestors: list[Digest]
    ledgers: list[Digest]


class TrustRequest(Wire):
    target: Binding
    measured: Measured
    observations: list[Observation]
    nowNs: Nanos
    nonce: Digest
    policy: TrustPolicy
    snapshot: TrustSnapshot
    observerProofs: list[ObserverProof]
    isolationProofs: list[IsolationProof]


class TrustResolution(Wire):
    confirmed: TrustSnapshot
    request: TrustRequest
    nowNs: Nanos
    receipts: list[ReplayReceipt]


class TrustSnapshot(Wire):
    readNs: Nanos
    platform: PlatformFacts


class Verdict(Wire):
    decision: Literal['eligible', 'hold']
    pilotDecision: Literal['hold']
    reasons: list[str]
    required: list[str]


Binding.model_rebuild()
CandidateApproval.model_rebuild()
Check.model_rebuild()
EffectiveReview.model_rebuild()
EvidenceResult.model_rebuild()
HarnessApproval.model_rebuild()
IsolationCheck.model_rebuild()
IsolationProof.model_rebuild()
Measured.model_rebuild()
Observation.model_rebuild()
ObserverProof.model_rebuild()
PlatformFacts.model_rebuild()
Profile.model_rebuild()
ReplayClaim.model_rebuild()
ReplayReceipt.model_rebuild()
Request.model_rebuild()
Review.model_rebuild()
Trust.model_rebuild()
TrustPlan.model_rebuild()
TrustPolicy.model_rebuild()
TrustRequest.model_rebuild()
TrustResolution.model_rebuild()
TrustSnapshot.model_rebuild()
Verdict.model_rebuild()
