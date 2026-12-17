package modules

// Tool identities are policy. Actual bytes, installed distributions and the
// runtime image are independently measured by the runner for each invocation.
tools: {
	python: {
		version: "3.12.16"
		image:   "python:3.12.16-slim-bookworm@sha256:1475c4f5b6bcb7d35e57661d6f5d7429ec4041275633c15f2b49350ac898276d"
	}
	cue: {
		version:       "0.18.0"
		url:           "https://github.com/cue-lang/cue/releases/download/v0.18.0/cue_v0.18.0_linux_amd64.tar.gz"
		archiveSha256: "6f763cc20c42174344fbead70737714d63a50c3fa7ec71179e67974c4f9c5f81"
		binarySha256:  "602b58e9e6573f5b0523dd7584027341ce70c6d397b75cb8b50913f4c008e296"
	}
	pydantic:   {version: "2.14.4"}
	hypothesis: {version: "6.177.0", pending: true}
	actionlint: {
		version:       "1.7.12"
		archiveSha256: "8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8"
	}
	actions: {
		checkout:         "11d5960a326750d5838078e36cf38b85af677262"
		setupPython:      "a26af69be951a213d495a4c3e4e4022e16d87065"
		uploadArtifact:   "ea165f8d65b6e75b540449e92b4886f43607fa02"
		downloadArtifact: "d3f86a106a0bac45b974a628896c90dbdf5c8093"
	}
}
