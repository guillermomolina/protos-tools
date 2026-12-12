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
| Editor | Standalone terminal source and text editor | Planned; application distribution design pending |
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
- Application-specific packaging, distribution and installation remain pending
  design decisions.

The intended future layout places each application under its own directory,
such as `applications/editor/`. These directories will be created only when
they contain real implementation content.

## Development

All application functionality is implemented in Protos, using only documented
public Protos contracts. Repository-local rules for contributors and coding
agents are defined in [AGENTS.md](AGENTS.md).

There are currently no build, installation or launch instructions, because no
application has been implemented and the application distribution design is
still open.

## Project status

The repository is in its initial setup phase. It currently contains project
documentation and repository hygiene checks only. Application implementation
will begin once the relevant design decisions are approved.

## Contributing

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) and
[AGENTS.md](AGENTS.md) before proposing changes, and discuss substantial
changes before starting implementation.

## License

Protos Tools is licensed under the Adaptive Public License 1.0
(APL-1.0), an OSI-approved open-source license.

The complete repository-specific license, including its selected
adaptive terms, is available in [LICENSE.TXT](LICENSE.TXT).
