package plan

proposal: fragments: "asset-cache": {
	"issue":  23
	"title":  "Build and verify the CI asset cache"
	"source": ".admin/contracts/ci/assets/assets.cue"
	"owns": [
		".admin/contracts/ci/assets/assets.cue",
		".admin/contracts/ci/cache.py",
		".admin/contracts/ci/test_cache.py",
		".admin/contracts/ci/cache.md",
		".github/workflows/contract-assets.yml",
	]
	"obligation": "Pin the stable and development CUE executables, Collector and Pinnacle source. Restore only trusted digests and replay offline. Build the locked compositor separately. Pin xonsh and rust-script versions and digests in the asset contract and artifact manifest. Install and activate both offline. Exercise xonsh with Python 3.15.3 and rust-script with the pinned Rust toolchain through $start, including offline dependency resolution and replay."
	"reject":     "Reject tampering, partial downloads, wrong platforms, lock drift, substituted executables and missing dependencies. A matching input cache alone cannot qualify the compositor or prove a window event."
	"needs":      []
	"ci": {
		"profile": "compositor"
		"checks": [
			"offline-cache-replay"
		]
	}
}
