# Protos Tools

Protos Tools is a collection of standalone applications written in
[Protos](https://github.com/guillermomolina/protos). Its purpose is to
demonstrate and use Protos as a general-purpose application development
platform, by building ordinary, independently developed applications on top of
the public Protos language and Standard Library.

> **Status:** No application is currently available. The applications listed
> below are planned or proposed; none of them is a released product.

## Related projects

- [Protos language repository](https://github.com/guillermomolina/protos)
- [Protos project documentation](https://github.com/guillermomolina/protos-project-docs)
- [Protos Issue #1462](https://github.com/guillermomolina/protos/issues/1462)
- [Protos Issue #1465](https://github.com/guillermomolina/protos/issues/1465)

## Application roadmap

| Application | Description | Status |
| --- | --- | --- |
| Editor | Standalone terminal source and text editor | Distribution design selected; implementation prerequisites pending |
| File Manager | Dual-pane terminal file manager inspired by Midnight Commander | Proposed |
| Viewer | Standalone text and binary file viewer | Proposed |

"Planned" means the application is intended but its implementation is not yet
authorized. "Proposed" means the application is under consideration and has no
approved implementation contract.

## Architecture

The two repositories have distinct responsibilities:

- **Protos** provides the runtime, the language, the Standard Library and the
  intrinsic development tools.
- **Protos Tools** provides independent applications that consume public Protos
  interfaces.

This boundary is strict:

- Protos has no dependency on Protos Tools.
- Applications have no privileged access to runtime internals.
- Applications do not duplicate Standard Library facilities; missing
  capabilities are addressed in the Protos repository.
- Applications have an independent development and release lifecycle.
- The selected Editor uses ordinary Protos package execution.
- Initial Editor distribution is an independently versioned source package
  with matching manifest and lockfile and an identified compatible Protos
  distribution.
- A global installer, dedicated launcher or package registry is not required
  by the selected Editor architecture.

The intended future layout places each application under its own directory,
such as `applications/editor/`. These directories will be created only when
they contain real implementation content.

## Development

All application functionality is implemented in Protos, using only documented
public Protos contracts. Repository-local rules for contributors and coding
agents are defined in [AGENTS.md](AGENTS.md).

## Selected Editor execution model

The Editor distribution and launch model is recorded in
[D294-C1-R5-R1](https://github.com/guillermomolina/protos-project-docs/blob/c5f775f40096c581814c55bae01a5f7fad726a52/docs/project/decisions/tooling/D294_C1_R5_R1_STANDALONE_EDITOR_DISTRIBUTION_SELECTED_2026_12_12.md).

The selected execution entry is \`protos run Main\`, from the application's
own package root. Runtime options precede the entry and application
arguments follow it. All required host capabilities must be granted
explicitly through supported public mechanisms.

This describes the selected architecture, not an available executable.
There are currently no installation or runnable application instructions
because the Editor has not yet been implemented.

## Project status

The repository currently contains project documentation and repository
hygiene checks only.

The Editor implementation is tracked by
[TOOL019](https://github.com/guillermomolina/protos/issues/1465).
Its remaining prerequisites include:

- [D294](https://github.com/guillermomolina/protos/issues/1462):
  completion of distribution and governance reconciliation.
- [D296](https://github.com/guillermomolina/protos/issues/1487):
  general standalone filesystem publication assurance and its implementation.
- [D297](https://github.com/guillermomolina/protos/issues/1488):
  general cooperative application interruption and its implementation.

The File Manager and Viewer remain proposals, not approved implementation
contracts.

## Contributing

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) and
[AGENTS.md](AGENTS.md) before proposing changes, and discuss substantial
changes before starting implementation.

## License

Protos Tools is licensed under the Adaptive Public License 1.0
(APL-1.0), an OSI-approved open-source license.

The complete repository-specific license, including its selected
adaptive terms, is available in [LICENSE.TXT](LICENSE.TXT).
