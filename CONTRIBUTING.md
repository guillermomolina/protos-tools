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

At present, the repository contains project documentation and repository
hygiene infrastructure only. Its automated checks
cover repository hygiene: required files and whitespace errors in the change.
These checks are not application validation.

Once executable applications exist, changes affecting them must also pass
application acceptance as described in [AGENTS.md](AGENTS.md). The
corresponding commands and procedures will be documented when they exist.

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
