# 3. Saving files safely

Saving needs four explicit host options together with the Filesystem root:

```sh
mkdir -p ../../results/local/save
printf 'first line\n' > ../../results/local/save/notes.txt
protos run \
    --cooperative-interrupt \
    --allow-library ncursesw=libncursesw.so.6 \
    --allow-library libc=libc.so.6 \
    --allow-filesystem=../../results/local/save \
    --filesystem-mode=reinforced \
    --assure-filesystem-ordinary-access-profile \
    --allow-entropy \
    Main notes.txt
```

`--assure-filesystem-ordinary-access-profile` is your assertion that the
directory has an ordinary POSIX access profile, no relevant ACL, default ACL,
labels or unknown restrictions, stable access metadata, and that nothing else
disturbs it while the Editor saves. Protos does not check it for you.

## Save

Type something, then File / **Save** → Enter. Expected:
`Saved notes.txt`, and the dirty `* ` caption prefix disappears. From another
shell:

```sh
cat ../../results/local/save/notes.txt
```

shows the new content exactly; every other byte (BOM, line terminators,
tabs, final newline or its absence) is unchanged.

## New files

`Main new.txt` for a file that does not exist starts an empty document named
`new.txt (new file)`. Save creates the file, even if it is empty.

## Save As

File / **Save As...** opens the FileChooser in the document's own
directory with its exact file name in Name, which is initially focused.
Replace the proposed name with `copy.txt` and press Enter.
The document is now associated with `copy.txt`; `notes.txt` is unchanged.

To save in an existing subdirectory, enter its relative name followed
by `/` and press Enter. Location changes to that directory, the listing
is refreshed and Name is focused again. Enter the new filename and
submit it. Up returns to the parent without publishing a file.

Save As never replaces an existing entry. Try Save As onto `notes.txt`:
the chooser stays open, still showing `notes.txt` in Name, the same
directory and listing, with `Not saved: notes.txt exists (observed after
the attempt)`. The document stays associated with `copy.txt` and modified.
Correct the Name (for example `notes-2.txt`) and press Enter to retry
explicitly, or press Escape to cancel. Nothing is retried automatically.
The same applies when the name is already open in another document.
If the Filesystem or Entropy grant is unavailable when you accept, Save As
is cancelled (`Cancelled: required authority unavailable`) and nothing is
published.

When Save As continues a Close, Reload or Quit of an untitled document, the
corrected retry completes that action; cancelling the chooser cancels it,
and changing the document meanwhile cancels the retry.

## Conflicts

Open `notes.txt`, type a character, and from another shell run:

```sh
printf 'changed elsewhere\n' > ../../results/local/save/notes.txt
```

Then Save. The Editor does not overwrite the file. It shows
**File changed on disk** with **Cancel**, **Reload** and **Save As**:

- **Reload** asks Save / Discard / Cancel first, because your changes are
  unsaved; Discard loads `changed elsewhere`.
- **Save As** keeps your text and lets you publish it under a new name.
- **Cancel** (or Escape) returns to editing; nothing is changed.

The conflict is what the Editor observed after the failed attempt; it does
not claim to know exactly why that attempt failed. Nothing is retried
automatically.

## Open, Close, Reload and Quit

File / Open... opens another relative path in the same root; the existing
document remains open even if modified. Opening the same exact path activates
its existing document. A failed Open leaves the collection unchanged.
Save As cannot use another open exact path. Reload affects only the targeted
document and asks before discarding unsaved changes. Close removes only its
target, after the corresponding confirmation if dirty.

Quit first collects all dirty-document choices. If any choice is Cancel,
nothing is discarded and no approved save has yet begun. During the subsequent
save phase, independent successful publications remain committed even if a
later operation fails or is cancelled. Documents remain open on such failure;
no automatic rollback or retry occurs.

## Negative cases

- Without `--allow-entropy`: Save and Save As are disabled and cannot activate.
- With `--filesystem-mode=portable`, or reinforced without the assurance:
  Save reports `Not saved: input/output failure`; the file and directory
  are unchanged.
  Portable saving is not supported.
- A file outside the authorized directory cannot be named at all: absolute
  paths and `..` are rejected.

## Cleanup failures

If a staging entry could not be removed, the message line shows
`! N publication cleanup failure(s) pending`. The Editor never deletes the
entry itself and keeps every such failure, even after later successful saves
or another document. When you quit, or press Ctrl+C, each one is printed on
standard error with whether its file was published and where the staging
entry may remain, and the run fails (status 1), so none goes unnoticed.
