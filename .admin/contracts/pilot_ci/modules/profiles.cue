@experiment(functions)

package modules

import (
	"list"
	"encoding/json"
)

// Trusted profile declarations for proposal 11. Inventory was reviewed at the
// pinned pilot heads; runtime selection never inspects candidate filenames.
#Check: {
	_nonemptyArgs:  true & (len(argv) > 0)
	_nonemptyFiles: true & (len(requiredFiles) > 0)
	// Only this fixed suite executes Git hooks inside disposable repositories.
	_scratchMatchesCheck: true & (scratchExecutable == (name == "worktrees.tests"))
	name!:                string
	scratchExecutable!:   bool
	cwd!:                 string
	argv!:                [...string]
	requiredFiles!:       [...string]
	tests!:               [...string]
}
#Profile: {
	pr!:           int
	issue!:        int
	name!:         "schema" | "adapter" | "verification"
	enabled!:      bool
	repository!:   string
	baseRef!:      string
	approvedBase!: string
	headRef!:      string
	checks!:       [...#Check]
}

_baseline: [
	{
		"name":              "layout.checkout"
		"scratchExecutable": false
		"cwd":               "."
		"argv": [
			"python3",
			"-I",
			".admin/contracts/tree/check.py",
		]
		"requiredFiles": [
			".admin/contracts/tree/README.md",
			".admin/contracts/tree/check.py",
			".admin/contracts/tree/layout.cue",
			".admin/contracts/tree/main.cue",
			".admin/contracts/tree/test_tree.py",
			"cue.mod/module.cue",
		]
		"tests": []
	},
	{
		"name":              "layout.index"
		"scratchExecutable": false
		"cwd":               "."
		"argv": [
			"python3",
			"-I",
			".admin/contracts/tree/check.py",
			"--index",
		]
		"requiredFiles": [
			".admin/contracts/tree/README.md",
			".admin/contracts/tree/check.py",
			".admin/contracts/tree/layout.cue",
			".admin/contracts/tree/main.cue",
			".admin/contracts/tree/test_tree.py",
			"cue.mod/module.cue",
		]
		"tests": []
	},
	{
		"name":              "layout.tests"
		"scratchExecutable": false
		"cwd":               ".admin/contracts/tree"
		"argv": [
			"python3",
			"-B",
			"-m",
			"unittest",
			"-v",
			"test_tree",
		]
		"requiredFiles": [
			".admin/contracts/tree/README.md",
			".admin/contracts/tree/check.py",
			".admin/contracts/tree/layout.cue",
			".admin/contracts/tree/main.cue",
			".admin/contracts/tree/test_tree.py",
			"cue.mod/module.cue",
		]
		"tests": [
			"test_tree.TreeTests.test_clean_and_extensible",
			"test_tree.TreeTests.test_root_files_and_hidden_names",
			"test_tree.TreeTests.test_empty_and_misplaced_directories",
			"test_tree.TreeTests.test_missing_and_wrong_kind",
			"test_tree.TreeTests.test_link_never_counts_as_a_file",
			"test_tree.TreeTests.test_local_collector_link_only",
			"test_tree.TreeTests.test_gitlink",
			"test_tree.TreeTests.test_local_artifacts_cannot_be_staged",
			"test_tree.TreeTests.test_index_independent_of_unstaged_files",
			"test_tree.TreeTests.test_staged_deletion",
		]
	},
	{
		"name":              "template.vet"
		"scratchExecutable": false
		"cwd":               ".admin/contracts/template"
		"argv": [
			"cue",
			"vet",
			"-c",
			"./...",
		]
		"requiredFiles": [
			".admin/contracts/template/README.md",
			".admin/contracts/template/examples/consumer/main.cue",
			".admin/contracts/template/examples/limit/main.cue",
			".admin/contracts/template/examples/limit/modules/architecture.cue",
			".admin/contracts/template/examples/limit/modules/step.cue",
			".admin/contracts/template/examples/limit/step.py",
			".admin/contracts/template/main.cue",
			".admin/contracts/template/modules/architecture.cue",
			".admin/contracts/template/modules/build.cue",
			".admin/contracts/template/modules/evidence.cue",
			".admin/contracts/template/modules/model.cue",
			".admin/contracts/template/modules/promotion.cue",
			".admin/contracts/template/modules/resolve.cue",
			".admin/contracts/template/scripts/check.py",
			".admin/contracts/template/scripts/generated.py",
			".admin/contracts/template/scripts/project.py",
			".admin/contracts/template/scripts/promotion.py",
			".admin/contracts/template/scripts/test_promotion.py",
			"cue.mod/module.cue",
		]
		"tests": []
	},
	{
		"name":              "template.checks"
		"scratchExecutable": false
		"cwd":               ".admin/contracts/template"
		"argv": [
			"python3",
			"-B",
			"scripts/check.py",
		]
		"requiredFiles": [
			".admin/contracts/template/README.md",
			".admin/contracts/template/examples/consumer/main.cue",
			".admin/contracts/template/examples/limit/main.cue",
			".admin/contracts/template/examples/limit/modules/architecture.cue",
			".admin/contracts/template/examples/limit/modules/step.cue",
			".admin/contracts/template/examples/limit/step.py",
			".admin/contracts/template/main.cue",
			".admin/contracts/template/modules/architecture.cue",
			".admin/contracts/template/modules/build.cue",
			".admin/contracts/template/modules/evidence.cue",
			".admin/contracts/template/modules/model.cue",
			".admin/contracts/template/modules/promotion.cue",
			".admin/contracts/template/modules/resolve.cue",
			".admin/contracts/template/scripts/check.py",
			".admin/contracts/template/scripts/generated.py",
			".admin/contracts/template/scripts/project.py",
			".admin/contracts/template/scripts/promotion.py",
			".admin/contracts/template/scripts/test_promotion.py",
			"cue.mod/module.cue",
		]
		"tests": []
	},
	{
		"name":              "worktrees.projection"
		"scratchExecutable": false
		"cwd":               ".admin/contracts/worktrees"
		"argv": [
			"python3",
			"-IB",
			"project.py",
		]
		"requiredFiles": [
			".admin/contracts/worktrees/DESKTOP.md",
			".admin/contracts/worktrees/README.md",
			".admin/contracts/worktrees/instructions.cue",
			".admin/contracts/worktrees/main.cue",
			".admin/contracts/worktrees/project.py",
			".admin/contracts/worktrees/test_worktrees.py",
			".admin/worktrees.py",
			"AGENTS.md",
			"cue.mod/module.cue",
		]
		"tests": []
	},
	{
		"name":              "worktrees.tests"
		"scratchExecutable": true
		"cwd":               ".admin/contracts/worktrees"
		"argv": [
			"python3",
			"-B",
			"-m",
			"unittest",
			"-v",
			"test_worktrees",
		]
		"requiredFiles": [
			".admin/contracts/worktrees/DESKTOP.md",
			".admin/contracts/worktrees/README.md",
			".admin/contracts/worktrees/instructions.cue",
			".admin/contracts/worktrees/main.cue",
			".admin/contracts/worktrees/project.py",
			".admin/contracts/worktrees/test_worktrees.py",
			".admin/worktrees.py",
			"AGENTS.md",
			"cue.mod/module.cue",
		]
		"tests": [
			"test_worktrees.Worktrees.test_hook_retires_pair_retains_branches",
			"test_worktrees.Worktrees.test_plan_only_and_integration_without_test",
			"test_worktrees.Worktrees.test_unmerged_or_stale_primary",
			"test_worktrees.Worktrees.test_dirty_pair_and_index_flags",
			"test_worktrees.Worktrees.test_hook_respects_lock_then_manual_retry",
			"test_worktrees.Worktrees.test_unmarked_or_busy",
			"test_worktrees.Worktrees.test_preserve_unstarted",
			"test_worktrees.Worktrees.test_unpublished_reflog",
			"test_worktrees.Worktrees.test_reject_bad_pin_path_collision_and_current",
			"test_worktrees.Worktrees.test_keep_hooks",
			"test_worktrees.Worktrees.test_real_pull_updates_primary_and_retires",
			"test_worktrees.Worktrees.test_equivalent_tree_without_ancestry_is_held",
			"test_worktrees.Worktrees.test_symlink_and_foreign_topic",
			"test_worktrees.Worktrees.test_unrelated_worktree",
		]
	},
	{
		"name":              "testing.vet"
		"scratchExecutable": false
		"cwd":               ".admin/contracts/testing"
		"argv": [
			"cue",
			"vet",
			"-c",
			"./...",
		]
		"requiredFiles": [
			".admin/contracts/architecture/README.md",
			".admin/contracts/architecture/baseline.cue",
			".admin/contracts/architecture/bindings.cue",
			".admin/contracts/architecture/client.cue",
			".admin/contracts/architecture/control.cue",
			".admin/contracts/architecture/extensions.cue",
			".admin/contracts/architecture/intent.cue",
			".admin/contracts/architecture/main.cue",
			".admin/contracts/architecture/pinnacle.cue",
			".admin/contracts/architecture/projections.cue",
			".admin/contracts/architecture/render.cue",
			".admin/contracts/architecture/verification.cue",
			".admin/contracts/architecture/verify.py",
			".admin/contracts/template/README.md",
			".admin/contracts/template/examples/consumer/main.cue",
			".admin/contracts/template/examples/limit/main.cue",
			".admin/contracts/template/examples/limit/modules/architecture.cue",
			".admin/contracts/template/examples/limit/modules/step.cue",
			".admin/contracts/template/examples/limit/step.py",
			".admin/contracts/template/main.cue",
			".admin/contracts/template/modules/architecture.cue",
			".admin/contracts/template/modules/build.cue",
			".admin/contracts/template/modules/evidence.cue",
			".admin/contracts/template/modules/model.cue",
			".admin/contracts/template/modules/promotion.cue",
			".admin/contracts/template/modules/resolve.cue",
			".admin/contracts/template/scripts/check.py",
			".admin/contracts/template/scripts/generated.py",
			".admin/contracts/template/scripts/project.py",
			".admin/contracts/template/scripts/promotion.py",
			".admin/contracts/template/scripts/test_promotion.py",
			".admin/contracts/testing/README.md",
			".admin/contracts/testing/main.cue",
			".admin/contracts/testing/modules/architecture.cue",
			".admin/contracts/testing/modules/coverage.cue",
			".admin/contracts/testing/modules/evaluation.cue",
			".admin/contracts/testing/modules/findings.cue",
			".admin/contracts/testing/modules/model.cue",
			".admin/contracts/testing/modules/observability.cue",
			".admin/contracts/testing/modules/qualification.cue",
			".admin/contracts/testing/modules/render.cue",
			".admin/contracts/testing/modules/replay.cue",
			".admin/contracts/testing/modules/scenarios.cue",
			".admin/contracts/testing/modules/strategies.cue",
			".admin/contracts/testing/scripts/check.py",
			".admin/contracts/testing/scripts/check_controller.py",
			".admin/contracts/testing/scripts/check_coverage.py",
			".admin/contracts/testing/scripts/project.py",
			"cue.mod/module.cue",
		]
		"tests": []
	},
	{
		"name":              "testing.checks"
		"scratchExecutable": false
		"cwd":               ".admin/contracts/testing"
		"argv": [
			"python3",
			"-B",
			"scripts/check.py",
		]
		"requiredFiles": [
			".admin/contracts/architecture/README.md",
			".admin/contracts/architecture/baseline.cue",
			".admin/contracts/architecture/bindings.cue",
			".admin/contracts/architecture/client.cue",
			".admin/contracts/architecture/control.cue",
			".admin/contracts/architecture/extensions.cue",
			".admin/contracts/architecture/intent.cue",
			".admin/contracts/architecture/main.cue",
			".admin/contracts/architecture/pinnacle.cue",
			".admin/contracts/architecture/projections.cue",
			".admin/contracts/architecture/render.cue",
			".admin/contracts/architecture/verification.cue",
			".admin/contracts/architecture/verify.py",
			".admin/contracts/template/README.md",
			".admin/contracts/template/examples/consumer/main.cue",
			".admin/contracts/template/examples/limit/main.cue",
			".admin/contracts/template/examples/limit/modules/architecture.cue",
			".admin/contracts/template/examples/limit/modules/step.cue",
			".admin/contracts/template/examples/limit/step.py",
			".admin/contracts/template/main.cue",
			".admin/contracts/template/modules/architecture.cue",
			".admin/contracts/template/modules/build.cue",
			".admin/contracts/template/modules/evidence.cue",
			".admin/contracts/template/modules/model.cue",
			".admin/contracts/template/modules/promotion.cue",
			".admin/contracts/template/modules/resolve.cue",
			".admin/contracts/template/scripts/check.py",
			".admin/contracts/template/scripts/generated.py",
			".admin/contracts/template/scripts/project.py",
			".admin/contracts/template/scripts/promotion.py",
			".admin/contracts/template/scripts/test_promotion.py",
			".admin/contracts/testing/README.md",
			".admin/contracts/testing/main.cue",
			".admin/contracts/testing/modules/architecture.cue",
			".admin/contracts/testing/modules/coverage.cue",
			".admin/contracts/testing/modules/evaluation.cue",
			".admin/contracts/testing/modules/findings.cue",
			".admin/contracts/testing/modules/model.cue",
			".admin/contracts/testing/modules/observability.cue",
			".admin/contracts/testing/modules/qualification.cue",
			".admin/contracts/testing/modules/render.cue",
			".admin/contracts/testing/modules/replay.cue",
			".admin/contracts/testing/modules/scenarios.cue",
			".admin/contracts/testing/modules/strategies.cue",
			".admin/contracts/testing/scripts/check.py",
			".admin/contracts/testing/scripts/check_controller.py",
			".admin/contracts/testing/scripts/check_coverage.py",
			".admin/contracts/testing/scripts/project.py",
			"cue.mod/module.cue",
			"generated/events.py",
			"generated/events.rs",
			"generated/wire.json",
			"src/cue/app.cue",
			"src/cue/control.cue",
			"src/cue/outputs.cue",
			"src/cue/pinnacle.cue",
			"src/cue/platform/control.cue",
			"src/cue/platform/functions.cue",
			"src/cue/platform/main.cue",
			"src/cue/platform/notification.cue",
			"src/cue/platform/pinnacle/binds.cue",
			"src/cue/platform/pinnacle/focus.cue",
			"src/cue/platform/pinnacle/input.cue",
			"src/cue/platform/pinnacle/ipc.cue",
			"src/cue/platform/pinnacle/policy.cue",
			"src/cue/platform/pinnacle/processes.cue",
			"src/cue/platform/pinnacle/projection.cue",
			"src/cue/platform/pinnacle/schema.cue",
			"src/cue/platform/pinnacle/session.cue",
			"src/cue/platform/pinnacle/windows.cue",
			"src/cue/platform/policy.cue",
			"src/cue/policy.cue",
			"src/cue/render.cue",
		]
		"tests": []
	},
	{
		"name":              "pilot.vet"
		"scratchExecutable": false
		"cwd":               ".admin/contracts/pilot"
		"argv": [
			"cue",
			"vet",
			"-c",
			"./...",
		]
		"requiredFiles": [
			".admin/contracts/pilot/README.md",
			".admin/contracts/pilot/generated.py",
			".admin/contracts/pilot/main.cue",
			".admin/contracts/pilot/modules/architecture.cue",
			".admin/contracts/pilot/modules/schema.cue",
			".admin/contracts/pilot/project.py",
			".admin/contracts/pilot/test_schema.py",
			".admin/contracts/template/README.md",
			".admin/contracts/template/examples/consumer/main.cue",
			".admin/contracts/template/examples/limit/main.cue",
			".admin/contracts/template/examples/limit/modules/architecture.cue",
			".admin/contracts/template/examples/limit/modules/step.cue",
			".admin/contracts/template/examples/limit/step.py",
			".admin/contracts/template/main.cue",
			".admin/contracts/template/modules/architecture.cue",
			".admin/contracts/template/modules/build.cue",
			".admin/contracts/template/modules/evidence.cue",
			".admin/contracts/template/modules/model.cue",
			".admin/contracts/template/modules/promotion.cue",
			".admin/contracts/template/modules/resolve.cue",
			".admin/contracts/template/scripts/check.py",
			".admin/contracts/template/scripts/generated.py",
			".admin/contracts/template/scripts/project.py",
			".admin/contracts/template/scripts/promotion.py",
			".admin/contracts/template/scripts/test_promotion.py",
			"cue.mod/module.cue",
		]
		"tests": []
	},
	{
		"name":              "pilot.projection"
		"scratchExecutable": false
		"cwd":               ".admin/contracts/pilot"
		"argv": [
			"python3",
			"-IB",
			"project.py",
		]
		"requiredFiles": [
			".admin/contracts/pilot/README.md",
			".admin/contracts/pilot/generated.py",
			".admin/contracts/pilot/main.cue",
			".admin/contracts/pilot/modules/architecture.cue",
			".admin/contracts/pilot/modules/schema.cue",
			".admin/contracts/pilot/project.py",
			".admin/contracts/pilot/test_schema.py",
			".admin/contracts/template/README.md",
			".admin/contracts/template/examples/consumer/main.cue",
			".admin/contracts/template/examples/limit/main.cue",
			".admin/contracts/template/examples/limit/modules/architecture.cue",
			".admin/contracts/template/examples/limit/modules/step.cue",
			".admin/contracts/template/examples/limit/step.py",
			".admin/contracts/template/main.cue",
			".admin/contracts/template/modules/architecture.cue",
			".admin/contracts/template/modules/build.cue",
			".admin/contracts/template/modules/evidence.cue",
			".admin/contracts/template/modules/model.cue",
			".admin/contracts/template/modules/promotion.cue",
			".admin/contracts/template/modules/resolve.cue",
			".admin/contracts/template/scripts/check.py",
			".admin/contracts/template/scripts/generated.py",
			".admin/contracts/template/scripts/project.py",
			".admin/contracts/template/scripts/promotion.py",
			".admin/contracts/template/scripts/test_promotion.py",
			"cue.mod/module.cue",
		]
		"tests": []
	},
	{
		"name":              "pilot.schema"
		"scratchExecutable": false
		"cwd":               ".admin/contracts/pilot"
		"argv": [
			"python3",
			"-B",
			"-m",
			"unittest",
			"-v",
			"test_schema",
		]
		"requiredFiles": [
			".admin/contracts/pilot/README.md",
			".admin/contracts/pilot/generated.py",
			".admin/contracts/pilot/main.cue",
			".admin/contracts/pilot/modules/architecture.cue",
			".admin/contracts/pilot/modules/schema.cue",
			".admin/contracts/pilot/project.py",
			".admin/contracts/pilot/test_schema.py",
			".admin/contracts/template/README.md",
			".admin/contracts/template/examples/consumer/main.cue",
			".admin/contracts/template/examples/limit/main.cue",
			".admin/contracts/template/examples/limit/modules/architecture.cue",
			".admin/contracts/template/examples/limit/modules/step.cue",
			".admin/contracts/template/examples/limit/step.py",
			".admin/contracts/template/main.cue",
			".admin/contracts/template/modules/architecture.cue",
			".admin/contracts/template/modules/build.cue",
			".admin/contracts/template/modules/evidence.cue",
			".admin/contracts/template/modules/model.cue",
			".admin/contracts/template/modules/promotion.cue",
			".admin/contracts/template/modules/resolve.cue",
			".admin/contracts/template/scripts/check.py",
			".admin/contracts/template/scripts/generated.py",
			".admin/contracts/template/scripts/project.py",
			".admin/contracts/template/scripts/promotion.py",
			".admin/contracts/template/scripts/test_promotion.py",
			"cue.mod/module.cue",
		]
		"tests": [
			"test_schema.Schema.test_public_inventory",
			"test_schema.Schema.test_closed_wire_types",
			"test_schema.Schema.test_discovery_page_chain_and_identity",
		]
	},
]

_adapter: [
	{
		"name":              "pilot.controller"
		"scratchExecutable": false
		"cwd":               ".admin/contracts/pilot"
		"argv": [
			"python3",
			"-B",
			"-m",
			"unittest",
			"-v",
			"test_controller",
		]
		"requiredFiles": [
			".admin/contracts/pilot/README.md",
			".admin/contracts/pilot/controller.py",
			".admin/contracts/pilot/generated.py",
			".admin/contracts/pilot/github_io.py",
			".admin/contracts/pilot/main.cue",
			".admin/contracts/pilot/modules/adapter.cue",
			".admin/contracts/pilot/modules/architecture.cue",
			".admin/contracts/pilot/modules/schema.cue",
			".admin/contracts/pilot/project.py",
			".admin/contracts/pilot/test_controller.py",
			".admin/contracts/pilot/test_github_io.py",
			".admin/contracts/pilot/test_schema.py",
			".admin/contracts/template/README.md",
			".admin/contracts/template/examples/consumer/main.cue",
			".admin/contracts/template/examples/limit/main.cue",
			".admin/contracts/template/examples/limit/modules/architecture.cue",
			".admin/contracts/template/examples/limit/modules/step.cue",
			".admin/contracts/template/examples/limit/step.py",
			".admin/contracts/template/main.cue",
			".admin/contracts/template/modules/architecture.cue",
			".admin/contracts/template/modules/build.cue",
			".admin/contracts/template/modules/evidence.cue",
			".admin/contracts/template/modules/model.cue",
			".admin/contracts/template/modules/promotion.cue",
			".admin/contracts/template/modules/resolve.cue",
			".admin/contracts/template/scripts/check.py",
			".admin/contracts/template/scripts/generated.py",
			".admin/contracts/template/scripts/project.py",
			".admin/contracts/template/scripts/promotion.py",
			".admin/contracts/template/scripts/test_promotion.py",
			"cue.mod/module.cue",
		]
		"tests": [
			"test_controller.Transitions.test_tampered_plan",
			"test_controller.Transitions.test_partial_execution",
			"test_controller.Transitions.test_incomplete_and_unauthorized",
			"test_controller.Transitions.test_wire_injection",
			"test_controller.Transitions.test_explicit_source_and_edge_scope",
		]
	},
	{
		"name":              "pilot.github_io"
		"scratchExecutable": false
		"cwd":               ".admin/contracts/pilot"
		"argv": [
			"python3",
			"-B",
			"-m",
			"unittest",
			"-v",
			"test_github_io",
		]
		"requiredFiles": [
			".admin/contracts/pilot/README.md",
			".admin/contracts/pilot/controller.py",
			".admin/contracts/pilot/generated.py",
			".admin/contracts/pilot/github_io.py",
			".admin/contracts/pilot/main.cue",
			".admin/contracts/pilot/modules/adapter.cue",
			".admin/contracts/pilot/modules/architecture.cue",
			".admin/contracts/pilot/modules/schema.cue",
			".admin/contracts/pilot/project.py",
			".admin/contracts/pilot/test_controller.py",
			".admin/contracts/pilot/test_github_io.py",
			".admin/contracts/pilot/test_schema.py",
			".admin/contracts/template/README.md",
			".admin/contracts/template/examples/consumer/main.cue",
			".admin/contracts/template/examples/limit/main.cue",
			".admin/contracts/template/examples/limit/modules/architecture.cue",
			".admin/contracts/template/examples/limit/modules/step.cue",
			".admin/contracts/template/examples/limit/step.py",
			".admin/contracts/template/main.cue",
			".admin/contracts/template/modules/architecture.cue",
			".admin/contracts/template/modules/build.cue",
			".admin/contracts/template/modules/evidence.cue",
			".admin/contracts/template/modules/model.cue",
			".admin/contracts/template/modules/promotion.cue",
			".admin/contracts/template/modules/resolve.cue",
			".admin/contracts/template/scripts/check.py",
			".admin/contracts/template/scripts/generated.py",
			".admin/contracts/template/scripts/project.py",
			".admin/contracts/template/scripts/promotion.py",
			".admin/contracts/template/scripts/test_promotion.py",
			"cue.mod/module.cue",
		]
		"tests": [
			"test_github_io.Transport.test_bidirectional_all_seven",
			"test_github_io.Transport.test_count_mismatch_and_duplicate_pages",
			"test_github_io.Transport.test_unrelated_issue_in_both_inventories",
			"test_github_io.Transport.test_graphql_listing_must_match_alias",
			"test_github_io.Transport.test_pilot_identity_in_pr_collection",
			"test_github_io.Transport.test_ambiguous_list_and_direct_references",
			"test_github_io.Transport.test_inconsistent_graphql_counts_and_pagination",
			"test_github_io.Transport.test_rest_counts_and_numeric_ids_are_strict",
			"test_github_io.Transport.test_duplicate_json_key_or_http_error",
			"test_github_io.Transport.test_disagreeing_relationship_records",
			"test_github_io.Transport.test_malformed_versions_do_not_produce_a_revision",
			"test_github_io.Transport.test_incomplete_or_inconsistent_edges",
			"test_github_io.Transport.test_identity_substitution",
			"test_github_io.Transport.test_fixed_routes_and_no_retry",
			"test_github_io.Transport.test_redact_errors",
		]
	},
]

_verification: [
	{
		"name":              "pilot.qualification"
		"scratchExecutable": false
		"cwd":               ".admin/contracts/pilot"
		"argv": [
			"python3",
			"-B",
			"-m",
			"unittest",
			"-v",
			"test_qualification",
		]
		"requiredFiles": [
			".admin/contracts/pilot/README.md",
			".admin/contracts/pilot/controller.py",
			".admin/contracts/pilot/generated.py",
			".admin/contracts/pilot/github_io.py",
			".admin/contracts/pilot/main.cue",
			".admin/contracts/pilot/modules/adapter.cue",
			".admin/contracts/pilot/modules/architecture.cue",
			".admin/contracts/pilot/modules/schema.cue",
			".admin/contracts/pilot/modules/verification.cue",
			".admin/contracts/pilot/project.py",
			".admin/contracts/pilot/qualification.py",
			".admin/contracts/pilot/regressions.py",
			".admin/contracts/pilot/stateful.py",
			".admin/contracts/pilot/test_controller.py",
			".admin/contracts/pilot/test_github_io.py",
			".admin/contracts/pilot/test_qualification.py",
			".admin/contracts/pilot/test_schema.py",
			".admin/contracts/template/README.md",
			".admin/contracts/template/examples/consumer/main.cue",
			".admin/contracts/template/examples/limit/main.cue",
			".admin/contracts/template/examples/limit/modules/architecture.cue",
			".admin/contracts/template/examples/limit/modules/step.cue",
			".admin/contracts/template/examples/limit/step.py",
			".admin/contracts/template/main.cue",
			".admin/contracts/template/modules/architecture.cue",
			".admin/contracts/template/modules/build.cue",
			".admin/contracts/template/modules/evidence.cue",
			".admin/contracts/template/modules/model.cue",
			".admin/contracts/template/modules/promotion.cue",
			".admin/contracts/template/modules/resolve.cue",
			".admin/contracts/template/scripts/check.py",
			".admin/contracts/template/scripts/generated.py",
			".admin/contracts/template/scripts/project.py",
			".admin/contracts/template/scripts/promotion.py",
			".admin/contracts/template/scripts/test_promotion.py",
			"cue.mod/module.cue",
		]
		"tests": [
			"test_qualification.Observer.test_measurement_binding",
			"test_qualification.Observer.test_coverage_tampering",
			"test_qualification.Observer.test_unearned_success",
			"test_qualification.Observer.test_independent_coverage_gate",
			"test_qualification.Observer.test_duplicate_attributes",
			"test_qualification.Observer.test_duplicate_json_fields",
			"test_qualification.Observer.test_external_only",
			"test_qualification.Observer.test_dirty_candidate",
			"test_qualification.Observer.test_provisional_only",
			"test_qualification.Observer.test_incomplete_campaign",
			"test_qualification.Observer.test_changed_evidence",
		]
	},
	{
		"name":              "pilot.campaign-save"
		"scratchExecutable": false
		"cwd":               ".admin/contracts/pilot"
		"argv": [
			"python3",
			"-B",
			"qualification.py",
			"--save",
			"{run_dir}",
		]
		"requiredFiles": [
			".admin/contracts/pilot/README.md",
			".admin/contracts/pilot/controller.py",
			".admin/contracts/pilot/generated.py",
			".admin/contracts/pilot/github_io.py",
			".admin/contracts/pilot/main.cue",
			".admin/contracts/pilot/modules/adapter.cue",
			".admin/contracts/pilot/modules/architecture.cue",
			".admin/contracts/pilot/modules/schema.cue",
			".admin/contracts/pilot/modules/verification.cue",
			".admin/contracts/pilot/project.py",
			".admin/contracts/pilot/qualification.py",
			".admin/contracts/pilot/regressions.py",
			".admin/contracts/pilot/stateful.py",
			".admin/contracts/pilot/test_controller.py",
			".admin/contracts/pilot/test_github_io.py",
			".admin/contracts/pilot/test_qualification.py",
			".admin/contracts/pilot/test_schema.py",
			".admin/contracts/template/README.md",
			".admin/contracts/template/examples/consumer/main.cue",
			".admin/contracts/template/examples/limit/main.cue",
			".admin/contracts/template/examples/limit/modules/architecture.cue",
			".admin/contracts/template/examples/limit/modules/step.cue",
			".admin/contracts/template/examples/limit/step.py",
			".admin/contracts/template/main.cue",
			".admin/contracts/template/modules/architecture.cue",
			".admin/contracts/template/modules/build.cue",
			".admin/contracts/template/modules/evidence.cue",
			".admin/contracts/template/modules/model.cue",
			".admin/contracts/template/modules/promotion.cue",
			".admin/contracts/template/modules/resolve.cue",
			".admin/contracts/template/scripts/check.py",
			".admin/contracts/template/scripts/generated.py",
			".admin/contracts/template/scripts/project.py",
			".admin/contracts/template/scripts/promotion.py",
			".admin/contracts/template/scripts/test_promotion.py",
			"cue.mod/module.cue",
		]
		"tests": []
	},
	{
		"name":              "pilot.campaign-verify"
		"scratchExecutable": false
		"cwd":               ".admin/contracts/pilot"
		"argv": [
			"python3",
			"-B",
			"qualification.py",
			"--verify",
			"{run_dir}",
		]
		"requiredFiles": [
			".admin/contracts/pilot/README.md",
			".admin/contracts/pilot/controller.py",
			".admin/contracts/pilot/generated.py",
			".admin/contracts/pilot/github_io.py",
			".admin/contracts/pilot/main.cue",
			".admin/contracts/pilot/modules/adapter.cue",
			".admin/contracts/pilot/modules/architecture.cue",
			".admin/contracts/pilot/modules/schema.cue",
			".admin/contracts/pilot/modules/verification.cue",
			".admin/contracts/pilot/project.py",
			".admin/contracts/pilot/qualification.py",
			".admin/contracts/pilot/regressions.py",
			".admin/contracts/pilot/stateful.py",
			".admin/contracts/pilot/test_controller.py",
			".admin/contracts/pilot/test_github_io.py",
			".admin/contracts/pilot/test_qualification.py",
			".admin/contracts/pilot/test_schema.py",
			".admin/contracts/template/README.md",
			".admin/contracts/template/examples/consumer/main.cue",
			".admin/contracts/template/examples/limit/main.cue",
			".admin/contracts/template/examples/limit/modules/architecture.cue",
			".admin/contracts/template/examples/limit/modules/step.cue",
			".admin/contracts/template/examples/limit/step.py",
			".admin/contracts/template/main.cue",
			".admin/contracts/template/modules/architecture.cue",
			".admin/contracts/template/modules/build.cue",
			".admin/contracts/template/modules/evidence.cue",
			".admin/contracts/template/modules/model.cue",
			".admin/contracts/template/modules/promotion.cue",
			".admin/contracts/template/modules/resolve.cue",
			".admin/contracts/template/scripts/check.py",
			".admin/contracts/template/scripts/generated.py",
			".admin/contracts/template/scripts/project.py",
			".admin/contracts/template/scripts/promotion.py",
			".admin/contracts/template/scripts/test_promotion.py",
			"cue.mod/module.cue",
		]
		"tests": []
	},
]

profiles: {

	"15": #Profile & {
		pr:           15
		issue:        12
		name:         "schema"
		enabled:      true
		repository:   "fatb4f/pinnacle-desktop"
		baseRef:      "integration/pilot-reconciliation"
		approvedBase: "a737d267c26fd9de1f4fe01f032f99a695e5c4b8"
		headRef:      "fragment/pilot-reconciliation/schema"
		checks:       _baseline
	}

	"16": #Profile & {
		pr:           16
		issue:        13
		name:         "adapter"
		enabled:      false
		repository:   "fatb4f/pinnacle-desktop"
		baseRef:      "integration/pilot-reconciliation"
		approvedBase: "a737d267c26fd9de1f4fe01f032f99a695e5c4b8"
		headRef:      "fragment/pilot-reconciliation/adapter"
		checks:       list.Concat([_baseline, _adapter])
	}

	"17": #Profile & {
		pr:           17
		issue:        14
		name:         "verification"
		enabled:      false
		repository:   "fatb4f/pinnacle-desktop"
		baseRef:      "integration/pilot-reconciliation"
		approvedBase: "a737d267c26fd9de1f4fe01f032f99a695e5c4b8"
		headRef:      "fragment/pilot-reconciliation/verification"
		checks:       list.Concat([_baseline, _adapter, _verification])
	}

}

#SelectFn: func(request: #Request) -> #Profile
_select: func(request: #Request) -> #Profile: {
	if json.Validate(json.Marshal(request), #Request) {
		#Profile & profiles["\(request.pr)"] & {
			repository:   request.repository
			baseRef:      request.baseRef
			approvedBase: request.base
			headRef:      request.headRef
		}
	}
}

#Select: #SelectFn & _select
