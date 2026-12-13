# 1. Getting started

This tutorial starts the Editor, shows its help and leaves it again.

## Prerequisites

- A Native Protos distribution built from revision
  `4895fea9d5c79114f4c595ff836b1f9db797d7d3` or a later compatible one,
  with `protos` on your `PATH`.
- A real terminal (not a pipe), and the system libraries
  `libncursesw.so.6` and `libc.so.6`.

All commands run from `applications/editor`.

## Help

```sh
protos run Main --help
```

Expected: the usage text, exit status 0. Help needs no grant at all.

## A first session in memory

```sh
protos run \
    --cooperative-interrupt \
    --allow-library ncursesw=libncursesw.so.6 \
    --allow-library libc=libc.so.6 \
    Main
```

Expected: a header reading `ProtosEdit  (unnamed)`, an empty document
with line number 1 and the editor's own `Ln 1 Col 1` indicator, a message
line `Ready` and a status line `Esc Commands | Clean | Mark off`.

Type `hello`. The header gains `[Modified]` and the status line shows
`MODIFIED`.

Leave: press **Escape**, then **Up** (the menu wraps to **Quit**), then
**Enter**. Because the document is modified, a confirmation appears. The terminal is restored and the exit status is 0.

Without Filesystem and Entropy grants, Save is shown as `(unavailable)`
(rows marked `-` at the start) in the menu, and the confirmation offers only
**Cancel** (focused) and **Discard**: press Tab and Enter to discard.

## Negative cases

```sh
protos run Main --bogus
```

prints `pedit: unknown option: --bogus` on standard error and exits
with status 1. Nothing is drawn.

```sh
protos run --allow-library ncursesw=libncursesw.so.6 \
    --allow-library libc=libc.so.6 Main notes.txt
```

exits with status 1: `opening a file requires a host --allow-filesystem grant`.

```sh
protos run Main --allow-entropy
```

exits with status 1: after `Main`, host options are ordinary Editor arguments
and grant nothing.

```sh
protos run Main
```

without library grants fails with status 1 when the terminal is acquired; no
terminal state is changed.
