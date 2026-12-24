"""응답의 '모양'을 정의한다. 값이 말이 되는지는 validate.py가 검사한다."""
from typing import Literal               # 정해 둔 값 중 하나만 허용하는 타입
from pydantic import BaseModel, Field    # 데이터의 모양을 정의하고 타입을 검사하는 패키지


# 리뷰 1개를 분석한 결과의 모양. 각 줄은 "필드 이름: 타입"이다.
# - 타입과 Literal 값은 반드시 지켜진다.
# - Field의 description은 모델에게 전달되는 설명이다. 문구를 고치면 답변도 달라질 수 있다.
#   "30자 이내"처럼 description에만 적은 조건은 가끔 어기므로 validate.py가 다시 검사한다.
# - 클래스 바로 아래에 """설명"""을 쓰면 그 글도 모델에게 전달되므로, 여기서는 # 주석을 쓴다.
class ReviewAnalysis(BaseModel):
    # 감정: 세 값 중 하나로만 나온다
    sentiment: Literal["긍정", "부정", "중립"]
    # 점수: 글자 "3/5"가 아니라 숫자 3으로 받아 바로 계산할 수 있다
    score: int = Field(description="만족도 1~5 정수. 부정 1~2, 중립 3, 긍정 4~5")
    # 키워드: 글자(str) 여러 개를 담은 리스트
    keywords: list[str] = Field(description="리뷰 원문에 나온 표현 그대로 1~3개")
    # 요약: 자유롭게 쓰는 글이라 실행할 때마다 조금씩 다를 수 있다
    summary: str = Field(description="30자 이내 한 문장 요약")
    # 재구매 의사: "알수없음"이 있어야 언급이 없는 리뷰에서 모델이 억지로 추측하지 않는다
    repurchase: Literal["예", "아니오", "알수없음"] = Field(
        description="재구매 의사. 다시 사겠다는 말이 있으면 예, 다시 안 사겠다는 말이 있으면 아니오, 언급이 없으면 알수없음"
    )
