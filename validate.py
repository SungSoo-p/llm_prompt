"""주제 4. 응답 검증과 재시도
형식이 맞아도 내용이 틀릴 수 있다. 규칙으로 검사하고, 틀린 이유를 알려주며 다시 요청한다.

흐름: analyze()가 모델 호출 → check()로 검사 → 통과하면 결과 반환, 문제가 있으면 이유를 붙여 다시 호출
"""
from pydantic import ValidationError                # 응답이 스키마와 맞지 않을 때 나는 오류
from llm import ask_structured, print_cost          # API 호출과 비용 출력
from prompts import REVIEW_SYSTEM, review_input     # 프롬프트 문구
from schemas import ReviewAnalysis                  # 응답의 모양

# 감정마다 허용하는 점수 (최저, 최고). prompts.py의 기준과 같아야 한다
SCORE_RANGE = {"부정": (1, 2), "중립": (3, 3), "긍정": (4, 5)}


# 직접 만든 오류. 다른 오류와 구분해 except AnalysisFailed로 따로 처리할 수 있다
class AnalysisFailed(Exception):
    """재시도를 모두 써도 통과하지 못함"""


def check(result, review):
    """문제 목록을 돌려준다. 빈 목록이면 통과

    문제 문장은 다시 요청할 때 모델에게 그대로 보여 주므로, 무엇이 왜 틀렸는지 구체적으로 적는다.
    """
    problems = []
    # 규칙 1. 감정과 점수가 서로 맞는가
    low, high = SCORE_RANGE[result.sentiment]
    if not low <= result.score <= high:
        problems.append(f"감정이 {result.sentiment}이면 score는 {low}~{high}여야 하는데 {result.score}이다")
    # 규칙 2. 키워드가 1~3개인가
    if not 1 <= len(result.keywords) <= 3:
        problems.append(f"keywords는 1~3개여야 하는데 {len(result.keywords)}개다")
    # 규칙 3. 키워드가 리뷰 원문에 있는가. 띄어쓰기 차이는 봐주려고 공백을 없애고 비교한다
    source = review.replace(" ", "")
    for word in result.keywords:
        if not word.strip() or word.replace(" ", "") not in source:
            problems.append(f"키워드 '{word}'가 리뷰 원문에 없다")
    # 규칙 4. 요약이 30자 이내인가 (공백도 센다)
    if len(result.summary) > 30:
        problems.append(f"summary는 30자 이내여야 하는데 {len(result.summary)}자다")
    # 규칙 5. 점수와 재구매 의사가 서로 맞는가 (TODO에서 추가)
    # 가장 낮은 1점인데 다시 산다는 것은 앞뒤가 맞지 않는다. '부정 + 예' 전체를 막으면
    # "별로인데 싸서 또 살 것 같아요"처럼 맞는 답까지 거절하므로 1점일 때만 검사한다.
    # 그래도 예외가 남아 있다. (맨 아래 TODO의 한계 참고)
    if result.score == 1 and result.repurchase == "예":
        problems.append("score가 1인데 repurchase가 '예'다. 리뷰를 다시 읽고 둘 중 틀린 값을 고친다")
    return problems


def analyze(review, max_attempts=3, client=None, verbose=False):
    """리뷰를 분석해 검사를 통과한 결과만 돌려준다. 끝까지 통과하지 못하면 AnalysisFailed를 낸다

    max_attempts: 최대 호출 횟수 (첫 시도 포함)
    client:       시험용 가짜 클라이언트를 넣는 자리. 보통은 비워 둔다
    verbose:      True면 실패한 이유를 화면에 출력한다
    """
    feedback = ""   # 첫 시도에는 알려 줄 문제가 없다
    for attempt in range(1, max_attempts + 1):
        try:
            result = ask_structured(REVIEW_SYSTEM + feedback, review_input(review),
                                    ReviewAnalysis, client)
            # 답변을 거부하면 result가 None이라 check()에 넣을 수 없다
            problems = ["모델이 답변을 거부했다"] if result is None else check(result, review)
        except ValidationError:          # 응답이 중간에 잘려 JSON이 깨진 경우 등
            problems = ["응답이 정해진 형식과 맞지 않는다"]
        if not problems:                 # 문제가 없으면 바로 끝낸다
            return result
        if verbose:
            print(f"{attempt}차 실패: {problems}")
        # 틀린 이유를 시스템 프롬프트 뒤에 붙여 다음 시도에 알려 준다. 매번 새로 써서 직전 문제만 남긴다
        feedback = "\n\n# 직전 응답의 문제 (반드시 고칠 것)\n- " + "\n- ".join(problems)
    # for문이 끝났다는 것은 모든 시도가 실패했다는 뜻이다. 틀린 결과를 돌려주는 대신 오류를 낸다
    raise AnalysisFailed("; ".join(problems))
        

# 이 파일을 직접 실행할 때만 동작한다. 다른 파일에서 import하면 실행되지 않는다
if __name__ == "__main__":
    review = "배송도 빠르고 포장 박스도 안전하게 왔어요"

    print("--- 1) API 없이 검증기부터 시험: 일부러 틀린 응답을 넣는다")
    # 부정인데 5점이고, "환불"은 리뷰에 없는 말이라 규칙 1과 3에 걸린다
    bad = ReviewAnalysis(sentiment="부정", score=5, keywords=["환불"], summary="배송 불만", repurchase="알수없음")
    for p in check(bad, review):
        print("잡아낸 문제:", p)
    # 규칙 5(재구매 의사)에만 걸리는 가짜 응답 (나머지 값은 모두 정상)
    bad2 = ReviewAnalysis(sentiment="부정", score=1, keywords=["포장 박스도 안전하게"], summary="배송과 포장이 안전함", repurchase="예")
    for p in check(bad2, review):
        print("잡아낸 문제:", p)

    print("\n--- 2) 실제 호출 + 재시도")
    print(analyze(review, verbose=True))
    print_cost()

# TODO: 검증 규칙을 1개 추가하고, 그 규칙에 걸리는 가짜 응답으로 시험한다
# 완료: check()에 규칙 5(1점인데 재구매 의사가 "예"면 문제)를 추가했고, 가짜 응답 bad2를 잡아냈다.
# 한계: 맞는 답을 거절할 때가 있다. "최악이에요. 그래도 동네에 이것밖에 안 팔아서 또 사야 해요."는
#       1점에 "예"가 자연스러운데, gpt-6-luna로 20번 실행했을 때 20번 모두 AnalysisFailed가 났다.
