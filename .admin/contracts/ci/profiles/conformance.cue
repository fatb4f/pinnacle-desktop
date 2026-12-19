package profiles

import checks "example.org/desktop/.admin/contracts/implementation/conformance:plan"

// Extend the request set consumed by #22. Only the CI owner can project
// these requests into plans, and a plan supplies no observed evidence.
_requests: conformance: checks.requests
