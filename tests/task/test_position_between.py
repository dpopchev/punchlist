"""A position between two others, as text, for a task added among its siblings."""

import pytest

from punchlist.task import position_between

pytestmark = pytest.mark.model

_GOOGLE_FIRST = "00000000000000000000"
_GOOGLE_NEXT = "00000000000000001000"
_GOOGLE_THIRD = "00000000000000002000"


def _fits(lower: str | None, upper: str | None) -> bool:
    """Whether the position given sorts strictly between the bounds, a missing bound being open."""
    place = position_between(lower, upper)
    if place is None:
        return False
    return (lower is None or lower < place) and (upper is None or place < upper)


def _room(lower: str | None, upper: str | None) -> bool:
    """Whether a position is given between the bounds and one more on each side of it."""
    place = position_between(lower, upper)
    if place is None:
        return False
    return position_between(lower, place) is not None and position_between(place, upper) is not None


def _below_each_time(count: int, lower: str, upper: str | None) -> list[str]:
    """The positions of `count` tasks each added just below `lower`, above the one added before."""
    chain: list[str] = []
    bound = upper
    for _ in range(count):
        place = position_between(lower, bound)
        if place is None:
            break
        chain.append(place)
        bound = place
    return chain


class TestNoSibling:
    def test_a_task_with_no_sibling_gets_a_position(self) -> None:
        assert position_between(None, None) == "5"


class TestAfterTheLast:
    def test_it_gives_the_last_position_followed_by_a_digit(self) -> None:
        assert position_between("10", None) == "105"

    def test_it_sorts_after_a_last_one_of_google(self) -> None:
        assert _fits(_GOOGLE_THIRD, None)

    def test_it_sorts_after_a_last_one_of_nines(self) -> None:
        assert _fits("99", None)

    def test_each_one_added_after_the_last_sorts_after_the_one_before(self) -> None:
        places = ["1"]
        for _ in range(40):
            places.append(position_between(places[-1], None) or "")
        assert places == sorted(set(places))


class TestBeforeTheFirst:
    def test_it_takes_a_symbol_between_the_start_and_the_first_digit(self) -> None:
        assert position_between(None, "3") == "1"

    def test_before_a_one_it_gives_a_zero(self) -> None:
        assert position_between(None, "1") == "0"

    def test_it_sorts_before_a_position_of_google(self) -> None:
        assert _fits(None, _GOOGLE_NEXT)

    def test_before_a_first_of_zeros_it_goes_below_the_zeros_with_a_full_stop(self) -> None:
        assert position_between(None, _GOOGLE_FIRST) == ".5"

    def test_before_a_lone_zero_it_sorts_before(self) -> None:
        assert _fits(None, "0")

    def test_a_place_is_left_above_and_below_what_goes_before_the_first_of_google(self) -> None:
        assert _room(None, _GOOGLE_FIRST)

    def test_forty_added_before_the_first_one_give_forty_places(self) -> None:
        assert len(_below_each_time(40, "", _GOOGLE_FIRST)) == 40

    def test_each_one_sorts_before_the_one_added_before_it(self) -> None:
        places = _below_each_time(40, "", _GOOGLE_FIRST)
        assert places == sorted(places, reverse=True)


class TestBetweenTwoPositions:
    def test_it_takes_the_middle_digit(self) -> None:
        assert position_between("1", "3") == "2"

    def test_it_rounds_the_middle_digit_up(self) -> None:
        assert position_between("1", "4") == "3"

    def test_between_two_next_digits_it_follows_the_lower_one_with_a_5(self) -> None:
        assert position_between("1", "2") == "15"

    def test_between_two_of_google_it_follows_the_lower_one_with_a_5(self) -> None:
        assert position_between(_GOOGLE_NEXT, _GOOGLE_THIRD) == _GOOGLE_NEXT + "5"

    def test_between_two_next_positions_of_google_it_sorts_between(self) -> None:
        assert _fits("00000000000000000001", "00000000000000000002")

    def test_between_a_first_of_zeros_and_the_next_it_sorts_between(self) -> None:
        assert _fits(_GOOGLE_FIRST, _GOOGLE_NEXT)

    def test_between_two_that_begin_alike_it_keeps_what_they_share(self) -> None:
        assert position_between("1234", "1238") == "1236"

    def test_a_lower_one_that_is_shorter_is_read_as_followed_by_full_stops(self) -> None:
        assert position_between("1", "1007") == "1.5"

    def test_between_a_position_and_the_same_one_followed_by_a_zero_it_sorts_between(self) -> None:
        assert _fits("1", "10")

    def test_a_place_is_left_above_and_below_it_between_two_next_digits(self) -> None:
        assert _room("1", "2")

    def test_a_place_is_left_above_and_below_it_between_10_and_20(self) -> None:
        assert _room("10", "20")

    def test_a_place_is_left_above_and_below_it_between_two_of_google(self) -> None:
        assert _room(_GOOGLE_NEXT, _GOOGLE_THIRD)

    def test_a_place_is_left_above_and_below_it_between_a_position_and_its_zero(self) -> None:
        assert _room("1", "10")

    def test_a_task_added_below_the_one_added_below_it_has_a_place_too(self) -> None:
        place = position_between("10", "20") or ""
        assert _fits(place, "20")

    def test_forty_added_each_just_below_the_lower_one_give_forty_places(self) -> None:
        assert len(_below_each_time(40, "1", "2")) == 40

    def test_each_one_sorts_between_the_lower_one_and_the_one_added_before_it(self) -> None:
        places = _below_each_time(40, "1", "2")
        assert all("1" < place < "2" for place in places)

    def test_each_one_sorts_before_the_one_added_before_it(self) -> None:
        places = _below_each_time(40, "1", "2")
        assert places == sorted(places, reverse=True)


class TestNoPlaceBetween:
    def test_equal_positions_give_none(self) -> None:
        assert position_between("2", "2") is None

    def test_a_lower_one_above_the_upper_one_gives_none(self) -> None:
        assert position_between("3", "2") is None

    def test_an_upper_one_that_is_the_lower_one_and_a_full_stop_gives_none(self) -> None:
        assert position_between("1", "1.") is None

    def test_an_upper_one_that_is_empty_gives_none(self) -> None:
        assert position_between("", "") is None

    def test_a_bound_that_is_no_position_gives_none(self) -> None:
        assert position_between("a", "z") is None

    def test_a_lower_bound_that_is_no_position_gives_none_after_the_last(self) -> None:
        assert position_between("a", None) is None

    def test_an_upper_bound_that_is_no_position_gives_none_before_the_first(self) -> None:
        assert position_between(None, "z") is None
