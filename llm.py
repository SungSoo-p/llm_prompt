"""공통 모듈: API 호출은 전부 이 파일을 거친다. 모델이나 회사를 바꿀 때 여기만 고친다.

다른 파일에서 이렇게 불러와 쓴다:  from llm import ask, ask_structured, print_cost
"""
import os                       # 환경 변수를 읽는 파이썬 기본 모듈
from dotenv import load_dotenv  # .env 파일을 읽어 주는 패키지
from openai import OpenAI       # OpenAI 공식 패키지

# --- 설정: .env에 값이 있으면 그 값을, 없으면 쉼표 뒤의 기본값을 쓴다
load_dotenv()
MODEL = os.getenv("MODEL", "gpt-6-luna")
# 토큰 100만 개당 가격(달러). 환경 변수는 글자로 읽히므로 float()로 숫자로 바꾼다
PRICE_INPUT = float(os.getenv("PRICE_INPUT", "0.10"))
PRICE_OUTPUT = float(os.getenv("PRICE_OUTPUT", "0.50"))

MAX_CALLS = int(os.getenv("MAX_CALLS", "200"))   # 한 번 실행에서 허용할 호출 수 (공용 키 보호)

usage = {"calls": 0, "input": 0, "output": 0}   # 누적 사용량


def get_client(api_key=None):
    """OpenAI 서버와 통신할 클라이언트를 만든다. api_key가 None이면 환경 변수 OPENAI_API_KEY를 쓴다"""
    # timeout: 한 번 요청에 30초 넘게 답이 없으면 기다리지 않는다
    # max_retries: 네트워크 오류, 429, 5xx는 SDK가 알아서 재시도한다
    return OpenAI(api_key=api_key, timeout=30, max_retries=5)


# 이름 앞의 밑줄(_)은 이 파일 안에서만 쓰는 함수라는 표시다
def _check_limit():
    """호출하기 전에 한도를 넘었는지 확인하고, 넘었으면 프로그램을 끝낸다"""
    if usage["calls"] >= MAX_CALLS:
        raise SystemExit(f"호출 {MAX_CALLS}회를 넘어 멈춥니다. 무한 반복이 없는지 확인하세요.")


def _record(response):
    """응답을 받은 뒤 호출 수와 토큰 수를 usage에 더한다. 응답을 받다가 오류가 난 호출은 세지 않는다"""
    usage["calls"] += 1
    if response.usage:
        usage["input"] += response.usage.input_tokens
        usage["output"] += response.usage.output_tokens


def ask(system, user, client=None):
    """질문을 보내고 답변을 글자(str)로 받는다

    system: 모델의 역할과 규칙 (시스템 프롬프트)
    user:   이번에 보낼 질문이나 데이터
    client: 보통은 비워 둔다. 시험할 때 가짜 클라이언트를 넣을 수 있다
    """
    _check_limit()
    # client를 받았으면 그것을 쓰고, 없으면 새로 만든다
    response = (client or get_client()).responses.create(
        model=MODEL,
        instructions=system,
        input=user,
        reasoning={"effort": "none"},   # 단순 작업이라 추론을 끈다 (속도, 비용)
        max_output_tokens=800,          # 답변 길이 상한. 넘으면 답변이 중간에 잘린다
    )
    _record(response)
    return response.output_text.strip()   # strip(): 앞뒤 공백과 줄바꿈을 없앤다


def ask_structured(system, user, schema, client=None):
    """답변을 정해진 모양의 Pydantic 객체로 받는다. 모델이 답변을 거부하면 None

    schema: 받고 싶은 모양을 정의한 클래스 (예: schemas.py의 ReviewAnalysis)
    """
    _check_limit()
    # ask()는 create, 여기는 parse를 쓴다. parse는 답변을 schema 객체로 바꿔 준다
    response = (client or get_client()).responses.parse(
        model=MODEL,
        instructions=system,
        input=user,
        text_format=schema,             # 이 모양에 맞춰 답하게 한다
        reasoning={"effort": "none"},
        max_output_tokens=800,
    )
    _record(response)
    return response.output_parsed


def cost_usd():
    """지금까지 쓴 비용(달러)을 어림한다. 캐시 할인을 빼고 계산하므로 실제 청구액보다 조금 높을 수 있다"""
    # 가격이 100만 토큰 기준이라 마지막에 1,000,000으로 나눈다 (_는 자릿수 구분용)
    return (usage["input"] * PRICE_INPUT + usage["output"] * PRICE_OUTPUT) / 1_000_000


def print_cost():
    """누적 사용량과 비용을 출력한다. 스크립트 맨 끝에서 한 번 부른다"""
    # :, 는 천 단위 쉼표, :.6f 는 소수점 아래 6자리까지 보여 달라는 뜻이다
    print(f"\n[사용량] 호출 {usage['calls']}회, 입력 {usage['input']:,} / "
          f"출력 {usage['output']:,} 토큰, 약 ${cost_usd():.6f}")
