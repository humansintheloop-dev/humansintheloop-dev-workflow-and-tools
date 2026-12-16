"""Tests for orchestrator implement config integration and plan completion."""

import io
import os
import subprocess
from unittest.mock import MagicMock

import pytest

from conftest import TempIdeaProject, menu_config_by_label
from i2code.go_cmd.implement_config import (
    INTERACTIVE, ISOLATION_CHOICES, NON_INTERACTIVE, TRUNK_MODE, WORKTREE_MODE,
)
from i2code.go_cmd.orchestrator import (
    ABORT, BACK_TO_MENU, CONFIGURE_IMPLEMENT, CONTINUE_WITH_UNCOMMITTED, EXIT, IMPLEMENT_PLAN,
    REVISE_IMPLEMENT, Orchestrator, OrchestratorDeps,
)


def _create_file(project, filename, content=""):
    path = os.path.join(project.directory, filename)
    with open(path, "w") as f:
        f.write(content)


def _success_result():
    return MagicMock(returncode=0)


def _clean_git():
    return MagicMock(return_value=MagicMock(stdout="", returncode=0))


def _git_with_uncommitted_idea_changes():
    return MagicMock(return_value=MagicMock(
        stdout=" M docs/ideas/my-feature/my-feature-plan.md\n", returncode=0,
    ))


def _setup_has_plan(project, plan_content="- [ ] **Task 1.1: Do something**\n"):
    _create_file(project, "my-feature-idea.md")
    _create_file(project, "my-feature-spec.md")
    _create_file(project, "my-feature-plan.md", plan_content)


class _OrchestratorRun:
    """Captured output from an orchestrator run."""

    def __init__(self):
        self.menu_displayed = ""
        self.output_displayed = ""
        self.exit_code = None


def _run_has_plan_orchestrator(project, menu_labels, *,
                               config_kwargs=None, implement_runner=None):
    """Setup a has-plan project, run an orchestrator, and return captured output.

    Callers needing custom plan content should call _setup_has_plan() before
    this function; default plan files are created automatically when absent.

    Returns:
        _OrchestratorRun with menu_displayed, output_displayed, and exit_code.
    """
    if not os.path.exists(project.plan_file):
        _setup_has_plan(project)

    if config_kwargs is not None:
        from i2code.go_cmd.implement_config import write_implement_config
        config_kwargs.setdefault("isolation_type", "none")
        write_implement_config(project.implement_config_file, **config_kwargs)

    config = menu_config_by_label(menu_labels)
    output = io.StringIO()
    deps = OrchestratorDeps(
        menu_config=config,
        git_runner=_clean_git(),
        implement_runner=implement_runner,
        output=output,
    )
    return _drive_orchestrator(project, deps, config, output)


def _drive_orchestrator(project, deps, menu_config, output):
    """Drive an Orchestrator with prebuilt deps and capture exit/output."""
    orch = Orchestrator(project, deps=deps)
    result = _OrchestratorRun()
    try:
        orch.run()
    except SystemExit as e:
        result.exit_code = e.code
    result.menu_displayed = menu_config.output.getvalue()
    result.output_displayed = output.getvalue()
    return result


# ---------------------------------------------------------------------------
# Implement menu label shows build_implement_label
# ---------------------------------------------------------------------------


@pytest.mark.unit
class TestImplementMenuLabel:

    @pytest.mark.parametrize("config_kwargs,expected_text", [
        (None, "Implement the entire plan: i2code implement"),
        (dict(interactive=False, trunk=True),
         "i2code implement --non-interactive --trunk"),
    ])
    def test_has_plan_menu_shows_implement_label(self, config_kwargs,
                                                 expected_text):
        with TempIdeaProject("my-feature") as project:
            result = _run_has_plan_orchestrator(
                project, [EXIT], config_kwargs=config_kwargs,
            )
            assert expected_text in result.menu_displayed


# ---------------------------------------------------------------------------
# "Configure implement options" visibility
# ---------------------------------------------------------------------------


@pytest.mark.unit
class TestConfigureOptionVisibility:

    def test_configure_shown_when_no_config(self):
        with TempIdeaProject("my-feature") as project:
            result = _run_has_plan_orchestrator(
                project, [EXIT], config_kwargs=None,
            )
            assert CONFIGURE_IMPLEMENT in result.menu_displayed

    def test_revise_shown_when_config_exists(self):
        with TempIdeaProject("my-feature") as project:
            result = _run_has_plan_orchestrator(
                project, [EXIT],
                config_kwargs=dict(interactive=True, trunk=False),
            )
            assert REVISE_IMPLEMENT in result.menu_displayed


# ---------------------------------------------------------------------------
# Implement selection: prompts for config when missing, runs implement
# ---------------------------------------------------------------------------


@pytest.mark.unit
class TestImplementSelectionPromptsWhenNoConfig:

    @pytest.mark.xfail(reason="updated in ST2/ST3", strict=True)
    def test_implement_prompts_for_config_then_runs(self):
        with TempIdeaProject("my-feature") as project:
            mock_implement = MagicMock(return_value=_success_result())
            user_choices = [IMPLEMENT_PLAN, INTERACTIVE, ISOLATION_CHOICES[0], WORKTREE_MODE, EXIT]
            _run_has_plan_orchestrator(
                project, user_choices,
                implement_runner=mock_implement,
            )
            mock_implement.assert_called_once()
            assert os.path.isfile(project.implement_config_file)


# ---------------------------------------------------------------------------
# Implement runner receives correct flags and directory
# ---------------------------------------------------------------------------


@pytest.mark.unit
class TestImplementRunnerReceivesConfig:

    @pytest.mark.parametrize("config_kwargs,expected_flags", [
        (dict(interactive=False, trunk=True), ["--non-interactive", "--trunk"]),
        pytest.param(
            dict(interactive=False, trunk=False), ["--non-interactive"],
            marks=pytest.mark.xfail(reason="updated in ST2/ST3", strict=True),
        ),
    ])
    def test_implement_runner_receives_expected_flags(self, config_kwargs,
                                                      expected_flags):
        with TempIdeaProject("my-feature") as project:
            mock_implement = MagicMock(return_value=_success_result())
            _run_has_plan_orchestrator(
                project, [IMPLEMENT_PLAN, EXIT],
                config_kwargs=config_kwargs,
                implement_runner=mock_implement,
            )
            flags, directory = mock_implement.call_args[0]
            for flag in expected_flags:
                assert flag in flags
            assert directory == project.directory


def _run_with_uncommitted_idea_changes(project, menu_labels, *,
                                       trunk, implement_runner):
    """Run a has-plan orchestrator whose idea directory has uncommitted changes."""
    from i2code.go_cmd.implement_config import write_implement_config
    _setup_has_plan(project)
    write_implement_config(
        project.implement_config_file,
        interactive=False, isolation_type="none", trunk=trunk,
    )
    config = menu_config_by_label(menu_labels)
    output = io.StringIO()
    deps = OrchestratorDeps(
        menu_config=config,
        git_runner=_git_with_uncommitted_idea_changes(),
        implement_runner=implement_runner,
        output=output,
    )
    return _drive_orchestrator(project, deps, config, output)


@pytest.mark.unit
class TestTrunkImplementWithUncommittedIdeaChanges:

    def test_continue_passes_ignore_uncommitted_flag(self):
        with TempIdeaProject("my-feature") as project:
            mock_implement = MagicMock(return_value=_success_result())
            _run_with_uncommitted_idea_changes(
                project, [IMPLEMENT_PLAN, CONTINUE_WITH_UNCOMMITTED, EXIT],
                trunk=True, implement_runner=mock_implement,
            )
            flags, _ = mock_implement.call_args[0]
            assert "--ignore-uncommitted-idea-changes" in flags

    def test_back_to_menu_does_not_run_implement(self):
        with TempIdeaProject("my-feature") as project:
            mock_implement = MagicMock(return_value=_success_result())
            _run_with_uncommitted_idea_changes(
                project, [IMPLEMENT_PLAN, BACK_TO_MENU, EXIT],
                trunk=True, implement_runner=mock_implement,
            )
            mock_implement.assert_not_called()

    def test_worktree_mode_does_not_ask_or_ignore_uncommitted(self):
        with TempIdeaProject("my-feature") as project:
            mock_implement = MagicMock(return_value=MagicMock(returncode=1))
            result = _run_with_uncommitted_idea_changes(
                project, [IMPLEMENT_PLAN, ABORT],
                trunk=False, implement_runner=mock_implement,
            )
            flags, _ = mock_implement.call_args[0]
            assert "--ignore-uncommitted-idea-changes" not in flags
            assert CONTINUE_WITH_UNCOMMITTED not in result.menu_displayed


# ---------------------------------------------------------------------------
# Configure implement options re-prompts and overwrites
# ---------------------------------------------------------------------------


@pytest.mark.unit
class TestConfigureImplementOptions:

    def test_configure_reprompts_and_overwrites_config(self):
        from i2code.go_cmd.implement_config import read_implement_config

        with TempIdeaProject("my-feature") as project:
            user_choices = [
                REVISE_IMPLEMENT, NON_INTERACTIVE, ISOLATION_CHOICES[0], TRUNK_MODE, EXIT,
            ]
            _run_has_plan_orchestrator(
                project, user_choices,
                config_kwargs=dict(interactive=True, trunk=False),
            )
            updated = read_implement_config(project.implement_config_file)
            assert updated["interactive"] is False
            assert updated["trunk"] is True


@pytest.mark.unit
class TestEnsureImplementConfigWritesIsolationType:

    @pytest.mark.parametrize("isolation_index,extra_choices,expected", [
        pytest.param(
            0, [WORKTREE_MODE], "none",
            marks=pytest.mark.xfail(reason="updated in ST2/ST3", strict=True),
        ),
        (1, [], "nono"),
    ])
    def test_ensure_config_writes_isolation_type(self, isolation_index,
                                                  extra_choices, expected):
        from i2code.go_cmd.implement_config import read_implement_config

        with TempIdeaProject("my-feature") as project:
            _setup_has_plan(project)
            _materialise_worktree_plan(
                project, "- [ ] **Task 1.1: Not done**\n", suffix="cl",
            )
            mock_implement = MagicMock(return_value=_success_result())
            user_choices = [
                IMPLEMENT_PLAN, INTERACTIVE, ISOLATION_CHOICES[isolation_index],
                *extra_choices, EXIT,
            ]
            _run_has_plan_orchestrator(
                project, user_choices, implement_runner=mock_implement,
            )
            config = read_implement_config(project.implement_config_file)
            assert config["isolation_type"] == expected


@pytest.mark.unit
class TestConfigureImplementWritesIsolationType:

    def test_configure_writes_isolation_type(self):
        from i2code.go_cmd.implement_config import read_implement_config

        with TempIdeaProject("my-feature") as project:
            _run_has_plan_orchestrator(
                project,
                [REVISE_IMPLEMENT, NON_INTERACTIVE, ISOLATION_CHOICES[2], EXIT],
                config_kwargs=dict(interactive=True, trunk=False),
            )
            updated = read_implement_config(project.implement_config_file)
            assert updated["isolation_type"] == "container"


# ---------------------------------------------------------------------------
# Display implement config
# ---------------------------------------------------------------------------


@pytest.mark.unit
class TestDisplayImplementConfig:

    @pytest.mark.xfail(reason="updated in ST2/ST3", strict=True)
    def test_displays_config_before_running_implement(self):
        with TempIdeaProject("my-feature") as project:
            mock_implement = MagicMock(return_value=_success_result())
            result = _run_has_plan_orchestrator(
                project, [IMPLEMENT_PLAN, EXIT],
                config_kwargs=dict(interactive=True, trunk=False),
                implement_runner=mock_implement,
            )
            assert "Implementation options:" in result.output_displayed
            assert "Mode: interactive" in result.output_displayed
            assert "Branch: worktree" in result.output_displayed

    def test_displays_isolation_type(self):
        with TempIdeaProject("my-feature") as project:
            _setup_has_plan(project)
            _materialise_worktree_plan(
                project, "- [ ] **Task 1.1: Not done**\n", suffix="cl",
            )
            mock_implement = MagicMock(return_value=_success_result())
            result = _run_has_plan_orchestrator(
                project, [IMPLEMENT_PLAN, EXIT],
                config_kwargs=dict(interactive=True, trunk=False, isolation_type="nono"),
                implement_runner=mock_implement,
            )
            assert "Isolation: nono" in result.output_displayed


# ---------------------------------------------------------------------------
# Plan completion detection
# ---------------------------------------------------------------------------


def _materialise_worktree_plan(project, plan_text, suffix="wt"):
    """Create a sibling worktree/clone plan layout next to the main repo.

    Builds `<project_root_parent>/<basename>-wt/<basename>-wt-<name>/...` for a
    worktree, or `<project_root_parent>/<basename>-cl-<name>/...` for a clone,
    with `<idea-relpath>/<name>-plan.md` populated with `plan_text`, and returns
    the absolute plan-file path.
    """
    project_root = project.project_root
    parent_dir = os.path.dirname(project_root)
    basename = os.path.basename(project_root)
    sibling_root = os.path.join(parent_dir, f"{basename}-{suffix}-{project.name}")
    if suffix == "wt":
        sibling_root = os.path.join(parent_dir, f"{basename}-wt", f"{basename}-wt-{project.name}")
    idea_relpath = os.path.relpath(project.directory, project_root)
    sibling_idea_dir = os.path.join(sibling_root, idea_relpath)
    os.makedirs(sibling_idea_dir, exist_ok=True)
    plan_path = os.path.join(sibling_idea_dir, f"{project.name}-plan.md")
    with open(plan_path, "w", encoding="utf-8") as f:
        f.write(plan_text)
    return plan_path


_CONTRAST_INCOMPLETE_MAIN = (
    "## Steel Thread 1: Feature\n\n"
    "- [ ] **Task 1.1: Not done in main repo**\n"
)
_CONTRAST_COMPLETE_MAIN = (
    "## Steel Thread 1: Feature\n\n"
    "- [x] **Task 1.1: Main repo plan is fully checked**\n"
)


class _SiblingPlanScenario:
    """Bundle of per-mode parameters for sibling-mode plan-completion tests."""

    def __init__(self, *, suffix, isolation_type, user_choices, expect_complete):
        self.suffix = suffix
        self.isolation_type = isolation_type
        self.user_choices = user_choices
        self.expect_complete = expect_complete


def _assert_sibling_mode_plan_completion(project, sibling_plan_text, scenario):
    """Set up a sibling-mode plan-completion scenario and assert the banner.

    Materialises an opposite main-repo plan (so a resolver fall-through to the
    main repo would produce the wrong banner), places `sibling_plan_text` at
    the `-<scenario.suffix>-` sibling, drives the orchestrator with
    `scenario.user_choices`, and asserts the workflow-complete /
    uncompleted-tasks banners match `scenario.expect_complete`.
    """
    contrast = (
        _CONTRAST_INCOMPLETE_MAIN if scenario.expect_complete
        else _CONTRAST_COMPLETE_MAIN
    )
    _setup_has_plan(project, contrast)
    _materialise_worktree_plan(project, sibling_plan_text, suffix=scenario.suffix)
    result = _run_has_plan_orchestrator(
        project, scenario.user_choices,
        config_kwargs=dict(
            interactive=True, trunk=False,
            isolation_type=scenario.isolation_type,
        ),
        implement_runner=MagicMock(return_value=_success_result()),
    )
    if scenario.expect_complete:
        assert result.exit_code == 0
        assert "Workflow Complete!" in result.output_displayed
        assert "Plan has uncompleted tasks" not in result.output_displayed
    else:
        assert result.exit_code is None
        assert "Plan has uncompleted tasks" in result.output_displayed
        assert "Workflow Complete!" not in result.output_displayed


@pytest.mark.unit
class TestPlanCompletionTrunk:

    @pytest.mark.parametrize("plan_content,user_choices,expect_complete", [
        (
            "## Steel Thread 1: Feature\n\n"
            "- [x] **Task 1.1: Done**\n- [x] **Task 1.2: Also done**\n",
            [IMPLEMENT_PLAN],
            True,
        ),
        (
            "## Steel Thread 1: Feature\n\n"
            "- [x] **Task 1.1: Done**\n- [ ] **Task 1.2: Not done**\n",
            [IMPLEMENT_PLAN, EXIT],
            False,
        ),
    ])
    def test_trunk_mode_plan_completion_detection(self, plan_content,
                                                   user_choices,
                                                   expect_complete):
        with TempIdeaProject("my-feature") as project:
            _setup_has_plan(project, plan_content)
            result = _run_has_plan_orchestrator(
                project, user_choices,
                config_kwargs=dict(
                    interactive=True, trunk=True, isolation_type="none",
                ),
                implement_runner=MagicMock(return_value=_success_result()),
            )
            if expect_complete:
                assert result.exit_code == 0
                assert "Workflow Complete!" in result.output_displayed
                assert "Plan has uncompleted tasks" not in result.output_displayed
            else:
                assert result.exit_code is None
                assert "Plan has uncompleted tasks" in result.output_displayed
                assert "Workflow Complete!" not in result.output_displayed


_COMPLETE_PLAN = (
    "## Steel Thread 1: Feature\n\n"
    "- [x] **Task 1.1: Done**\n- [x] **Task 1.2: Also done**\n"
)
_INCOMPLETE_PLAN = (
    "## Steel Thread 1: Feature\n\n"
    "- [x] **Task 1.1: Done**\n- [ ] **Task 1.2: Not done**\n"
)


@pytest.mark.unit
class TestPlanCompletionWorktree:

    def test_worktree_mode_complete_plan_prints_workflow_complete(self):
        with TempIdeaProject("my-feature") as project:
            _assert_sibling_mode_plan_completion(
                project, _COMPLETE_PLAN,
                _SiblingPlanScenario(
                    suffix="wt", isolation_type="none",
                    user_choices=[IMPLEMENT_PLAN], expect_complete=True,
                ),
            )

    def test_worktree_mode_incomplete_plan_prints_uncompleted_banner(self):
        with TempIdeaProject("my-feature") as project:
            _assert_sibling_mode_plan_completion(
                project, _INCOMPLETE_PLAN,
                _SiblingPlanScenario(
                    suffix="wt", isolation_type="none",
                    user_choices=[IMPLEMENT_PLAN, EXIT], expect_complete=False,
                ),
            )


@pytest.mark.unit
class TestPlanCompletionNono:

    def test_nono_mode_complete_plan_prints_workflow_complete(self):
        with TempIdeaProject("my-feature") as project:
            _assert_sibling_mode_plan_completion(
                project, _COMPLETE_PLAN,
                _SiblingPlanScenario(
                    suffix="cl", isolation_type="nono",
                    user_choices=[IMPLEMENT_PLAN], expect_complete=True,
                ),
            )


@pytest.mark.unit
class TestPlanCompletionContainer:

    def test_container_mode_complete_plan_prints_workflow_complete(self):
        with TempIdeaProject("my-feature") as project:
            _assert_sibling_mode_plan_completion(
                project, _COMPLETE_PLAN,
                _SiblingPlanScenario(
                    suffix="cl", isolation_type="container",
                    user_choices=[IMPLEMENT_PLAN], expect_complete=True,
                ),
            )


def _init_git_repo_with_origin(project_root, origin_url):
    """Initialise a git repo at `project_root` with an `origin` remote.

    Required for VM-mode plan completion tests so the resolver's
    `git remote get-url origin` invocation can resolve `<owner>/<repo>`.
    """
    subprocess.run(
        ["git", "init"], cwd=project_root,
        check=True, capture_output=True,
    )
    subprocess.run(
        ["git", "remote", "add", "origin", origin_url],
        cwd=project_root, check=True, capture_output=True,
    )


def _run_vm_mode_orchestrator(project, gh_runner, *, user_choices=None):
    """Drive an orchestrator configured for VM-mode plan completion."""
    from i2code.go_cmd.implement_config import write_implement_config

    write_implement_config(
        project.implement_config_file,
        interactive=True, trunk=False, isolation_type="vm",
    )
    if user_choices is None:
        user_choices = [IMPLEMENT_PLAN]
    menu_config = menu_config_by_label(user_choices)
    output = io.StringIO()
    deps = OrchestratorDeps(
        menu_config=menu_config,
        git_runner=_clean_git(),
        implement_runner=MagicMock(return_value=_success_result()),
        output=output,
        gh_runner=gh_runner,
    )
    return _drive_orchestrator(project, deps, menu_config, output)


@pytest.mark.unit
class TestPlanCompletionVm:

    def test_vm_mode_complete_plan_prints_workflow_complete(self):
        with TempIdeaProject("my-feature") as project:
            _setup_has_plan(project, _CONTRAST_INCOMPLETE_MAIN)
            _init_git_repo_with_origin(
                project.project_root,
                "https://github.com/test-owner/test-repo.git",
            )
            gh_runner = MagicMock(
                return_value=subprocess.CompletedProcess(
                    args=[], returncode=0,
                    stdout=_COMPLETE_PLAN, stderr="",
                ),
            )
            result = _run_vm_mode_orchestrator(project, gh_runner)
            expected_argv = [
                "gh", "api",
                "repos/test-owner/test-repo/contents/"
                "docs/ideas/active/my-feature/my-feature-plan.md"
                "?ref=idea/my-feature",
                "-H", "Accept: application/vnd.github.raw",
            ]
            gh_runner.assert_called_once_with(expected_argv)
            assert result.exit_code == 0
            assert "Workflow Complete!" in result.output_displayed

    @pytest.mark.parametrize("gh_runner_factory,expected_reason", [
        (
            lambda: MagicMock(
                return_value=subprocess.CompletedProcess(
                    args=[], returncode=1, stdout="", stderr="404 Not Found",
                ),
            ),
            "404 Not Found",
        ),
        (
            lambda: MagicMock(side_effect=FileNotFoundError("gh not installed")),
            "gh not installed",
        ),
    ])
    def test_vm_mode_gh_failure_prints_diagnostic_only(
        self, gh_runner_factory, expected_reason,
    ):
        with TempIdeaProject("my-feature") as project:
            _setup_has_plan(project, _CONTRAST_INCOMPLETE_MAIN)
            _init_git_repo_with_origin(
                project.project_root,
                "https://github.com/test-owner/test-repo.git",
            )
            gh_runner = gh_runner_factory()
            result = _run_vm_mode_orchestrator(
                project, gh_runner, user_choices=[IMPLEMENT_PLAN, EXIT],
            )
            diagnostic_lines = [
                line for line in result.output_displayed.splitlines()
                if line.startswith("Could not check plan completion: ")
            ]
            assert len(diagnostic_lines) == 1
            assert expected_reason in diagnostic_lines[0]
            assert "Workflow Complete!" not in result.output_displayed
            assert "Plan has uncompleted tasks" not in result.output_displayed
            assert result.exit_code is None


@pytest.mark.unit
class TestPlanCompletionMissingConfig:

    def test_missing_config_reads_main_repo_plan(self):
        with TempIdeaProject("my-feature") as project:
            _setup_has_plan(project, _COMPLETE_PLAN)

            def deleting_implement_runner(_flags, _directory):
                os.remove(project.implement_config_file)
                return _success_result()

            result = _run_has_plan_orchestrator(
                project, [IMPLEMENT_PLAN],
                config_kwargs=dict(
                    interactive=True, trunk=False, isolation_type="none",
                ),
                implement_runner=deleting_implement_runner,
            )
            assert result.exit_code == 0
            assert "Workflow Complete!" in result.output_displayed
