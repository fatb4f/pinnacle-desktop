// Evaluate this directory as a package. No imports into the live desktop.
// cue vet -c . && cue export . -e architecture
// cue export . -e proposal --out text
// python3 verify.py checks round-trip fidelity and negative overlays.
// python3 verify.py --adapters runs the offline Rust and Python tests.
// See tests/README.md for dependencies and optional upstream checks.
package architecture

#Proposal: {
	revision:     3
	client:       #Client
	pinnacle:     #Pinnacle
	intent:       #Intent
	delivery:     #Delivery
	status:       "proposed"
	profile:      "arch-wayland-pinnacle"
	observed:     #Repository
	baseline:     #Baseline
	projections:  #Projections
	control:      #Control
	extensions:   #Extensions
	verification: #Verification
}

architecture: #Proposal & {
	client:       _client
	pinnacle:     _pinnacle
	intent:       _intent
	delivery:     _delivery
	observed:     _repository
	baseline:     _baseline
	projections:  _projections
	control:      _control
	extensions:   _extensions
	verification: _verification
}
