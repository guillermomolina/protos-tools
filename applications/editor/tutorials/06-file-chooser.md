# 6. File selection and directory navigation

Prepare an independent authorized directory from the repository root:

    mkdir -p results/local/chooser-example/examples
    cp applications/editor/examples/hello.protos results/local/chooser-example/
    cp applications/editor/examples/unicode.protos results/local/chooser-example/examples/
    cp applications/editor/examples/file-chooser.protos results/local/chooser-example/examples/
    bin/pedit results/local/chooser-example/hello.protos

Choose File / Open... or F3 with desktop keys.
The chooser opens in the directory of the active document (here the
granted root), with an empty Name, which receives initial focus. Because
`bin/pedit` supplies its physical root as `--location-root`, Location shows
the absolute path of the directory. That text is display only; it grants no
access beyond the launcher's single Filesystem root.

Enter `examples/` to navigate into the directory.
Enter `unicode.protos` to open the nested file.

Alternatively, use Tab to focus Files, Down to choose an eligible
entry, and Enter to activate it. With desktop keys, Home and End
select the first and last eligible entries.

With mouse input, click an eligible entry to select it and use
Open to activate it, or double-click it within 400 ms. Double-click
activation needs the host `--allow-timing` grant, which `bin/pedit`
supplies; without it two clicks are two selections. The interval is fixed;
on a slow terminal a double click may be seen as two single clicks.
Up returns to the parent within the granted root.

Open `examples/unicode.protos` and choose File / Save As...: the chooser
starts in `examples` with `unicode.protos` in Name. Replace the Name with a
new name, such as `café界.protos`, to publish an exclusive copy.

An existing destination must remain unchanged: Save As onto
`file-chooser.protos` keeps the chooser open with a diagnostic and the same
Name, so you can correct it and retry, or cancel.
Invalid paths and symbolic links cannot bypass filesystem authority.
A failed directory navigation retains the previous admitted location.

Resize the terminal with the chooser open and then restore its size.
Cancel or Escape dismisses the chooser without modifying the document.

Run directly with `protos run ... Main` and no `--location-root`, Location
shows `. (absolute unavailable)` for the authorized root and, for example,
`examples (absolute unavailable)` inside it: the relative directory is
known, the absolute one is not, and `/` is never used as an invented root.
When a name cannot be shown honestly as an absolute Linux path, the
absolute location is likewise reported as unavailable rather than
truncated.
