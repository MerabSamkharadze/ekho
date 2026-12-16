"""Check a commit message against the project's Conventional Commits rules.

pre-commit runs this as a ``commit-msg`` hook, with the message file as the only argument.

- First line: ``type(scope): subject`` or ``type: subject``; ``!`` before the colon marks a
  breaking change. The type and the scope come from ``TYPES`` and ``SCOPES``.
- The first line has at most 72 characters. The subject is specific (at least two words),
  starts with a lowercase letter, is in the imperative mood and has no final period.
- The body follows one blank line; its lines have at most 72 characters, except a line
  that is one long token, such as a URL.

Messages that git writes itself (merges, reverts, fixup and squash markers) pass. The
imperative-mood check is a heuristic: it rejects first words like "added", "adding" and
"adds", and lets real verbs with those endings through ("embed", "bring", "process").
"""

import re
import sys
from collections.abc import Sequence
from pathlib import Path

TYPES = ("feat", "fix", "refactor", "perf", "test", "docs", "build", "ci", "chore")
SCOPES = (
    "cli",
    "config",
    "logging",
    "ingest",
    "audio",
    "asr",
    "nlp",
    "llm",
    "db",
    "pipeline",
    "api",
    "web",
    "eval",
)
MAX_LINE_LENGTH = 72
MIN_SUBJECT_WORDS = 2

# Prefixes of the messages that git itself writes.
GIT_GENERATED_PREFIXES = ("Merge ", "Revert ", "fixup! ", "squash! ", "amend! ")
# `git commit --verbose` appends the diff below this line; git drops it from the message.
SCISSORS_LINE = "# ------------------------ >8 ------------------------"
COMMENT_PREFIX = "#"

HEADER = re.compile(r"(?P<type>[a-z]+)(?:\((?P<scope>[^()]*)\))?(?P<breaking>!)?: (?P<subject>.*)")

# Real verbs whose imperative form ends like a past tense or a gerund.
IMPERATIVE_EXCEPTIONS = frozenset(
    {
        "bleed",
        "breed",
        "embed",
        "exceed",
        "feed",
        "heed",
        "need",
        "proceed",
        "seed",
        "shed",
        "speed",
        "succeed",
        "bring",
        "ping",
        "ring",
        "sing",
        "spring",
        "sting",
        "string",
        "swing",
    }
)
# After these endings a final "s" is part of the verb: "process", "focus", "alias", "analysis".
VERB_ENDINGS_WITH_S = ("ss", "us", "as", "is")
# Shorter words ending in "s" ("has", "is") are not third-person verb forms worth flagging.
MIN_THIRD_PERSON_LENGTH = 4

EXIT_OK = 0
EXIT_INVALID = 1
EXIT_USAGE = 2


def message_lines(raw_message: str) -> list[str]:
    """Return the lines git keeps: no comments, nothing below the scissors, no blank edges."""
    text = raw_message.split(SCISSORS_LINE, 1)[0]
    lines = [line.rstrip() for line in text.splitlines() if not line.startswith(COMMENT_PREFIX)]
    while lines and not lines[-1]:
        lines.pop()
    while lines and not lines[0]:
        lines.pop(0)
    return lines


def is_imperative(word: str) -> bool:
    """Tell whether ``word`` reads as an imperative verb (a heuristic; see the module docstring)."""
    word = word.lower()
    if word in IMPERATIVE_EXCEPTIONS:
        return True
    if word.endswith(("ed", "ing")):
        return False
    third_person = (
        len(word) >= MIN_THIRD_PERSON_LENGTH
        and word.endswith("s")
        and not word.endswith(VERB_ENDINGS_WITH_S)
    )
    return not third_person


def subject_problems(subject: str) -> list[str]:
    """Return what is wrong with the subject, the text after ``type(scope): ``."""
    words = subject.split()
    if len(words) < MIN_SUBJECT_WORDS:
        return [f"the subject {subject!r} is too short to say what changed"]
    found = []
    if not subject[0].islower():
        found.append("start the subject with a lowercase letter")
    if subject.endswith("."):
        found.append("end the subject without a period")
    if not is_imperative(words[0]):
        found.append(f"write the subject in the imperative mood: 'add', not {words[0]!r}")
    return found


def header_problems(header: str) -> list[str]:
    """Return what is wrong with the first line."""
    match = HEADER.fullmatch(header)
    if match is None:
        return [f"the first line must read 'type(scope): subject' or 'type: subject': {header!r}"]
    found = []
    if match["type"] not in TYPES:
        found.append(f"unknown type {match['type']!r}; use one of: {', '.join(TYPES)}")
    scope = match["scope"]
    if scope is not None and scope not in SCOPES:
        found.append(f"unknown scope {scope!r}; use one of: {', '.join(SCOPES)}, or none")
    if len(header) > MAX_LINE_LENGTH:
        found.append(f"the first line has {len(header)} characters; the limit is {MAX_LINE_LENGTH}")
    return found + subject_problems(match["subject"])


def body_problems(lines: Sequence[str]) -> list[str]:
    """Return what is wrong with the lines after the first."""
    found = []
    if len(lines) > 1 and lines[1]:
        found.append("leave one blank line between the first line and the body")
    for number, line in enumerate(lines[1:], start=2):
        if len(line) > MAX_LINE_LENGTH and len(line.split()) > 1:
            found.append(
                f"line {number} has {len(line)} characters; wrap the body at {MAX_LINE_LENGTH}"
            )
    return found


def problems(raw_message: str) -> list[str]:
    """Return everything wrong with a commit message; an empty list means it passes."""
    lines = message_lines(raw_message)
    if not lines:
        return ["the message is empty"]
    if lines[0].startswith(GIT_GENERATED_PREFIXES):
        return []
    return header_problems(lines[0]) + body_problems(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Check the message file named on the command line; report problems on stderr."""
    arguments = sys.argv[1:] if argv is None else argv
    if len(arguments) != 1:
        sys.stderr.write("usage: check_commit_message.py COMMIT_MESSAGE_FILE\n")
        return EXIT_USAGE
    found = problems(Path(arguments[0]).read_text(encoding="utf-8"))
    for problem in found:
        sys.stderr.write(f"commit message: {problem}\n")
    if found:
        sys.stderr.write("the rules are at the top of scripts/check_commit_message.py\n")
        return EXIT_INVALID
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
