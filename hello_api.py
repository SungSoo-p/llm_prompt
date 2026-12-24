"""OpenAI Responses API를 처음 호출해 보는 예제

실행 전 준비
1. 패키지 설치:  pip install openai python-dotenv
2. .env.example 파일을 복사해 이름을 .env로 바꾸고, 내 API 키를 넣는다
3. 실행:         python hello_api.py
"""
import os                       # 환경 변수를 읽는 파이썬 기본 모듈

from dotenv import load_dotenv  # .env 파일을 읽어 주는 패키지 (python-dotenv)
from openai import OpenAI       # OpenAI 공식 패키지

# 1. .env 파일의 내용을 환경 변수로 불러온다.
#    API 키를 코드에 직접 쓰면 코드를 공유할 때 키도 함께 유출되므로 따로 보관한다.
load_dotenv()

# 2. 환경 변수에서 값을 꺼낸다. 값이 없으면 None이 된다.
api_key = os.getenv("OPENAI_API_KEY")
model = os.getenv("MODEL")

# 3. 값이 비어 있으면 무엇을 고쳐야 하는지 알려 주고 프로그램을 끝낸다.
if not api_key or not model:
    # SystemExit: 긴 오류 화면 없이 안내 문구만 보여 주고 끝낸다
    raise SystemExit(".env 파일에 OPENAI_API_KEY와 MODEL을 적어 주세요. (.env.example 참고)")

# 4. OpenAI 서버와 통신할 클라이언트를 만든다.
client = OpenAI(api_key=api_key)

# 5. 모델에게 요청을 보낸다. 답변이 올 때까지 몇 초 걸릴 수 있다.
#    호출할 때마다 사용한 토큰만큼 요금이 나온다.
response = client.responses.create(
    model=model,                                       # 사용할 모델 이름
    instructions="너는 친절한 파이썬 선생님이다.",     # 모델의 역할과 말투 (시스템 프롬프트)
    input="API가 무엇인지 초보자에게 한 문장으로 설명해줘.",  # 모델에게 보낼 질문
)

# 6. 응답에는 여러 정보가 들어 있다. 답변 글자만 필요하면 output_text를 쓴다.
print("답변:", response.output_text)

# 7. 토큰은 모델이 글을 처리하는 단위다. 요금도 토큰 수로 계산된다.
print("입력 토큰:", response.usage.input_tokens)
print("출력 토큰:", response.usage.output_tokens)
