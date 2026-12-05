import pytest

from app.domain.models import ExecutionStatus as E, RequestStatus as R
from app.domain.states import IllegalTransition, ensure_execution, ensure_request


def test_legal_request_path():
    for src, dst in [(R.RECEIVED, R.EXTRACTING), (R.EXTRACTING, R.NEEDS_INPUT),
                     (R.NEEDS_INPUT, R.ANSWERED), (R.ANSWERED, R.EXTRACTING),
                     (R.EXTRACTING, R.ACCEPTED), (R.ACCEPTED, R.EXECUTING),
                     (R.EXECUTING, R.COMPLETED)]:
        ensure_request(src, dst)


def test_illegal_transition_raises():
    with pytest.raises(IllegalTransition):
        ensure_request(R.COMPLETED, R.EXTRACTING)
    with pytest.raises(IllegalTransition):
        ensure_execution(E.COMPLETED, E.PLANNING)
