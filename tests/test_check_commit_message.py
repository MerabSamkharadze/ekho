from pathlib import Path

import pytest
from check_commit_message import EXIT_INVALID, EXIT_OK, EXIT_USAGE, main, problems


@pytest.mark.parametrize(
    "message",
    [
        "feat(ingest): stream downloads with a size limit",
        "feat(logging): route all log records through one structlog chain",
        "fix(asr): keep segment offsets on the original timeline",
        "docs: record the audio sources and their terms",
        "ci: run the checks on linux, windows and macos",
        "feat(api)!: drop the first search endpoint",
        "refactor(nlp): process every alias in one pass",
        "chore: bring the lockfile up to date",
        "feat(llm): embed the prompt version in each assessment",
        "docs: describe the architecture and record ADR-0001",
        "feat(db): add the baseline migration\n\nThe schema builds on pg_trgm.\n\nRefs: ADR-0002\n",
        "docs: link the terms\n\nhttps://example.org/" + "a" * 80,
    ],
)
def test_well_formed_messages_pass(message: str) -> None:
    assert problems(message) == []


@pytest.mark.parametrize(
    "message",
    [
        "Merge branch 'main' of github.com:MerabSamkharadze/ekho",
        "Merge pull request #3 from octocat/fix-typo",
        'Revert "feat(cli): add the run command"',
        "fixup! feat(cli): add the run command",
        "squash! feat(cli): add the run command",
        "amend! feat(cli): add the run command",
    ],
)
def test_messages_that_git_writes_pass(message: str) -> None:
    assert problems(message) == []


@pytest.mark.parametrize(
    ("message", "complaint"),
    [
        ("update", "type(scope): subject"),
        ("feat(cli) add a flag", "type(scope): subject"),
        ("feat(cli):add a flag", "type(scope): subject"),
        ("feature(cli): add a flag", "unknown type 'feature'"),
        ("feat(utils): add a helper", "unknown scope 'utils'"),
        ("feat(): add a flag", "unknown scope ''"),
        ("feat: ...", "too short"),
        ("fix(asr): offsets", "too short"),
        ("feat(cli): Add a flag", "lowercase"),
        ("feat(cli): add a flag.", "period"),
        ("feat(cli): added a flag", "imperative"),
        ("fix(asr): fixing segment offsets", "imperative"),
        ("fix(asr): fixes segment offsets", "imperative"),
        ("feat(cli): add " + "a very long subject " * 4, "the limit is 72"),
        ("feat(cli): add a flag\nwith no blank line", "blank line"),
        ("feat(cli): add a flag\n\n" + "a wordy body " * 7, "wrap the body"),
        ("", "empty"),
        ("# only a comment\n", "empty"),
    ],
)
def test_malformed_messages_are_explained(message: str, complaint: str) -> None:
    assert any(complaint in problem for problem in problems(message)), problems(message)


def test_git_comments_and_the_verbose_diff_are_ignored() -> None:
    message = (
        "\nfeat(cli): add the run command\n\n"
        "# Please enter the commit message for your changes.\n"
        "# ------------------------ >8 ------------------------\n"
        "diff --git a/src/ekho/cli.py b/src/ekho/cli.py with a line far longer than seventy-two\n"
    )

    assert problems(message) == []


def test_every_problem_is_reported_at_once() -> None:
    assert len(problems("feat(nope): Added things.")) == 4


def test_main_accepts_a_good_message_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    message_file = tmp_path / "COMMIT_EDITMSG"
    message_file.write_text("feat(cli): add the run command\n", encoding="utf-8")

    assert main([str(message_file)]) == EXIT_OK
    assert capsys.readouterr().err == ""


def test_main_rejects_a_bad_message_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    message_file = tmp_path / "COMMIT_EDITMSG"
    message_file.write_text("update\n", encoding="utf-8")

    assert main([str(message_file)]) == EXIT_INVALID
    assert "commit message:" in capsys.readouterr().err


def test_main_needs_exactly_one_file(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == EXIT_USAGE
    assert "usage" in capsys.readouterr().err
