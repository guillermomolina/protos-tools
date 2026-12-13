# 2. Editing and navigation

Start the Editor on the Unicode example in memory. Copy it first into an
authorized directory, for example `../../results/local/edit`:

```sh
mkdir -p ../../results/local/edit
cp examples/unicode.protos ../../results/local/edit/
protos run \
    --cooperative-interrupt \
    --allow-library ncursesw=libncursesw.so.6 \
    --allow-library libc=libc.so.6 \
    --allow-filesystem=../../results/local/edit \
    Main unicode.protos
```

## Moving

Arrows, **Home**, **End**, **Page Up** and **Page Down** move the caret one
grapheme at a time: `é` written as `e` + U+0301, `日` and `😀` are each one
step. Long lines scroll horizontally; line numbers appear when they fit.

## Selecting with the mark

Escape → **Set mark** → Enter. The status line shows `MARK ON`. Move with the
arrows: the selection grows from where the mark was set. Escape → **Clear
mark** collapses the selection to the caret.

## Copy, Cut, Paste

With a selection, Escape → **Copy** keeps the exact selected text in the
internal clipboard; **Cut** also removes it, as one undoable edit. Move and
Escape → **Paste**: the text replaces the selection in one edit. One Undo
removes the whole paste.

Typing, Enter, Tab, Paste or Replace that would make the document larger
than 1 MiB is refused before any change with `Not changed: the document would
exceed its 1 MiB limit`; nothing is truncated or partially inserted and you
keep editing. Delete something (or select it) to make room.

## Find and Replace

Escape → **Find...**, type `caf`, Enter. The next match after the selection
is selected. **Find next** continues and wraps once to the start. Search is
literal and case-sensitive: `Caf` does not match `caf`, and `.` is just a
dot.

A match must start and end on grapheme boundaries: searching `e` does not
match the `e` of the combining sequence `e` + U+0301.

If nothing matches, `Not found: the selection is unchanged` appears and the
selection stays where it was.

Escape → **Replace...** asks for the text to find, selects the next match and
then asks for the replacement. Enter replaces only that match, as one
undoable edit; an empty replacement deletes it. There is no Replace All.

## Go to line

Escape → **Go to line...**, type `3`, Enter. The caret moves to the start of
line 3. LF, CR and CRLF each end a line (CRLF counts once), and the empty line
after a final line terminator exists. Leading zeros are fine (`007`).
`0`, `-1`, `1.5`, `+2`, spaces and numbers beyond the last line are rejected
with a message and the caret stays.

## Undo and Redo

Escape → **Undo** and **Redo** step through the model's history (128 entries).
Undoing back to the saved text makes the document clean: `[Modified]`
disappears.

## Prompts

Prompts are single-line Unicode editors with their own history: Enter
confirms, Escape cancels without changing the document. Typing in a prompt
or menu never edits the document.
