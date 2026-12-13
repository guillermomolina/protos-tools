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

Type something, then Escape → **Save** → Enter. Expected:
`Saved notes.txt`, and the `[Modified]` marker disappears. From another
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

Escape → **Save As...**, replace the proposed name with `copy.txt`, Enter.
The document is now associated with `copy.txt`; `notes.txt` is unchanged.

Save As never replaces an existing entry. Try Save As onto `notes.txt`:
`Not saved: notes.txt exists (observed after the attempt)`, and the document
stays associated with `copy.txt` and modified.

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

## Open and Reload

Escape → **Open...** opens another relative path. If the current document
is modified you are asked first. If opening fails (missing permission, a
directory, a link, invalid UTF-8, a file over 1 MiB), the current document
stays exactly as it was. **Reload** rereads the associated file.

## Negative cases

- Without `--allow-entropy`: Save and Save As are `(unavailable)`.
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
