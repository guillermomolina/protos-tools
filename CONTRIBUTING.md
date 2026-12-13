# Contributing to Protos Tools

Thank you for your interest in Protos Tools. This guide describes how changes
are proposed and integrated.

## Before you start

- Discuss substantial changes in an Issue before implementation.
- Select an approved, bounded work item.
- Read [AGENTS.md](AGENTS.md); its rules apply to human and AI-assisted
  contributions alike.

## Implementation rules

- Use only public Protos APIs.
- Keep application implementation in Protos.
- Introduce tests alongside observable application behavior.
- Do not submit a new application framework without demonstrated need.
- Preserve unrelated work in the files and areas you touch.

## Validation

Validate changes before publication.

The automated checks cover repository hygiene and static structure: required
files, license notices, the absence of Java sources and whitespace errors in
the change. These checks are not application validation.

Changes affecting an application must also pass its Protos tests and real-PTY
acceptance exclusively on Native distributions, as described in
[AGENTS.md](AGENTS.md). The Editor's commands are documented in
[applications/editor/README.md](applications/editor/README.md#validation).

The external Editor observer uses standard-library ctypes in the uv-managed
`applications/editor/acceptance/.venv` and separately provisioned system
libvterm 0.3.x (Linux SONAME `libvterm.so.0`). Do not vendor or distribute
that validation library with the application. The requirements file is
comment-only; synchronization removes the former Python dependencies.
Follow the exact uv setup, dependency check,
unittest and Native commands in the
[acceptance guide](applications/editor/acceptance/README.md). Do not use
global pip, system-wide Python installation, sudo or manual environment activation.
The observer reconstructs known Editor output, not complete xterm behavior.
Keep screen transitions, raw PTY logs, exact filesystem effects, process
status and termios restoration as distinct evidence. Incremental evidence
includes `progress.log`, `screen.txt` and `failure-screen.txt`.

Focal runs classify exclusions as `SKIPPED` and require a nonempty selection
with every selected scenario passing. Selected `NOT RUN` and `FAIL` cause
failure, including missing Wayland configuration. The maintainer observed 136/136 Native Protos tests on Protos
0.4.287-SNAPSHOT at `a5e9e157f73d519949a0bbfe4d4f9139e90ce033`,
38/38 libvterm observer tests, six successful historical replays and six
successful live corrective focal scenarios. The subsequent full Native PTY
run recorded 31 PASS, one FAIL (33, expected `Ra`, observed `QRa`), and one
NOT RUN (26, no dedicated Wayland compositor). These were intermediate results, superseded by final integrated validation.
Use `make check-all` from the repository root before publication.
Historical replay cannot replace live acceptance.
File edits alone do not establish validation.

## Pull Requests

- Use Pull Requests for integration.
- Complete the Pull Request template, reporting validation honestly,
  including tests that were not applicable, not executed or failed.
- Disclose material AI assistance in the Pull Request description. Prompt
  transcripts and AI-generated percentages are not required.

## Licensing

Protos Tools is licensed under the Adaptive Public License 1.0
(APL-1.0). See [LICENSE.TXT](LICENSE.TXT).

Apply the source-code license notice requirements in AGENTS.md.
Preserve all applicable third-party copyright and license notices.

## Commit messages

Use concise English single-line commit messages.
