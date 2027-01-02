# punchlist

Offline TUI for Google Tasks.

## The first run

With no store file, `punch` writes a small demo store and opens the view on it: its task lists
(`Start here`, `Arrange`, `Full task`, `Empty`) are a tour, and their tasks are its steps, each
naming a key of the view and what it does. Press `l` to step into the first one. The demo is
saved like any store, so the next run shows it again and the order you give it holds. A store
file that exists is never given the demo, an empty one included. `punch pull` replaces the demo
by the task lists of your account; `punch login` and `punch logout` never write it.

## The view

The view is one frame around three columns, the task lists, the tasks of the selected task list
and the detail of the selected task, side by side in the widths 1 : 2 : 2 and divided by vertical
lines; the columns carry no heading. The top edge of the frame shows the title of the selected task
list and the bottom edge the title of the selected task, each whole where the edge is wide enough
and cut with `…` where it is not; a task list with no task to show leaves the bottom edge with no
title.
A title longer than its column is one row cut with `…`, its mark, indent and done mark counted in
the width, and is never wrapped; the detail shows the title of the task whole, wrapped. The
selected row of the column with the focus is drawn in reverse; in the other columns the selected
row keeps its `>` mark. The detail shows the title, the notes, the due date as a day, the status
and the links of the task; `Notes:` and `Due:` stand there with nothing after them for a task that
has none, so that each can be given. With the focus on the detail, `j` and `k` move between its
three fields, the title, the notes and the due date, and stop at the first and the last; the first
row of the selected field is drawn in reverse, and the title is selected again when the detail
shows another task. The status and the links are not selected: `x` marks a task done. A column
with more rows than the terminal leaves it shows a window over them, which moves only when the
selected row would leave it, as in vim, so the selected row of each column stays in sight with
`j`, `k`, `J` and `K`; another task list shows its tasks from the top, and a terminal made smaller
brings the selected row back into the window. No mark shows the rows above or below the window.
The detail breaks a line longer than its column into rows at the spaces, a row of the notes kept
under its field, and its window counts those rows, so the selected field stays in sight too; notes
longer than the terminal show the part the window holds, and the scroll keys of the detail, read
under Reading a long detail, bring the rest into view. A completed task is shown, marked `[x]`,
below the open tasks, in the column of the tasks, in the detail and on the bottom edge, and so is a
completed task that Google marks hidden, which it does for the tasks completed in its own clients;
with the setting `show_completed` at `false` no completed task is shown. An open task that Google
marks hidden is never shown, and no key shows it. The subtasks of a task that is not shown stand
together at the top level, not indented, at the place that task would take among the open tasks by
its position, in their own order, and `J` and `K` move one of them among them alone. A task list
whose tasks are all not shown reads as one with no task: its column is empty, and `l` and `Enter`
put the focus on it, where `o` adds the first task. The store keeps every task not shown as it was,
`punch pull` included. The line that says which sync is set up stays under the frame, and says how
many conflicts wait after a pull that met some; see the conflicts in the view below. When a
change cannot be saved, that line says instead that the change was not saved and that the store is
as it was, and then the cause the system gives; the two facts stand first, so at 80 columns the cut
takes from the cause alone. `h`, `l`, `Enter`, `J`, `K` and `q` act as before, and so do `j` and
`k` in the other two columns.

## The order of the task lists

In the view, with the focus on the task lists, `J` moves the selected task list one place down and
`K` one place up; it stays selected with its tasks, and the order is saved to the store at once,
so it holds after `q` and a new run. Google gives a task list no position, so the order is kept
on this machine alone and no sync pushes it. `punch pull` keeps the places of the task lists the
store holds, puts one new at Google last and drops one deleted there.

## Adding and deleting a task list

With the focus on the task lists, `o` adds a task list below the selected one and `O` above it. A
row opens at the bottom of the screen, under the line that says which sync is set up, and takes the
title as the row of a task does: while it is open the keys of the view type their letters and move
nothing, `Enter` saves the task list at once and closes the row, and `Esc`, or `Enter` on a title
that is empty or only spaces, closes it and adds nothing and saves nothing. The spaces around the
title are dropped and the row takes no more than the 1024 characters of a title. The new task list
is selected, holds no task and has no detail; the focus stays on the task lists. In a store with no
task list `o` and `O` add the first one. With the focus on the tasks, `o` and `O` still add a task.

`dd`, with the focus on the task lists, deletes the selected task list. One with no task is deleted
at once. One that holds tasks, the tasks not shown too, the completed ones while `show_completed`
is `false` included, asks first on the row at the bottom, `Delete this task list with its 3 tasks?
y deletes, any other key keeps`, once: `y` deletes the task list with its tasks, and any other
key, `Esc` and `d` included, keeps it and does nothing else. The first
`d` shows nothing, as when a task is deleted. The selection goes to the task list that took the
row of the deleted one, or to the last one; the last task list can be deleted, which leaves the
view with no task list, no task and no detail, its edges bare, where `o` and `O` add one and `j`,
`k`, `l`, `x`, `i` and `dd` do nothing. Each change is saved to the store at once, so it holds
after `q` and a new run, and `u` takes it back, a task list deleted with all its tasks. If the
store cannot be saved, the line under the columns says that the change could not be saved and the
task lists stay as they were. A task list made here has no id of Google's until `punch push` makes
it at Google, and `punch push` deletes at Google a task list deleted here; see the push below.

## The order of the tasks

The column draws the open tasks first, in the order of their positions, and the completed ones
below them, in theirs; so it does among the subtasks of one task, and a completed task stands below
with all its subtasks, the open ones among them first. This is only what the view shows: no
position is written for it, so the order at Google is not changed by it.

With the focus on the tasks, `J` moves the selected task one place down and `K` one place up among
the tasks of its own group, open or completed, under the same parent that are shown: the top-level
tasks of the task list, or the subtasks of one task. A task not shown, or a task of the other group,
in the way is passed in the same press: the moved task exchanges its position with the next task of
its group, and the others keep their own. Its subtasks move with it, it stays selected, and the
order is saved to the store at once, so it holds after `q` and a new run. On the last open task `J`
changes nothing, nor `K` on the first completed task, and nothing is saved then; the same holds for
the first and the last task of a group under a parent. A task never leaves its group, its parent or
its task list by them; `>` and `<` change the parent. A move exchanges the positions of the two
tasks, which is how the column orders each group. `punch pull` keeps a task moved here, and the
task it exchanged its position with, until a push sends the move, while Google changes neither;
`punch pull --force` takes the tasks as Google gives them and so puts them back in the order of
Google. With the focus on the detail `J` and `K` do nothing.

## Subtasks

With the focus on the tasks, `>` makes the selected task the last subtask of the top-level task
above it, and `<` makes a subtask a top-level task again, placed right below its former parent. The
task stays selected, the detail shows it, and the change is saved to the store at once, so it holds
after `q` and a new run. One level of subtasks is kept, as Google keeps it, so `>` changes nothing
on the first task of a task list, which has none above it, on a task that has subtasks, the tasks
not shown too, the completed ones while `show_completed` is `false` included, and on a subtask, and
`<` changes nothing on a top-level task; nothing is saved then. The task above is the top-level
task drawn just before it, so a subtask drawn between them is passed, and a task not shown is never
it, and for the first completed task it is the last open one: the task goes under the task shown
before it. A subtask whose parent is not shown stands with the other subtasks of that parent, at
its place, and keeps its parent in the store, so `>` and `<` both leave it as it is. `J` and `K`
keep a subtask under its parent as before. With the focus on the task lists or on the detail, and
while the row at the bottom is open, where `>` and `<` type their characters, the keys do nothing;
a `>` or `<` after a first `d` is the key that ends it. `punch push` sends the change, and `punch
pull` keeps it until then, while Google neither changes that task nor deletes its new parent;
`punch pull --force` takes the tasks as Google gives them. If the store cannot be saved, the line
under the columns says that the change could not be saved and the tasks stay as they were.

## Done and open

With the focus on the tasks, `x` marks the selected task done when it is open, and open again when
it is done. The row reads `[x]` or `[ ]` at once and the task moves at once: one marked done goes
down among the completed ones, by its position, and one opened again goes back among the open ones
at the place its position gives. Only the status is saved, so no position and no parent in the store
changes, and the change is saved to the store at once, so it holds after `q` and a new run. After
`x` the selection stays on the row, so the task that takes the row is selected and the detail shows
it; with the setting `after_done` at `follow` the selection goes with the task instead, and the
detail keeps showing it. With `show_completed` at `false` a task marked done leaves the column, so
the task that takes its row is selected, or the last one when it stood on the last row, whatever
`after_done` says, and `u` brings it back; the store keeps it, completed. A completed task that
Google marks hidden is opened by `x` like any other and stays shown: it is no longer marked hidden
in the store, as at Google once a task is open again. A task made open again keeps the completed
time it had, so marked done again it gets that time back; one marked done here holds none, since
the time is not read on this machine, until `punch push` sends it and takes the time Google sets.
The subtasks and the parent of the task keep their status. With
the focus on the task lists or on the detail, and on a task list that shows no task, `x` does
nothing and saves nothing. `punch push` sends the status of a task; until it is sent `punch pull`
keeps it, and `punch pull --force` puts the status back as Google has it. If the store cannot be
saved, the line under the columns says that the change could not be saved and the task stays as it
was.

## Adding a task

With the focus on the tasks, `o` adds a task below the selected one and `O` above it, under the same
parent: below a task with subtasks it stands after the last of them, and beside a subtask it is
another subtask of the same task. A row opens at the bottom of the screen, under the line that says
which sync is set up, and takes the title. While it is open the keys of the view, `j`, `k`, `h`,
`l`, `x`, `q`, `J`, `K`, `o` and `O`, type their letters and move nothing. `Enter` saves the task at
once and closes the row; the task is open, selected, and holds after `q` and a new run. `Esc` closes
the row and adds nothing, and so does `Enter` on a title that is empty or only spaces, which saves
nothing. The spaces around the title are dropped, and the row takes no more than the 1024 characters
of a title at Google: a letter typed past them is not taken, and a paste that does not fit is
cut to the room left at the cursor, so the text up to the limit stays. A task
list that shows no task takes its first task the same way, after `l` puts the focus on its empty
column. With the focus on the detail `o` and `O` do nothing, and with the focus on the task lists
they add a task list. The position of the new task sorts it just next to the selected one, and no
other task changes its position; the new task is open, so beside a completed task it stands among
the open ones, at the place its position gives, and is selected there. A task added has no notes and
no due date, and `punch push` makes it at Google. If the store cannot be saved, the line under the
columns says that the change could not be saved and no task is added.

## Editing a title

With the focus on the tasks, `i` opens the row at the bottom, under the line that says which sync
is set up, holding the title of the selected task with the cursor at its end; with the focus on the
task lists it holds the title of the selected task list. While it is open the keys of the view,
`j`, `k`, `h`, `l`, `x`, `q`, `J`, `K`, `o`, `O` and `i`, type their letters and move nothing.
`Enter` saves the new title at once and closes the row; the title shows wherever the view shows it,
the detail and the edges of the frame included, and holds after `q` and a new run. `Esc` closes the
row and changes nothing, and so do `Enter` on a title that is empty or only spaces and `Enter` on
the title as it was, which save nothing. The spaces around the title are dropped, and the row takes
no more than the 1024 characters of a title at Google. With the focus on the detail and its title
selected, `i` and `Enter` open the same row for the title of the task the detail shows. On a task
list that shows no task and in a store with no task list `i` does nothing. `punch push` sends the
title of a task and the title of a task list; until a title is sent `punch pull` keeps it, and
`punch pull --force` puts the title back as Google has it. If the store cannot be saved, the line
under the columns says that the change could not be saved and the title stays as it was.

## Editing the detail

With the focus on the detail, `j` and `k` move between its fields, the title, the notes and the due
date, and `i` or `Enter` edits the selected one; `l` there does nothing, and elsewhere `Enter` moves
the focus right as before. The title is edited on the row at the bottom, as with `i` on the tasks.
The due date is edited on the same row, which holds the day as `2027-01-15`: `Enter` saves the day
typed, kept as Google keeps a due date, at midnight UTC, and the row emptied takes the date away.
The spaces around the day are dropped. A text that is no day of the calendar, `2027-02-30` or
`tomorrow`, is refused in one line under the columns, the row closes and nothing is saved; `Esc`
closes the row and changes nothing, and so does the day as it was. A due date has no time of day.

The notes open in the editor that the variable `EDITOR` names, a program with its arguments as the
shell splits them, such as `EDITOR="code --wait"`; the view gives the terminal to the editor and is
drawn again when it ends. What the editor saves becomes the notes, saved at once, with the one
newline that ends the file dropped; notes saved as they were save nothing, and the notes take no
more than the 8192 characters of the notes at Google. The notes go through a file only the user can
read, removed once the editor ends, and are never written to the log. With `EDITOR` not set or
empty, an editor that cannot be started, or one that ends with an error, the notes stay as they
were and one line under the columns says why; `VISUAL` is not read. A task with no notes or no due
date shows `Notes:` and `Due:` with nothing after them, so both can be given. Each change holds
after `q` and a new run, and `u` takes it back. With the focus on the detail of a task list that
shows no task, `j`, `k`, `i` and `Enter` do nothing. Links and a time of day are not edited.

## Reading a long detail

A detail with more rows than its column, as notes of two screens or more, shows a window over its
rows. With the focus on it, `Ctrl+d` scrolls the rows down by half the column and `Ctrl+u` up by
half the column, `Ctrl+e` down by one row and `Ctrl+y` up by one row, each as far as the first row
and as far as the last, where the status is the last row drawn. They scroll the detail and nothing
else: with the focus on the task lists or on the tasks, with a detail that fits its column, while
the row at the bottom is open and while a panel is over the view, they move no row of the view
and change nothing, and a scroll saves nothing.

While the focus is on the detail, the field selected stays in view, at least one row of it. When a
scroll takes every row of the field selected out of the column, the field of the row now first shown
is selected after a scroll down, and the field of the row now last shown after a scroll up; the
status and the links belong to the due date for this. The row drawn in reverse is the first row of
the field selected, so it is not drawn while that row is out of the column. A scroll holds while a
key with no action is pressed, such as `z`, `Escape` or a lone `d`, and ends with the first key that
acts: `j` and `k` select a field and bring its first row into view as before, `i` and `Enter` edit
it, `h` leaves the detail, which is then drawn from its first row, its title, as it is before the
focus first moves onto it, `x` and `J` end it too and bring the selected field into view, and
another task shows its detail from its title. `g` then `x`, which opens a link, leaves the scroll as
it is. A detail that fits its column is drawn from its first row, as before.

## Opening a link

With the focus on the tasks or on the detail, `g` then `x`, as `gx` in vim, opens the link of the
selected task in the browser, and the line under the columns says `Opened` and the address. The
links of a task are the `http` and `https` addresses in its notes, then the links Google gave it,
each address once. A task with several links has them numbered under `Links:` in its detail, those
of the notes too, and a number typed before `g` chooses one: `2gx` opens the second; with no number
`gx` opens the first. A task with no link, a number past its links, and a link of Google that is
neither `http` nor `https` open nothing, and the line says which. Nothing is changed or saved, a
scroll of the detail holds, and as after a first `d`, any other key after `g`, but the `l` of a
pull and the `p` of a push, ends it and does nothing else, so `x` there marks nothing done.

`gx` starts the program the variable `BROWSER` names, with no search for other browsers, and where
it names none that can be started, `xdg-open` where there is a display, except on macOS; under WSL
set `BROWSER` to a program that opens an address in Windows when `xdg-open` does not reach it. In
`BROWSER`, programs separated by `:` are tried in that order until one can be started, and an entry
with `%s` is a command line, the address put in place of `%s`; an entry without it is the name or
path of one program. Where none of these can be started, as on macOS with no `BROWSER`, the module
`webbrowser` of Python opens the address and the view waits for it.

The view starts the program and does not wait for it, so `Opened` says that the address was handed
over, and a program that starts and then fails is not seen, nor is another tried. It is started with
no hold on the terminal and goes on after `punch` ends, so a browser that needs the terminal, such
as `lynx`, cannot be used. The line says `No browser could open` and the address when no program
could be started and `webbrowser` found none. `punch login --browser` asks `webbrowser` alone.

## Copying a link

With the focus on the tasks or on the detail, `g` then `y` copies the link of the selected task to
the clipboard. The links and their numbers are those of `gx`: `2gy` copies the second, and with no
number `gy` copies the first. A task with no link, a number past its links, and a link of Google that
is neither `http` nor `https` copy nothing, and the line says which. Nothing is changed or saved, no
program is started, and no browser is opened.

The terminal does the copying: `punch` asks the terminal to copy the whole address, however long,
also where the line under the columns cuts it, with the escape sequence OSC 52. The line says
`Asked the terminal to copy` and the address. It cannot say whether the terminal did, since nothing
comes back. The terminal must accept such requests; one that does not ignores them without a word,
and then the address is not on the clipboard. Inside tmux the request is dropped by the default
setting of tmux; `set -g set-clipboard on` in the settings of tmux lets it through.

## Deleting a task

With the focus on the tasks, `d` pressed twice, `dd`, deletes the selected task with all its
subtasks, the tasks not shown among them, the completed ones while `show_completed` is `false`
included, so no subtask is left without its parent. The change is saved at once and holds after `q`
and a new run; the selection goes to the task that took the row of the
deleted one, or to the last task when the last one was deleted, and the detail shows it from the
top. The first `d` shows nothing and arms the deletion; any other key, `Esc` included, ends it and
does nothing else, as `d` and an invalid motion do in vim: `d` and then `j` moves nothing, `d` and
then `l` moves no focus, and the next `d` starts again. No question is asked before a task is
deleted, since `u` takes the deletion back. While the row of the title is open, from `o`, `O` or
`i`, `d` types its letter and arms nothing. With the focus on the detail, on a task list that shows
no task and in a store with no task list `dd` does nothing and saves nothing; with the focus on the
task lists it deletes a task list. `punch push` deletes a task deleted here at Google; until it
does, `punch pull` keeps it deleted, and `punch pull --force` brings the task back as Google has it.
If the store cannot be saved, the line under the columns says that the change could not be saved
and the tasks stay as they were.

## Undoing a change

`u` takes back the last change made in this run of the view, with the focus on any column: a task
list or a task moved, a task made a subtask or a top-level task again, a task marked done or open
again, a task added, a title, the notes or the due date edited, a task deleted with its subtasks, a
task list added or deleted, with its tasks, and a version chosen for a conflict.
Each press takes back one change, so a second `u` takes back the change before it, as far back as
the store the view opened with, or the last pull or push from the view that changed the store, and
no further. The store as it was before the change is saved whole
and at once, so it holds after `q` and a new run, and the view comes back as it was then, with the
same focus, the same task list and the same task selected. Nothing is kept after `q`, so a change
made in an earlier run is not undone, and `u` with no change left does nothing and saves nothing.
While the row at the bottom is open, `u` types its letter; a `u` after a first `d` is the key that
ends it and undoes nothing. There is no redo yet. If the store cannot be saved, the line under the
columns says that the change could not be saved, and the change stays, so that the next `u` tries it
again.

## The keys of the view

`?`, with the focus on any column, opens a panel over the view that lists every key of the view with
what it does, in groups: moving, the task lists, the tasks, the detail, Google, the conflicts,
undoing, quitting and the keys of the panel itself; the four scroll keys of the detail, `Ctrl+d`,
`Ctrl+u`, `Ctrl+e` and `Ctrl+y`, have a row each. It stands in front of the view, as the panel of the
conflicts does, one of the two at a time, and the columns stay as they were behind it. `?`, `Esc`
and `q` close it; `q` there closes the panel and does not leave the view.
`j` and `k` scroll it one row, as far as its first and its last row, for a terminal
too small to show the whole list. No other key of the view does anything while it is open, but
`Ctrl+q` still leaves the app and `Ctrl+p` does nothing: an arrow key, `x`,
`d`, `u`, `o`, `J` and the rest move nothing, change nothing and save nothing. Once it is closed the
view is as it was, with the same task list, task and field selected and the same focus. While the
row at the bottom is open, `?` types its letter and opens nothing; a `?` after a first `d` is the
key that ends it, and a `?` while the question of `dd` is open closes the question and keeps the
task list, so neither opens the panel. No row of hints stays on the screen: the list shows only
when asked. The same list is the one source of the panel, so a key added to the view has its row.
`Ctrl+q` leaves the app from the columns and from the panel of the keys, with the status 0; while
the row at the bottom is open it is refused, and the row keeps its text. `Ctrl+p` does nothing
anywhere in the view, in the columns, over the panel of the keys and over the row at the bottom, and
saves nothing.

## The pull and the changes made here

`punch pull` keeps the changes made on this machine since the last pull and takes the changes of
Google for every task and task list not changed here: a task changed, added or deleted at Google
alone is taken as Google holds it, and so is a task list renamed, added or deleted there, a task
list added at Google coming last among those the store holds. It prints one line, `Stored 5 task
lists and 9 tasks, keeping 9 changes made on this machine.`, with the counts, and exits with the
status 0; `punch status` then lists the same changes as before it, a task list renamed at Google
named by its new title, and `punch push` sends them. With no change at Google since the last pull it
stores nothing new, prints the one line `Nothing new at Google since the last pull; 9 changes made
on this machine are kept.`, with the count, and exits with the status 0.

A task is not merged field by field: a task changed here and at Google, in any of its fields, its
position included, is changed on both sides, and so are a task changed here and deleted at Google,
a task deleted here and changed at Google, a task changed here in a task list deleted at Google, a
task added or made a subtask here under a task deleted at Google, a task added at Google under a
task deleted here, a task list renamed here and at Google to two titles, and a task list deleted
here that Google gave another title, or in which Google added or deleted a task or gave one another
title, other notes, another due date, another status, another parent or another position. A pull
that meets one, with no side chosen, stores nothing, no task and no task list, and shows each of
them, a conflict, with the version of this machine above the version of Google, as in

```text
Alpha (Errands): changed on this machine and at Google
  ~ title      this machine  Alpha here with a title long enough to pass the
                             eighty columns of a row
               Google        Alpha at Google
  ~ notes      this machine  (none)
               Google        Bring two bags
Charlie (Errands): changed on this machine and deleted at Google
  ~ title      this machine  Charlie here
  - task       Google        deleted
Later (task list): renamed on this machine and at Google
  ~ title      this machine  Later here
               Google        Later at Google
```

It then ends with one line, `Nothing pulled: 1 task or task list was changed both on this machine
and at Google since the last pull. Run punch and press c to choose for each, punch pull --mine to
keep the version of this machine for all, or punch pull --theirs to take the version of Google for
all.`, with the count and `tasks or task lists were` for more than one, and exits with the status 1.
What Google lists is then kept in a file beside the store, so `punch` shows the same conflicts and
settles each by a key; see the conflicts in the view below.

`punch pull --mine` keeps the version of this machine for every conflict and `punch pull --theirs`
takes the version of Google for every conflict. Both show the same blocks, merge the other changes
of both sides as a pull with no conflict does, print one line that says which version was kept and
for how many, and then the line of what was stored, with the status 0, as in

```text
Kept the version of this machine for 3 tasks or task lists changed on both sides.
Stored 5 task lists and 9 tasks, keeping 4 changes made on this machine.
```

or `Took the version of Google for 3 tasks or task lists changed on both sides.` A version is kept
or taken whole, never field by field: with `--mine` a task retitled here that Google gave notes
loses those notes at the next push, as the block showed.

After `--mine` each version kept is a change made here that `punch status` lists and `punch push`
sends. A task changed here and deleted at Google is listed as added, and the push makes it again
there under a new id, with its subtasks; so is the parent of a task kept here when Google deleted
that parent, and so is a task list deleted at Google, with every task it holds here. A task or a
task list deleted here and changed at Google stays deleted, listed by the title Google gave it, and
the push deletes it there, with a subtask added there under it.

After `--theirs` no change made here is left for the tasks and task lists taken: one deleted here
comes back with its subtasks, a task changed here that Google holds no more is gone from the store,
and so are a task added here under a task Google deleted and a task list Google deleted, with its
tasks.

Google keeps one level of subtasks, so a task made a subtask on one side that holds a subtask on
the other is a conflict too, shown with each such subtask, also when the two sides changed
different tasks, as in

```text
Bravo (Errands): made a subtask on this machine, given a subtask at Google
  ~ parent     this machine  Alpha
               Google        (none)
  + task       Google        Bravo Sub, under Bravo
```

The side chosen says whether the task is a subtask. Where it is, each subtask under it takes the
place that side gives it, and a subtask that side does not have becomes a top-level task, after the
task it was under and its new parent, so nothing added is lost: with `--mine` the block above
leaves Bravo under Alpha and Bravo Sub at the top level, and with `--theirs` Bravo at the top level
with Bravo Sub under it. A store that punch 0.1.0 or another earlier version left with two levels
of subtasks is shown the same way by the next pull.

A task under a task that was a conflict itself can become one once a side is chosen, so the count
can be higher than that of the pull before; its block is shown too. With no conflict the two options
change nothing of what a pull does. One of `--mine`, `--theirs` and `--force` is given at a time:
two of them are a usage error, with the status 2, and nothing is read or stored.

A conflict is named by the title the last pull brought, a task added since by the title it has, with
its task list in brackets, or the words `task list` for a task list itself, and then the way it was
changed. A row stands for each field that differs, the title, the notes, the due date, the status,
the parent or the place, and the place reads as below a task or at the top: `~` marks a field that
differs, `-` a side that deleted and `+` a task one side holds under a task the other side deleted
or made a subtask.
In a task list deleted on one side, each task changed on the other has a row of its own: a task
changed here is marked as `punch status` marks it, and of a task list deleted here a title Google
gave a task is marked `+`, the title it had `-`, and a task that keeps its title with another
status, due date, notes, parent or position there is marked `~`, as in

```text
Old (task list): deleted on this machine and changed at Google
  - task list  this machine  deleted
  ~ task       Google        Foxtrot
```

Each line is at most 80 columns: a value too long for its row is wrapped under its first row, so
both versions are read whole, and a longer header of a block is cut with `…`; the line of the count
is longer.

A task list deleted here by punch 0.1.0 and not yet pushed was remembered by its titles alone, so a
pull and a push compare those: a title changed at Google and a task added or deleted there are
seen, any other change of a task stays unseen and goes with the task list, and a task retitled there
counts as two changes.

A task or a task list that Google holds just as it stands here, as a push can leave it when Google
took a change and its answer or the store was lost, is no conflict: the pull takes it, and it is no
change left to send. A task added here whose insert Google took with its answer lost is not known as
the same task, so the pull takes the one Google made and keeps the one made here, and a push sends
it again.

A change is a task marked done or open again, a task moved, a task made a subtask or a top-level
task again, a task added, a task given another title, other notes or another due date, a task
deleted, a task list given another title, a task list added and a task list deleted, each counted
as `punch status` lists it; a task counts one however many
of its title, its notes and its due date changed, and none once each is given back; a moved task
counts as two since it exchanges its position with another, a task made a subtask or a top-level
task again counts one, its parent and its position changed together, and the two keys one after the
other leave one, since the position it takes is not the one it had, and a task deleted counts one,
each of its subtasks, the tasks not shown too, one more; a task list added counts one, and one more
for each task added to it, and a task list deleted counts one and one for each task it held at the
last pull, whatever was changed in it before, since the store remembers it as deleted apart from its
task lists. A task marked and marked back, moved and moved back, or given its title back, is none, a
task added counts one however it is changed after, and none once it is deleted, a task list added
and then deleted is none, and a task list moved is not one, since a pull keeps its place. `punch
pull --force` replaces the store by the account and drops the changes made here, a task added
included,
which is gone after it while no push has sent it, a task list added, which is gone too, a title,
notes or due date changed, which is Google's again, and a task or a task list deleted, which is
back, a task list last among those the store holds; it prints `Stored 5 task lists and 9 tasks.`
and the store then holds no change. With no change made here a pull replaces the store the same
way, as before. A change taken back with `u` counts none, as the store comes back whole. A store
that was never pulled, the demo and a store written before this one count no change, so the first
`punch pull` replaces it with no question, as it replaces the demo, unless the demo was changed
here: a task added, marked done or deleted there, or changed there in any other way, or a task
list added, renamed or deleted there, makes the first pull refuse. A task list added to any store
never pulled does so too. The pull is then refused before Google is read, with the line `Nothing
pulled: 1 change made on this machine would be replaced, and the store holds no pull to merge
against. Run punch pull --force to pull anyway.` and the status 1. A store pulled before the
titles, the notes or the due dates were kept reads each of them as it stands, so a change made
from then on is counted.

## The conflicts in the view

After a pull that met a conflict and stored nothing, `punch` says under the columns how many wait,
`Sync: Google Tasks. 3 conflicts with Google wait: c shows them.`, and `c`, with the focus on any
column, opens a panel over the view that shows them one at a time, the version of this machine above
the version of Google, in the rows the pull prints:

```text
╭─ Conflict 1 of 3 ────────────────────────────────────────────────────────────╮
│ Alpha (Errands): changed on this machine and at Google                       │
│   ~ title      this machine  Alpha here                                      │
│                Google        Alpha at Google                                 │
│   ~ notes      this machine  (none)                                          │
│                Google        Bring two bags                                  │
╰─ m keeps mine, t takes theirs, u undoes, j next, k previous, q closes ───────╯
```

`m` keeps the version of this machine for the conflict shown and `t` takes the version of Google,
each whole, as the options `--mine` and `--theirs` of the pull do for all of them. The conflict
leaves the panel and the next is shown; a task under a task that was a conflict itself can become
one then and is shown in its turn. Each choice is saved to the store at once, so it holds after `q`
and a new run: a version kept is a change made here that `punch status` lists and `punch push`
sends, and a version taken is none. While one is left a push is refused as before, and `punch pull`
shows those left alone. With the last conflict settled the panel closes and the other changes of
Google come into the store in the same save, so `punch push` sends at once, with no pull between; a
task or a task list deleted here and taken from Google comes back with the last choice, not before.

`u` in the panel takes back the last choice made since it was opened and shows that conflict again,
and `u` in the view takes back a choice as any other change of the run; the last choice taken back
takes the other changes of Google with it. If the store cannot be saved, the panel closes, the line
under the columns says that the change was not saved, and the conflict still waits.

`j` shows the next conflict and `k` the one before, as far as the last and the first. A value longer
than its row is wrapped and never cut, and `Ctrl+d` and `Ctrl+u` scroll a conflict higher than the
terminal by half the panel, down and up. `c`, `Esc` and `q` close the panel; `q` there does not
leave the view, and no other key of the view acts while it is open. While the row at the bottom is
open `c` types its letter; after a first `d`, and while the question of `dd` is open, it opens
nothing. Every conflict a pull can meet is shown there, also those of a task or a task list deleted
here, for which the columns have no row.

The view reaches the network only when `g` then `l` asks for a pull, or `y` agrees to the push that
`g` then `p` asks about. What Google lists is kept by the pull in the file `store.google.json` beside
the store file, and the conflicts are found anew between it and the store: one more is counted at
once when a task Google changed is changed in the view, and one less when that change is taken back.
The next pull that meets a conflict writes the file again, and a pull that leaves none, or a push
that sends, removes it; a push refused and a dry run leave it. The file is read as the view opens,
and settling a conflict in the view never removes it, also with the last conflict settled. With no
such file, one that cannot be read or no conflict left, the line under the columns names the sync
alone and `c` does nothing.

When the file cannot be written or removed, the pull does the rest as before, keeps its status and
ends with one more line, `The version of Google kept for the view could not be written:` and the
cause, or `could not be removed:` in its place; a push that cannot remove it sends nothing, says so
in one line and exits with the status 1.

## Pulling from the view

`g` then `l`, with the focus on any column, pulls from Google as `punch pull` does, by the same
rules, and the view stays open; `l` alone moves the focus as before. While Google answers, the line
under the columns says `Google is being read: moving goes on, no change is taken until it answers.`
The selection, the focus and the scroll move as before, and so do `gx`, `gy` and `?`. A key that
would change the store, and `c`, does nothing then, and the line says `Not done: Google is being
read. Press the key again once the pull has ended.`; the key is not kept, so press it again. A
second `gl` starts no second pull. `q` leaves at once, with the store whole: as it was, or as the
pull left it where the answer came just before.

Once Google has answered, its changes are drawn, with the same task list and the same task selected
where they are still there and the detail scrolled as it was; a task that is gone leaves its row to
the next one. `u` takes back no change made before a pull that changed the store, since the store of
before would take away what came from Google. The line says how the pull ended:

- `Stored 5 task lists and 9 tasks, keeping 9 changes made on this machine.`, as `punch pull` says;
- `Nothing new at Google; 9 changes made on this machine are kept.`;
- `Nothing pulled. 3 conflicts with Google wait: c shows them.`, the store as it was;
- `No login is stored. Run punch login first.`, or that the login is needed again, with the store as
  it was; a `punch login` in another terminal is seen by the next `gl`;
- `Nothing pulled, the store is as it was:` and the cause, when Google does not answer or refuses, or
  when the store cannot be read or written;
- `Nothing pulled, 1 change here would be lost: q, then punch pull --force.` for a store never pulled
  that was changed here, such as the demo, as `punch pull` refuses it. Leave the view first: one left
  open saves its own store over the one pulled with its next change;
- `The store was changed by another punch meanwhile, nothing pulled: gl again.`, when another `punch`
  saved the store while Google answered; its changes are drawn, and the next `gl` keeps them.

## Pushing from the view

`g` then `p`, with the focus on any column, lists the changes made here since the last pull and asks
before it sends them to Google as `punch push` does, by the same rules; `p` and `P` alone, and `g`
then `P`, do nothing. Nothing is asked of Google before the answer:

```text
╭─ Push to Google ─────────────────────────────────────────────────────────╮
│ + Delta (Errands)                                                        │
│ ~ Alpha here (Errands)                                                   │
│ - Charlie (Errands)                                                      │
╰─ y sends 3 changes, any other key sends nothing ─────────────────────────╯
```

The lines are those of `punch status`, a long one going on in the next row. `y` sends the changes
listed, and any other key, `Esc` and `q` included, closes the list, sends nothing and leaves the view
as it was; `Ctrl+q` leaves the app there too, with nothing sent. `j` and `k` scroll the list one row,
`Ctrl+d` and `Ctrl+u` by half its height, and leave it open; the lower edge names `j` and `k` where
there is more to see. A `y` typed before the lower edge names it is not taken, so nothing is sent
unseen.

While the changes are sent, the line under the columns says `Sending 3 changes to Google: moving goes
on, no change is taken meanwhile.` A key that would change the store, and `c`, does nothing then, as
during a pull, and the line says `Not done: changes are being sent. Press the key again once the push
has ended.`; a pull and a push never run at the same time. `q`, or `Ctrl+q`, does not cut a push
in the middle, which could leave a task made at Google that the store does not know, so that a later
push would make it twice: the line says `Leaving once the changes are sent; a push that stops is said
here instead.`, and the view leaves once all are sent, or stays and says why where some are not. A
terminal closed or a process killed meanwhile does cut it.

The line then says how the push ended, and the view goes on with the same selection:

- `Sent 3 changes to Google.`, as `punch push` says: the count of the requests, which can be less than
  the changes listed, as where two tasks exchanged places;
- `Push stopped: 1 change sent, 2 not sent, gp again:` and the cause: what was sent is stored as sent,
  and the next `gp` lists the rest alone;
- `Push stopped: 2 changes sent, the store not written, gl first:` and the cause, when the store
  cannot be saved after Google took a change, or `Nothing to send, but the store could not be
  written:` and the cause, when the changes listed needed no request;
- `Nothing pushed: Google holds 1 change not yet pulled. Press gl first.`, read from Google after the
  `y` and right before the sending;
- `Nothing pushed, the store is as it was:` and the cause, when Google or the store cannot be read;
- `The login is needed again: Google refused to renew it. Run punch login.`, or that its renewal
  failed;
- `Nothing pushed: the default task list of Google cannot be deleted.`;
- `Nothing pushed. The version of Google kept for the view could not be removed:` and the cause, when
  the file `store.google.json` stays;
- `The store was changed by another punch meanwhile, nothing pushed: gp again.`, when the store file
  no longer holds the changes that were listed; it is drawn as it is now, and the next `gp` lists it.

With nothing to ask, no list opens and the line says why: `No change since the last pull.`, `No login
is stored. Run punch login first.`, `The client file is missing or unusable. Run punch login to make
one.`, `Nothing pushed. 1 conflict with Google waits: c shows it.`, `Nothing pushed: this store was
never pulled. Press gl first.` for a store such as the demo, or `Nothing pushed: Google moves no task
both done and hidden:` and its title. `u` takes back no change made before a push that sent some,
since the store of before does not know what Google took; after one that sent nothing it takes them
back as always.

## The status of the changes made here

`punch status` lists the changes made on this machine since the last pull, one line each, and
exits with the status 0. A line is a mark, the title and, in brackets, the task list of a task: `+`
for a task or a task list added, `~` for one changed and `-` for one deleted, as in

```text
+ Echo (Errands)
~ Alpha now (Errands)
~ Bravo (Errands)
- Charlie (Errands)
+ Fresh (task list)
```

A task list is named by its own title and the words `task list` in the brackets. The lines are the
changes `punch pull` keeps and counts, so a pull that keeps 5 changes leaves 5 lines to list;
a change is the same there: a task marked done or open again, moved, made a subtask or a top-level
task again, or given other notes or another due date is `~`, a task given another title is `~` with
its new title, a moved task is two lines since it exchanges its position with another, a task
deleted is `-` with the title it had and so is each of its subtasks, and a task list deleted is `-`
with each task it held at the last pull. The lines come by task list, in the order of the view, and
in each the added first, then the changed, then the deleted, a task list before its tasks; the task
lists deleted come last. A title is never cut or wrapped, so a long one is the whole line, a title
with a line break is on one line and a task with no title is `(no title)`. With no change since the
last pull it prints the one line `No change since the last pull.`, and for a store that holds no pull
to compare with, as the demo or a store with no file, the one line
`Nothing to compare with: no pull is recorded in this store.`; `punch pull` replaces such a store
with no question. A store that cannot be read gives the line `punch` gives for it and the status 1.
It reads the store file and nothing else: it changes no byte of it, creates none, asks for no login
and reaches no address, with a token stored or without.

## The push of the changes made here

`punch push` sends to Google the changes made on this machine since the last pull. It reads the
task lists and tasks of the account, holds them against what the last pull stored, and while Google
holds just that it prints the lines `punch status` prints for the same store, sends each task and
each task list changed here, made here or deleted here in the order of those lines, save for the
one deletion named below that goes sooner, and ends with the line `Sent 5 changes to Google.`, with
the count, and the status 0; `punch status` then prints
`No change since the last pull.`, and a push run again sends nothing and makes no second task. A
task is sent with what changed here alone: its title, its notes, its due date, taken away when the
row was emptied, or its status. A task marked done is sent with its status alone, and a task opened
again is sent open with no completed time, so Google keeps none on an open task. The hidden flag is
never sent, since Google alone sets it. After each task sent the store takes the task as Google
answers it, the completed time Google sets included, and is saved at once.

A task added here is made at Google in its task list, under its parent and right after the task
above it that the view shows, so Google draws it where the view does: it is sent with its title,
its notes when it has some, its due date when it has one and its status when it was marked done,
and the store takes the id Google gives it, with its position and its times, in the place of the id
made on this machine. A subtask added under a task added here is sent after its parent, under the id
Google gave the parent, and a task added just after another follows the id Google gave that one. A
task deleted here is deleted at Google, with one delete for each, the subtasks before their task,
since the reference of Google does not say whether a delete takes the subtasks with it; the store
then drops the base entry of each. A task Google says is already gone, 404 or 410, is taken as
deleted. The tasks come task list by task list, each with the tasks added and moved first, then
those changed, then those deleted. A subtask deleted here whose task is then made a subtask of
another task is deleted right before that move, so that the task holds no subtask when it is made
one. A subtask that goes elsewhere is moved before that move too. Where two such moves wait for
each other, as when a task and its subtask are both made subtasks of the task above, one task is
sent before the sibling shown above it, and that sibling takes its place above it when it is sent.

A task moved among its siblings, made a subtask or made a top-level task again is moved at Google
by its move method, a request that names the parent and the sibling it follows, and the store takes
the parent and the position Google answers, in the task and in its base entry. The plan keeps in
place as many siblings as can stay in the order Google holds, and moves each other one right after
the sibling shown above it, so a task moved past several siblings is one request, two tasks that
exchanged places are one request, of the one that went below, and Google ends in the order the view
draws. A task made a subtask or a top-level task again is always moved. A task added or moved
after, or under, a task added or moved here is sent after that one, with the id Google gave it,
save where two moves wait for each other as said above, and a task both moved and changed is moved
first and patched after. Each request counts as one change, so the count of
`Sent 5 changes to Google.` is the count of requests, not of the lines of `punch status`, which list
a moved task and the task it exchanged places with as two. A task both completed
and marked hidden by Google that was moved or made a subtask here is refused before anything is
sent, with the one line `Nothing pushed: a task both completed and hidden by Google cannot be moved
or made a subtask: Bravo (Errands).` that names it, and the status 1; a dry run prints the lines of
`punch status` alone. With the last request the tasks that stayed in place take the position Google
holds them at, so `punch status` then says there is no change; a push that has no request to send
but tasks that hold another position than the last pull gave them, as a task made a subtask and a
top-level task again leaves, sets them back and prints `Sent 0 changes to Google.`. A push stopped
midway lists the task that exchanged places with a task moved as a change until the last request is
sent; a task added to follow a task moved stays where the view drew it. Google may give other
siblings new positions after a move or a task made, which the reference does not say and the store
cannot see: the next push then says that Google holds changes not yet pulled, and `punch pull`
brings them.

`punch push --dry-run` shows what a push would send to Google and sends nothing: it reads Google
the same way, prints the same lines, exits with the status 0 and changes no byte of the store file.

A push that fails midway prints one line, as `Push stopped: 2 changes sent, 3 not sent, the first
of them ~ Charlie (Errands): HTTP 500: Backend Error. Run punch push again to send the rest.`, with
the counts, the line of the first change not sent, with its mark as `punch status` prints it, and
the cause, and exits with the status 1; for a task added at the first request it is
`Push stopped: 0 changes sent, 2 not sent, the first of them + Golf (Errands): HTTP 500: Backend
Error. Run punch push again to send the rest.`, and a task deleted is named by the mark -.
What was sent stays sent: the store holds it as sent, so `punch status` lists the rest alone and
`punch push` run again sends the rest. When the store cannot be written after Google took a change,
the one line says that Google took it, that the store could not be written and why, and that the
next push will ask for a pull first, since Google then holds a change the store does not, with the
status 1.

A task list added here is made at Google with its title alone, before its tasks, and the store
takes the id Google gives it in the place of the id made on this machine, so its tasks are then made
in the task list Google made, each as a task added here. A task list renamed here is sent with its
title alone, before its tasks, and the store takes the title Google answers. A task list deleted
here is deleted at Google with one request, after every other change, whatever the tasks it held,
and not task by task; `punch status` and the dry run list it and each of its tasks before it goes,
and it counts as one change sent. A task list
renamed here and then deleted here is listed by the title it had at the last pull and is the same
one deletion, not a rename Google is told of. A task list Google
says is already gone, 404 or 410, is taken as deleted. A task list made here and deleted here again
before a push sends nothing. The default task list of Google cannot be deleted: a push that would
delete it reads which task list is the default and is refused before anything is sent, with the one
line `Nothing pushed: the default task list of Google cannot be deleted: Errands (task list).` that
names it, and the status 1; a dry run prints the lines alone. A push stopped after a task list was
made keeps it made, and the push run again makes the rest of its tasks in it and no second task
list. The order of the task lists is kept on this machine alone and is not sent, since Google gives
a task list no position.

While Google holds a change the last pull did not bring, a push and a dry run print the one line
`Nothing pushed: Google holds 1 change not yet pulled. Run punch pull first.`, with the count of the
changes and `changes` for more than one, and exit with the status 1, as git refuses a push that is
no fast-forward. A change at Google is a task given another title, other notes, another due date,
another status, another parent or another position there, a task added or deleted there, a task
list given another title there, and a task list added or deleted there with one more for each of
its tasks; it counts whatever was done on this machine, so a task deleted on both sides counts one,
and the tasks of a task list deleted here count as those of any other.
A task Google hid when its completed tasks were cleared, and a completed time Google set, count
none. `punch pull` then takes the changes of Google and keeps those made here, and the push after
it sends them; where a task or a task list was changed on both sides the pull stores nothing and
shows each conflict with both versions, and the way on is `punch pull --mine`, after which the push
sends the versions of this machine, or `punch pull --theirs`, which takes those of Google, or a
choice for each in the view, by the keys `m` and `t` of the panel of the conflicts. Google is read
once, before anything is sent: a change made at Google between that reading and the sending is
not seen, since Google Tasks takes no condition on a write that the push could use.

With no login stored it prints `No login is stored. Run punch login first.`, for a store that holds
no pull, as the demo, `Nothing pushed: no pull is recorded in this store to compare with. Run punch
pull first.`, each with the status 1 and no request sent; with no change since the last pull it
prints `No change since the last pull.`, exits 0 and sends no request. A read of Google that fails
says so in one line, `Nothing pushed: the task lists and tasks of Google could not be read:` and its
cause, with the status 1. The push renews an expired login as the pull does; a dry run and a push
refused change no byte of the store file.

## Install

`make install` builds the wheel of this checkout and installs it with `uv tool install`, so `punch`
runs from any folder outside the repository (uv puts it in `~/.local/bin`; `UV_TOOL_DIR` and
`UV_TOOL_BIN_DIR` name other folders). A second `make install` replaces the first, and `make
uninstall` removes the command again, saying so when none is installed. `punch --version` prints
the version of the installed wheel, which comes from the git tags: `punch 0.2.0` on a commit that
carries the tag `v0.2.0`, `punch 0.2.1.dev1+g1a2b3c4d5` one commit after it, and
`punch 0.1.dev702+g1a2b3c4d5` where no tag exists; a checkout with changes not committed adds the
date of the day.

`make release` runs every check, builds the wheel of the version `fgraph release` plans and prints
that plan, then the command that tags it. It makes no tag and pushes nothing: the tag stays the
command of the developer.

## Settings

punch reads its settings from `config.toml` in the folder `punchlist` under `$XDG_CONFIG_HOME`
(`~/.config/punchlist/config.toml` when the variable is unset, empty or not an absolute path). A key
you leave out keeps its shipped default:

```toml
log_level = "INFO"
open_browser = false
login_wait_seconds = 300.0
after_done = "stay"
show_completed = true
```

The order, highest first: the environment variables (`PUNCHLIST_LOG_LEVEL`,
`PUNCHLIST_OPEN_BROWSER`, `PUNCHLIST_LOGIN_WAIT_SECONDS`, `PUNCHLIST_AFTER_DONE`,
`PUNCHLIST_SHOW_COMPLETED`), the file
`local/.env`, the file `local/config.toml` of the working folder, your config file, the file
`PUNCHLIST_CONFIG_FILE` names or the shipped one, and the defaults.

`log_level` takes one of the names of the Python logging module in capitals: `NOTSET`, `DEBUG`,
`INFO`, `WARNING`, `WARN`, `ERROR`, `FATAL` or `CRITICAL`.

`after_done` takes `stay` or `follow`, in lowercase, and says where the selection goes after `x`
moves a task between the open and the completed ones: with `stay`, the shipped value, it stays on
the row, so the next task is selected; with `follow` it goes with the task.

`show_completed` takes `true` or `false` and says whether the completed tasks are shown. With
`true`, the shipped value, every completed task is shown below the open ones, those Google marks
hidden too, since Google marks hidden the tasks completed in its own clients. With `false` none is
shown: `x` on an open task takes it out of the column, and `u` brings it back. An open task that
Google marks hidden is never shown, whatever the value.

A config file that is no TOML, or a value of the wrong type, no log level or no value of
`after_done` or `show_completed` in a file or a variable, ends punch with one line that names the
file or the variable and the setting, and exit status 1, before the view opens.

## The Google client

`punch login` needs a client file at the path the Files section below names. With none there, it
prints these steps, then two closing lines, and exits with status 1:

1. Open https://console.cloud.google.com and create a project (or pick one). Example Project name:
   punchlist-tasks (No organization for personal Gmail).
2. Enable the Google Tasks API for that project.
3. Open Google Auth Platform -> Overview -> Get started: set App name to punchlist, User support
   email to your address, Audience to External, Contact Information to your address, then click
   Create (leave Publishing status as Testing so only approved accounts can sign in).
4. Open Google Auth Platform -> Audience -> Test users -> + Add users, add your address, and click
   Save.
5. Open Google Auth Platform -> Clients -> Create client, pick Application type: Desktop app, set
   Name to punchlist-desktop, and click Create.
6. Download the JSON immediately (the full secret is only shown at creation) and save it at the path
   of the client file.

While the publishing status is Testing, only the listed test users can sign in; Google answers any
other account with "access denied".

Google asks for the login again after seven days.

## Files

The Google client file is `client.json` in the same folder `punchlist` under `$XDG_CONFIG_HOME`
(`~/.config/punchlist/client.json` when the variable is unset, empty or not an absolute path).
`PUNCHLIST_CLIENT_PATH`, or `client_path` in your config file, names another file.

The stored login `token.json` is in the folder `punchlist` under `$XDG_STATE_HOME`
(`~/.local/state/punchlist` when the variable is unset, empty or not an absolute path). The store
`store.json` of the pull is in the folder `punchlist` under `$XDG_DATA_HOME`
(`~/.local/share/punchlist` when the variable is unset, empty or not an absolute path).
`PUNCHLIST_TOKEN_PATH` and `PUNCHLIST_STORE_PATH`, or `token_path` and `store_path` in your config
file, name other files. While conflicts wait, what Google lists is in a file of the same folder
named after the store, `store.google.json` beside `store.json`, which only the user can read.

A store left under the state folder by an earlier version is neither read nor written: run
`punch pull` again to store your task lists.
