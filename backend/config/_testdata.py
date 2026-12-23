"""4.2·4.3 테스트가 같이 쓰는 작은 테스트 데이터."""
from accounts.models import User
from community.models import CaseReport, Comment
from fab.models import Lot, ProcessStep, Wafer

PASSWORD = "test-pass-1234!"


def make_wafer(lot, index, pattern="Edge-Ring", yield_rate=0.6):
    grid = [[1, 2, 1], [2, 1, 2], [1, 1, 0]]
    vector = [((index + i) % 7) / 10 for i in range(40)] + [0.3]
    return Wafer.objects.create(
        lot=lot, wafer_index=index, die_size=9, map_data=grid, height=3, width=3,
        failure_type=pattern, split="Training", yield_rate=yield_rate, defect_count=3,
        feature_vector=vector,
    )


def make_users():
    author = User.objects.create_user("author", password=PASSWORD, nickname="작성자")
    other = User.objects.create_user("other", password=PASSWORD, nickname="다른사람")
    return author, other


def make_report(author, wafer=None, step=None, title="Edge-Ring 사례", pattern="Edge-Ring"):
    return CaseReport.objects.create(
        author=author, wafer=wafer, process_step=step, failure_type=pattern, title=title,
        symptom="가장자리 링 불량", analysis="외곽 밀도 높음", root_cause="CMP 가설",
        action="패드 교체", result="",
    )


def base_data():
    step = ProcessStep.objects.create(code="CMP", name="CMP")
    lot = Lot.objects.create(lot_name="lotA", wafer_count=2, avg_yield=0.6)
    w1 = make_wafer(lot, 1)
    w2 = make_wafer(lot, 2, pattern="Center", yield_rate=0.8)
    author, other = make_users()
    report = make_report(author, w1, step)
    comment = Comment.objects.create(report=report, author=author, content="작성자 댓글")
    return {"step": step, "lot": lot, "w1": w1, "w2": w2, "author": author,
            "other": other, "report": report, "comment": comment}
