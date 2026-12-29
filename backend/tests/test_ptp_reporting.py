from datetime import date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from app.modules.approvals.service import ApprovalConflict, decide, request_settlement
from app.modules.ptp.service import PtpConflict, create_promise, match_payment


def test_ptp_matching_and_self_approval_are_safe():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.core.models import Base
    from app.modules.approvals.models import ApprovalRequest
    from app.modules.ptp.models import PaymentMatch, PromiseToPay

    engine = create_engine("sqlite://")
    Base.metadata.create_all(
        engine, tables=[PromiseToPay.__table__, PaymentMatch.__table__, ApprovalRequest.__table__]
    )
    now = datetime(2027, 1, 9, 8)
    factory = sessionmaker(engine)
    maker, officer = uuid4(), uuid4()
    with factory.begin() as session:
        promise = create_promise(session, uuid4(), maker, Decimal("100.00"), date(2027, 1, 10), now)
        payment_id = uuid4()
        match_payment(session, payment_id, promise.id, Decimal("40.00"), now)
        assert promise.status == "PARTIAL"
        request = request_settlement(session, promise.case_id, maker, Decimal("50.00"), now)
        with pytest.raises(ApprovalConflict):
            decide(session, request.id, maker, True, now)
        decide(session, request.id, officer, True, now)
        assert request.status == "APPROVED"
        with pytest.raises(PtpConflict):
            match_payment(session, payment_id, promise.id, Decimal("1.00"), now)
