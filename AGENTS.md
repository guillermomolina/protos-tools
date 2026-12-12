# Agent Instructions

These are the authoritative repository-local instructions for agents working
in `guillermomolina/protos-tools`.

## Project purpose

Protos Tools contains ordinary standalone applications written in Protos.

It is not a second language implementation, runtime, Standard Library,
package manager or privileged extension mechanism.

## Architectural boundaries

All application functionality must be implemented in Protos.

Production Java source is not permitted in this repository.

Do not introduce:

- Java application wrappers.
- JNI or FFM application-specific infrastructure.
- Direct access to Truffle internals.
- Runtime implementation dependencies.
- Private Standard Library implementation dependencies.
- Alternative language execution paths.
- Duplicated language parsers, lexers, Unicode segmentation, editor models,
  terminal abstractions or filesystem providers.
- Implicit host authority.
- Application-specific capability bypasses.
- A speculative application framework.

Consume only documented public Protos contracts.

When an essential public capability is missing, report the limitation and
route the required language or Standard Library work to the owning Protos
repository.

Do not emulate missing authority or weaken existing safety guarantees.

## Upstream implementation constraints

If a required upstream change involves production Java, it must be handled
separately in the main Protos repository.

No production Java change may be proposed without a verifiable equivalent
method, annotation and behavior in another Truffle language implementation,
preferably GraalPy.

Use the current upstream implementation and established Truffle mechanisms as
the reference. Historical pre-I115 Protos infrastructure is not an
implementation precedent. I115 and the bubble-sort case are the retained
references for ordinary specialized hot-path execution.

Guest primitive execution uses `long`, `double` and `boolean`, not `int`.

Preserve Protos message syntax and observable semantics while keeping ordinary
hot-path execution internal, specialized and optimizable.

Do not introduce old execution paths, compatibility fallbacks, bypasses of
existing Truffle infrastructure or invented Java mechanisms.

Do not remove existing infrastructure derived from verified Truffle
implementations or introduce mechanisms that circumvent its use.

Suspension and mutable slots do not justify violating these constraints.

Production identifiers must not contain Issue identifiers. Issue identifiers
are permitted in tests when useful.

Production source comments must not reference other Truffle language
implementations. Comparative evidence belongs in project documentation.

## Design principles

Required principles:

- Protos-first.
- KISS.
- Pay for what you need.
- Grow as you need.
- Ordinary objects and explicit composition.
- Minimal present-day infrastructure.
- Evidence-driven performance optimization.
- No speculative generalization.
- No premature common framework.

Reuse existing public library facilities rather than creating
application-local replacements.

Shared application abstractions may be extracted only after concrete,
independently implemented use cases demonstrate the need.

## Capability and resource ownership

Require explicit authority provisioning.

Preserve filesystem confinement, publication assurance, cancellation,
ownership, failure propagation and cleanup contracts.

Never treat ordinary Filesystem authority as sufficient proof of safe
publication support.

The application owns the terminal Screen lifecycle. Embedded components borrow
their presentation region and must not acquire another Screen, terminate the
host or independently assume event-loop ownership.

Do not infer that clipboard, filesystem, entropy, external process or
foreign-library authority is granted by possession of another capability.

No silent fallback when required authority or provider support is unavailable.

## Human-executor workflow

The agent investigates, reasons, reads and edits files.

The human executes:

- Builds.
- Tests.
- Programs.
- Validation.
- Dependency installation.
- State-changing Git commands.
- Repository publication.

Do not execute these operations unless the owner explicitly authorizes a
bounded exception.

Preserve unrelated local modifications.

Do not perform broad repository scans when targeted reads are sufficient.

Do not create temporary repositories, worktrees, launcher environments or
shadow implementations.

Diagnostics intended for human inspection must remain within the repository,
in an appropriate ignored directory (such as `/results/local/`), never in an
inaccessible external temporary directory.

## Design authority

The owner approves substantive architecture, public behavior, packaging,
distribution, authority and compatibility decisions.

Do not silently invent missing semantics.

Existing approved Protos public contracts remain authoritative.

D294's application-specific reconsideration (application distribution,
launch, capability provisioning and governance) is still open.

Do not implement an editor executable, package installer, application launcher
or authority-provisioning mechanism before the relevant decision is ratified.

The File Manager and Viewer are proposals, not approved implementation
contracts.

## Validation discipline

Prefer complete focal validation for the affected behavior.

Perform final integrated validation before publication when executable
applications exist.

Validate actual application behavior on JVM and Native distributions.

Use real PTY acceptance for terminal behavior, restoration, interaction and
interruption where appropriate.

Do not treat skipped tests, unavailable providers, omitted tests or
documentation-only checks as successful application validation.

Do not modify version or release metadata until the required validation has
passed.

No tests after the final version-only bump preceding publication.

## Naming and coordinates

Use these exact repository coordinates:

- Application repository: `guillermomolina/protos-tools`
- Language repository: `guillermomolina/protos`
- Project records: `guillermomolina/protos-project-docs`

Do not invent alternative owner names or namespace spellings.

## Licensing

The intended license family is Adaptive Public License 1.0.

The owner must complete and approve the repository-specific license and exact
source notice before production source is introduced.

Do not copy a generic SPDX notice as a substitute for the applicable full
notice.

Do not alter third-party license notices.
