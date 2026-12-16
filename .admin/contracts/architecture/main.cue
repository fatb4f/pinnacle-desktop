// Evaluate this directory as a package. No imports into the live desktop.
// cue vet -c . && cue export . -e architecture
// cue export . -e evaluation
package architecture

#Proposal: {
	revision:     1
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
	observed:     _repository
	baseline:     _baseline
	projections:  _projections
	control:      _control
	extensions:   _extensions
	verification: _verification
}
