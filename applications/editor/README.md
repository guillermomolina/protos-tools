# ProtosEdit

A standalone terminal text and source editor written entirely in Protos.

> **Status:** Version 0.1.0 — Native validated.

## What it is

The Editor edits one UTF-8 document of up to 1 MiB in the terminal. It shows
line numbers, syntax highlighting, the selection and the caret through the
public Protos editor presentation, and adds a header, a status line, an
Escape command menu, prompts and confirmations.

It is an ordinary Protos package. It is started with `protos run Main` from
this directory and uses only documented public Protos contracts:

| Contract | Used for |
| --- | --- |
| `std:ui/editor` | Text, grapheme selection, undo/redo, the 1 MiB limit |
| `std:ui/terminal` (`editorOn`, `presentationOn`) | Document view, confirmations |
| `std:ui` (`Panel`, `Column`, `Row`, `Label`, `Button`) | Confirmation widgets |
| `std:terminal/screen` | The one terminal Screen the application owns |
| `std:text/graphemes` | Grapheme boundaries for Find and display clipping |
| `std:io/files`, `std:io/paths` | Metadata, bounded reads, safe publication |
| `std:clipboard` | Optional Wayland System Copy/Paste |
| `Encoding.UTF8` | Strict UTF-8 decoding and encoding |

There is no application Java or native code, no installer and no private
runtime path. The repository provides the ordinary shell entry point
`bin/pedit`. The package contains:

```text
package.toml        manifest (id protosedit)
protos.lock         lockfile matching the manifest
LICENSE.TXT         Adaptive Public License 1.0
Main/               entry module: bootstrap authority and arguments
Application/        the Editor's own modules
tests.toml, tests/  Protos tests for the Test Tool
acceptance/         real-PTY acceptance harness (external, Python)
tutorials/          four tutorials
examples/           files to edit
```

## Compatible runtime

The initial compatible Protos revision is
`4895fea9d5c79114f4c595ff836b1f9db797d7d3` of
[guillermomolina/protos](https://github.com/guillermomolina/protos), on the
`0.4.287-SNAPSHOT` development line. It is the first revision that provides
cooperative interruption (`--cooperative-interrupt`).

Use a Protos distribution built from exactly that revision, or a later
distribution verified to be compatible. A distribution that only reports the
version `0.4.287-SNAPSHOT` is not necessarily built from that revision and
may lack required capabilities. The `language = "0.1"` compatibility
declared in `package.toml` selects the language level only; it does not
certify runtime capabilities.

## Installation

There is no installer. Obtain this source tree (for example by cloning
[guillermomolina/protos-tools](https://github.com/guillermomolina/protos-tools))
and use `bin/pedit` from the repository root. The default Native
runtime is `$HOME/.local/bin/protos`; override it with PROTOS.

## Running

From the repository root:

    bin/pedit
    bin/pedit README.md
    bin/pedit --help

For use from any directory, add the repository's bin directory to PATH.

The script grants access to the requested document's parent directory,
or the current directory when no document is supplied. It requests
reinforced Filesystem access, Entropy and the required terminal libraries.

The launcher asserts the ordinary-access profile on behalf of its
operator. Use it only when the conditions described under Safe saving
are satisfied.

When WAYLAND_DISPLAY is set, the host script supplies the session socket
and seat0 explicitly. The application itself does not discover clipboard
authority from the environment.

### Direct execution

Every command below runs from `applications/editor`. Host options precede
`Main`; Editor arguments follow it.

Help needs no grant:

```sh
protos run Main --help
```

In-memory editing (Native):

```sh
protos run \
    --cooperative-interrupt \
    --allow-library ncursesw=libncursesw.so.6 \
    --allow-library libc=libc.so.6 \
    Main
```

Editing with saving (Native):

```sh
protos run \
    --cooperative-interrupt \
    --allow-library ncursesw=libncursesw.so.6 \
    --allow-library libc=libc.so.6 \
    --allow-filesystem=/path/to/authorized-directory \
    --filesystem-mode=reinforced \
    --assure-filesystem-ordinary-access-profile \
    --allow-entropy \
    Main example.protos
```

`example.protos` is relative to the authorized directory, not to the
current directory.

Optional clipboard: add these arguments after `Main`:

```text
--clipboard-socket=/path/to/wayland-socket
--clipboard-seat=seat0
```

The `libc` library grant alone does not select a clipboard; System Copy and
System Paste exist only when both arguments are given and the Clipboard
opens. If it was requested and cannot be opened, the Editor stops with an
error (after restoring the terminal); it never continues silently without it.

### Arguments

```text
Main [--clipboard-socket=<path> --clipboard-seat=<name>] [--] [relative-file]
Main --help
```

- At most one file, a nonempty portable relative path: no absolute path,
  `.` or `..` component, backslash, colon (drive or UNC syntax) or empty
  component. It is never trimmed or normalized.
- `--` ends the options.
- Unknown and repeated options are rejected. Socket and seat go together;
  the socket is 1 to 107 UTF-8 octets without NUL; the seat is nonempty.
- Invalid arguments print a diagnostic on standard error and the run fails
  ordinarily (status 1) before any terminal is acquired.
- Host options written after `Main` (for example `--allow-entropy`) are
  ordinary Editor arguments: they grant nothing and are rejected as unknown.

## Commands

Press **Escape** to open the command menu; **Up**/**Down** (or **Tab**),
**Page Up**/**Page Down**, **Home**/**End** select; **Enter** runs; Escape
closes the menu. Unavailable commands are listed with `(unavailable)` and do
nothing.

| Command | Effect |
| --- | --- |
| New | Replace the document with an empty untitled one |
| Open... | Open a relative path inside the authorized directory |
| Save | Publish the document to its file (Save As if untitled) |
| Save As... | Publish to a new file that must not exist |
| Reload | Re-read the file, discarding unsaved changes |
| Find... / Find next | Literal, case-sensitive search, wrapping once |
| Replace... | Find, then replace that one selected match |
| Go to line... | Move to the start of a 1-based line |
| Set mark / Clear mark | Extend the selection with the navigation keys |
| Copy / Cut / Paste | Internal clipboard (no authority needed) |
| Undo / Redo | One model edit at a time |
| System Copy / System Paste | Wayland clipboard, only when opened |
| Quit | Leave the Editor |

New, Open, Reload and Quit on a document with unsaved changes ask
**Save / Discard / Cancel**. Escape cancels; it never discards. Saving an
untitled document continues with the Save As prompt; if the save fails the
command is cancelled and the document is kept. Without Filesystem and
Entropy grants the question offers only **Cancel** (focused first) and
**Discard**.

Menus, prompts and confirmations act only while the terminal keeps the
geometry they were drawn for. If the terminal becomes too small, nothing is
answerable (a confirmation is never answered while invisible) and the
Editor asks you to enlarge it; restoring the size restores the interaction.

Prompts are single-line Unicode editors: Enter confirms, Escape cancels.

The status line shows `Esc Commands`, the document state (`Clean` for an
untitled unmodified document, `New` for a named file not yet created,
`Saved` when the text matches the file, `MODIFIED` otherwise) and `Mark off`
or `MARK ON`. The header shows `[Modified]` too, so the state never depends
on color alone. The line and column (`Ln 1 Col 1`) are shown by the public
editor presentation itself. A document is modified
exactly when its text differs from the last saved text: undoing back to it
makes the document clean again.

## Authority

All authority comes from explicit host options before `Main`:

| Need | Host option |
| --- | --- |
| Terminal | `--allow-library ncursesw=libncursesw.so.6` and `--allow-library libc=libc.so.6` |
| Reading files | `--allow-filesystem=<dir>` |
| Saving files | `--allow-filesystem=<dir> --filesystem-mode=reinforced --assure-filesystem-ordinary-access-profile --allow-entropy` |
| Clipboard | `libc` grant plus the two `--clipboard-*` Editor arguments |
| Ctrl+C | `--cooperative-interrupt` |

An initial file requires a Filesystem grant. Grants the Editor does not use
are harmless. Without Filesystem and Entropy, Save and Save As are shown as
unavailable; the Editor still works in memory.

## Limits

- One document of at most 1,048,576 UTF-8 octets. Larger files are not
  opened. Typing, Enter, Tab, Paste and Replace that would exceed the limit
  are refused before any change with `Not changed: the document would exceed
  its 1 MiB limit`; the document, selection, history and session are kept,
  and nothing is truncated. Replacing a selection frees room for new text.
- Undo history of 128 entries and 4 MiB, kept by the editor model.
- Only regular files are opened; directories, links and other entries are
  refused. Invalid UTF-8 is refused.
- Every byte is kept exactly: byte order marks (including several U+FEFF in
  a row), CR, LF, CRLF, tabs and the presence or absence of a final line
  terminator. Text is never normalized.
- No multiple documents, regex, Replace All, autosave, sessions, plugins or
  mouse dragging.

## Safe saving

Saving uses `Files.publishBytes` once per Save, which writes a private
staging file, verifies and syncs it and then publishes it in place of the
destination:

- **Save** of an opened file succeeds only if the file still holds exactly
  the bytes that were opened (or last saved). If the attempt fails and the
  file is then observed to differ, nothing has been overwritten and the
  Editor offers **Cancel**, **Reload** or **Save As**. That observation is
  made after the failed attempt, describes only that attempt and is not an
  atomic statement about its cause; if it cannot be made, the original
  failure is reported. Errors are described only by their category
  (input/output failure, I/O argument rejected, capacity exhausted, invalid
  encoding, operation cancelled).
- **Save As** and the first Save of a new file create a new entry only; an
  existing entry of any kind is never replaced.
- The document becomes clean only when publication is reported; nothing is
  retried automatically.
- If cleanup of a staging entry fails, the Editor keeps the exact error and
  the staging path and reports whether the file was published. It never
  deletes the staging entry itself. Every such failure is kept (a later
  successful save, New, Open or Reload does not clear them), a warning stays
  on screen, and on exit all of them are printed on standard error. The run
  then fails with the first one, also after Ctrl+C: a retained cleanup
  failure is never reported as a plain interruption (130).

This is not a compare-and-swap operation, does not exclude every concurrent
writer and does not promise that the new name survives power loss.

The initial safe saving support uses the authorized reinforced Linux
provider. Portable mode, or reinforced mode without assurance, rejects
saving; portable saving is not supported.

`--assure-filesystem-ordinary-access-profile` is the **host's assertion**
about the authorized directory. Protos does not detect or certify it. Give
it only when the directory has an ordinary POSIX access profile, no relevant
ACL, default ACL, security labels or unknown restrictions, stable access
metadata, and when no other writer disturbs the staging entry or the parent
directory binding while the Editor saves.

## Clipboard

The internal clipboard (Copy, Cut, Paste) needs no authority. System Copy
and System Paste use a Wayland compositor's CLIPBOARD selection through the
socket and seat you name; nothing is detected from the environment. System
Paste distinguishes "no selection" from an empty selection, and a clipboard
error is reported, never replaced by the internal clipboard. The Clipboard is
served between terminal polls; it is not served while a save is in progress.

## Interruption

With `--cooperative-interrupt`, Ctrl+C (or SIGINT) cancels the Editor while
it waits for input: the terminal is restored, unsaved changes are
abandoned (Ctrl+C is not Quit and never saves) and the launcher exits with
status 130, unless a retained publication cleanup failure exists, which
prevails (status 1). A save already in progress is observed to its end. Forced
termination (for example SIGKILL) cannot restore the terminal.

## Validation

Validation is exclusively Native. From the repository root:

```sh
make setup
make test
make test-observer
make acceptance
```

For complete integrated Native validation, including Wayland:

```sh
make check-all WAYLAND_SOCKET=/path/to/test-socket WAYLAND_SEAT=seat0
```

The default launcher is `$HOME/.local/bin/protos` (an installed Native
Protos distribution). Override it with `PROTOS=/absolute/path/to/native/protos`.
Results stay under `results/local/validation/`. A Wayland compositor supporting ext_data_control_manager_v1
is required for complete acceptance. An existing desktop session
may be used with the user's consent; the test changes its clipboard. The Makefile does not install Protos
or certify the supplied launcher's runtime type. `make acceptance ONLY=09-save-as`
selects a focal scenario; `make check-all` always selects all scenarios.

The maintainer observed 136/136 Native Protos tests on Protos
0.4.287-SNAPSHOT at `a5e9e157f73d519949a0bbfe4d4f9139e90ce033`,
38/38 libvterm observer tests, six successful historical replays and six
successful live corrective focal scenarios. The subsequent full Native PTY
run recorded 31 PASS, one FAIL (33, expected `Ra`, observed `QRa`), and one
NOT RUN (26, no dedicated Wayland compositor). Scenario 33 also failed through
the Native-only Makefile. It sent Q and immediately restored geometry without
acknowledging dispatch of the ignored event. Diagnostic holds of 0.25, 1 and
2 seconds after Q all passed, but fixed holds cannot deterministically
acknowledge event dispatch while unfit.

Live scenario 33 now verifies the 1x3 clipped refusal, restored editor,
subsequent R insertion, Save and exact `Ra` bytes. Scenario 32 verifies the
1x80 refusal, restored confirmation, explicit cancellation and subsequent
Quit/Discard with original bytes retained. Both keep normal exit and terminal
restoration assertions; neither claims consumption of ignored input.
Two new deterministic Presentation tests dispatch Q or Enter while fixture
geometry remains unfit, then verify recovery. They check document text,
selection, revision, dirty state, Undo and absence of publication as
appropriate. The Protos inventory is now 138 tests, retaining the existing
136; observer tests remain 38 and PTY scenarios remain 33.

The corrected scenarios and additional tests were subsequently validated.

See [acceptance/README.md](acceptance/README.md) for the scenarios.
The external uv environment uses only Python standard-library modules plus
separately provisioned system libvterm 0.3.x (`libvterm.so.0` on Linux).
The comment-only requirements file removes the former Python dependencies
when synchronized. The shared library does not belong in the Editor
distribution. Missing/incompatible libraries make selected interactive
scenarios NOT RUN while plain CLI scenarios remain usable. The library
identifier is recorded in acceptance evidence.
The observer reconstructs known terminal output and
does not claim full xterm emulation. Visible row transitions, raw PTY bytes,
filesystem effects, exit status and termios restoration remain separate
evidence. Incremental logs include `progress.log`, `screen.txt` and
`failure-screen.txt`. Focal runs require at least one selection and all
selected scenarios to pass; exclusions are `SKIPPED`, missing prerequisites
are `NOT RUN` and fail selected runs. Use only uv, without global pip,
system-wide Python installation, sudo or manual virtual environment activation.
The acceptance guide also documents historical replay with
`replay_terminal_evidence.py --evidence`. It consumes existing raw logs,
including recorded resize boundaries, without launching Protos; a successful
replay does not constitute a successful live acceptance scenario.

## License

Adaptive Public License 1.0; see [LICENSE.TXT](LICENSE.TXT).

## Final release validation

Final integrated Native validation completed on 2026-12-13:

- Protos test suite: PASS (138-test inventory).
- libvterm observer: 38/38 PASS.
- Live Native PTY acceptance: 33/33 PASS.
- KDE Plasma Wayland clipboard: PASS.
- No failed, skipped or unexecuted acceptance scenarios.
- `PROTOS_TOOLS_CHECK_ALL=PASS`.

Validated using Protos Native 0.4.287-SNAPSHOT, product revision
`a5e9e157f73d519949a0bbfe4d4f9139e90ce033`.

The final PTY evidence is recorded locally under
`results/local/validation/editor-pty-native-20261213-131831`.

The initial release remains a single-document terminal editor.
Permanent menus, mouse interaction, window management, scrollbars
and performance improvements are outside this release's scope.
No performance benchmark or full terminal compatibility is claimed.
