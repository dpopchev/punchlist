"""The two words of the setting after_done, for the view and for the settings to take from here.

It stands apart from the settings module, which reads the files and the environment, so the view
takes the words without taking that module.
"""

from enum import StrEnum


class AfterDone(StrEnum):
    """Where the selection stands after x moves a task between the open and the completed ones.

    `stay` keeps it on the row, so the task that takes that row is selected; `follow` takes it
    with the task. Any other word is no value of the setting `after_done`.
    """

    STAY = "stay"
    FOLLOW = "follow"
