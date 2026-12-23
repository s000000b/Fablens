"""시연용 데모 데이터 (WBS 4.5).

    python manage.py seed_demo

- 데모 계정 3개와 예시 사례 8건, 댓글·좋아요를 넣는다.
- 여러 번 실행해도 중복되지 않는다 (계정은 username, 사례는 제목 기준).
- 각 계정의 관심 공정 사례는 다른 계정이 쓴 것으로 넣는다 (내 글은 추천에서 빠지므로).
- 예시 사례는 AI 초안 기능으로 만든 뒤 사람이 다듬은 '예시'다.
  실제 라인 데이터가 아니므로 제목에 [예시] 를 붙이고 본문 첫 줄에 밝힌다.
- 웨이퍼·공정 fixture 를 먼저 loaddata 해야 한다.
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from community.models import CaseReport, Comment
from fab.models import ProcessStep, Wafer

DEMO_PASSWORD = "fablens-demo-1234"
NOTE = "※ AI 초안 기반 예시 사례입니다. 실제 라인 데이터가 아닙니다.\n"

USERS = [
    # username, nickname, 관심 공정
    ("demo_cmp", "CMP 엔지니어", ["CMP", "세정"]),
    ("demo_etch", "식각 엔지니어", ["식각", "포토"]),
    ("demo_yield", "수율 분석 담당", ["증착", "이온주입"]),
]

REPORTS = [
    {
        "author": "demo_yield", "pattern": "Edge-Ring", "step": "CMP",
        "title": "[예시] Edge-Ring 불량 - CMP 리테이너 링 마모 의심",
        "symptom": "같은 로트의 여러 웨이퍼에서 가장자리 링 형태 불량이 반복됨.",
        "analysis": "링 영역(최외곽 1~2 링) 결함 밀도가 중심부보다 뚜렷하게 높음. 유사 웨이퍼 검색 결과도 대부분 Edge-Ring.",
        "root_cause": "CMP 리테이너 링 또는 패드 가장자리 마모로 외곽 연마량이 달라졌다는 가설.",
        "action": "패드·리테이너 링 사용 시간 확인, 교체 후 같은 레시피로 재연마.",
        "result": "교체 후 다음 로트에서 외곽 결함 밀도 감소 여부 확인 예정.",
    },
    {
        "author": "demo_etch", "pattern": "Center", "step": "증착",
        "title": "[예시] Center 불량 - 증착 두께 중앙 편차 의심",
        "symptom": "웨이퍼 중앙부에 결함이 몰린 패턴이 특정 장비 처리분에서 확인됨.",
        "analysis": "중심 링 결함 밀도가 높고 외곽은 낮음. 해당 로트들의 공통 장비를 비교함.",
        "root_cause": "증착 시 가스 분포 또는 샤워헤드 상태로 중앙 두께가 달라졌다는 가설.",
        "action": "샤워헤드 점검, 두께 맵 측정 후 레시피 유량 조정 검토.",
        "result": "",
    },
    {
        "author": "demo_yield", "pattern": "Scratch", "step": "CMP",
        "title": "[예시] Scratch 불량 - 슬러리 응집 입자 의심",
        "symptom": "선 형태 결함이 무작위 방향으로 나타남.",
        "analysis": "특정 영역에 몰리지 않고 선형으로 이어짐. 같은 시간대 CMP 처리분에서 집중.",
        "root_cause": "슬러리 응집 입자나 패드 컨디셔너 이물에 의한 긁힘 가설.",
        "action": "슬러리 필터 교체, 컨디셔너 디스크 점검.",
        "result": "",
    },
    {
        "author": "demo_cmp", "pattern": "Donut", "step": "식각",
        "title": "[예시] Donut 불량 - 식각 플라즈마 분포 의심",
        "symptom": "중심과 가장자리 사이 중간 링에 결함이 모임.",
        "analysis": "중간 반경 링의 결함 밀도만 높고, 중심·외곽은 상대적으로 낮음.",
        "root_cause": "식각 챔버 플라즈마 밀도가 반경 방향으로 고르지 않다는 가설.",
        "action": "챔버 클리닝 주기 확인, 식각률 맵 측정.",
        "result": "",
    },
    {
        "author": "demo_cmp", "pattern": "Edge-Loc", "step": "포토",
        "title": "[예시] Edge-Loc 불량 - 노광 시 가장자리 초점 이상 의심",
        "symptom": "가장자리 한쪽 영역에만 결함이 몰림.",
        "analysis": "외곽 링 중 특정 섹터만 결함 밀도가 높음. 방향이 로트마다 비슷함.",
        "root_cause": "웨이퍼 척 오염이나 평탄도 문제로 가장자리 일부 초점이 맞지 않았다는 가설.",
        "action": "척 클리닝, 가장자리 포커스 측정.",
        "result": "",
    },
    {
        "author": "demo_etch", "pattern": "Loc", "step": "세정",
        "title": "[예시] Loc 불량 - 국부 파티클 의심",
        "symptom": "웨이퍼 안쪽 한 곳에 결함이 뭉쳐 있음.",
        "analysis": "특정 섹터 한 곳만 결함 밀도가 높고, 위치가 웨이퍼마다 다름.",
        "root_cause": "세정 후 남은 국부 파티클 가설.",
        "action": "세정 후 파티클 검사 강화, 린스 조건 확인.",
        "result": "",
    },
    {
        "author": "demo_yield", "pattern": "Random", "step": "기타",
        "title": "[예시] Random 불량 - 환경 파티클 증가 의심",
        "symptom": "웨이퍼 전체에 결함이 흩어져 있음.",
        "analysis": "특정 링·섹터에 몰리지 않음. 같은 기간 여러 로트에서 나타남.",
        "root_cause": "클린룸 환경 또는 이송 중 파티클 증가 가설.",
        "action": "해당 기간 파티클 모니터링 기록 확인.",
        "result": "",
    },
    {
        "author": "demo_yield", "pattern": "Near-full", "step": "기타",
        "title": "[예시] Near-full 불량 - 공정 누락 의심",
        "symptom": "웨이퍼 거의 전체가 불량으로 판정됨.",
        "analysis": "전 영역 결함 밀도가 매우 높음. 같은 로트의 다른 웨이퍼는 정상.",
        "root_cause": "해당 웨이퍼만 공정 단계가 누락되었거나 잘못된 레시피로 처리되었다는 가설.",
        "action": "이력(트래킹) 기록에서 처리 단계 확인.",
        "result": "",
    },
]

COMMENTS = [
    ("[예시] Edge-Ring 불량 - CMP 리테이너 링 마모 의심", "demo_etch", "링 교체 주기 기준이 있나요? 저희도 비슷한 패턴을 봤어요."),
    ("[예시] Edge-Ring 불량 - CMP 리테이너 링 마모 의심", "demo_cmp", "교체 후 결과 나오면 공유 부탁드려요."),
    ("[예시] Scratch 불량 - 슬러리 응집 입자 의심", "demo_cmp", "같은 슬러리 배치를 쓴 다른 장비도 확인해 보면 좋겠습니다."),
    ("[예시] Donut 불량 - 식각 플라즈마 분포 의심", "demo_yield", "CMP 쪽 문제는 아닌지 같이 확인해 볼게요."),
]

LIKES = {
    "[예시] Edge-Ring 불량 - CMP 리테이너 링 마모 의심": ["demo_etch", "demo_cmp"],
    "[예시] Scratch 불량 - 슬러리 응집 입자 의심": ["demo_etch"],
    "[예시] Center 불량 - 증착 두께 중앙 편차 의심": ["demo_cmp"],
}


class Command(BaseCommand):
    help = "시연용 데모 계정·예시 사례를 넣는다 (중복 없이 여러 번 실행 가능)."

    @transaction.atomic
    def handle(self, *args, **options):
        if not Wafer.objects.exists():
            raise CommandError("웨이퍼 데이터가 없습니다. loaddata 를 먼저 실행하세요.")
        User = get_user_model()
        steps = {s.name: s for s in ProcessStep.objects.all()}

        users = {}
        for username, nickname, interest in USERS:
            user, created = User.objects.get_or_create(username=username, defaults={"nickname": nickname})
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
            user.interest_steps.set([steps[n] for n in interest if n in steps])
            users[username] = user

        made = 0
        reports = {}
        for item in REPORTS:
            wafer = Wafer.objects.filter(failure_type=item["pattern"]).order_by("yield_rate", "id").first()
            report, created = CaseReport.objects.get_or_create(
                title=item["title"],
                defaults={
                    "author": users[item["author"]],
                    "wafer": wafer,
                    "failure_type": item["pattern"],
                    "process_step": steps.get(item["step"]),
                    "symptom": NOTE + item["symptom"],
                    "analysis": item["analysis"],
                    "root_cause": item["root_cause"],
                    "action": item["action"],
                    "result": item["result"],
                },
            )
            made += created
            reports[item["title"]] = report

        for title, username, content in COMMENTS:
            Comment.objects.get_or_create(report=reports[title], author=users[username], content=content)
        for title, names in LIKES.items():
            reports[title].like_users.add(*(users[n] for n in names))

        self.stdout.write(self.style.SUCCESS(
            f"데모 계정 {len(users)}개, 예시 사례 {len(reports)}건 (새로 {made}건). 비밀번호: {DEMO_PASSWORD}"
        ))
