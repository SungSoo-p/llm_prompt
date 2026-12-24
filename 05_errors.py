"""주제 5. 잘못된 키로 에러를 내고 종류별로 처리한다

에러를 처리하지 않으면 프로그램이 멈추고, 사용자는 알아보기 힘든 영어 오류를 보게 된다.
실행: python 05_errors.py
"""
import openai                         # 에러 종류(openai.AuthenticationError 등)를 쓰려고 불러온다
from llm import ask, get_client       # ask: 질문을 보내고 답변을 받는다 / get_client: 키를 바꿔 클라이언트를 만든다


def safe_ask(system, user, client=None):
    """(답변, 사용자에게 보여줄 메시지) 중 하나는 None

    성공하면 (답변, None), 실패하면 (None, 안내 메시지)를 돌려준다.
    받는 쪽 예:  answer, error = safe_ask(...)
    """
    # except는 위에서부터 차례로 확인하고, 처음 맞는 것 하나만 실행된다.
    # 그래서 구체적인 에러를 먼저, 넓은 에러(APIStatusError)를 맨 나중에 쓴다.
    # 네트워크 오류, 429, 5xx는 SDK가 먼저 재시도하고(llm.py의 max_retries), 그래도 안 되면 여기로 온다.
    try:
        return ask(system, user, client), None
    except openai.AuthenticationError:          # 401: API 키가 틀렸거나 없다. 사용자가 고칠 수 없는 문제다
        return None, "서비스 설정에 문제가 있습니다. 관리자에게 문의해 주세요."
    except openai.RateLimitError as e:          # 429: 요청이 너무 많거나 잔액이 부족하다. as e로 에러 내용을 받는다
        if e.code == "insufficient_quota":      # 잔액 부족은 기다려도 풀리지 않는다
            return None, "서비스 이용 한도를 초과했습니다. 관리자에게 문의해 주세요."
        return None, "요청이 많습니다. 잠시 후 다시 시도해 주세요."
    except openai.APITimeoutError:              # APIConnectionError의 하위라서 먼저 쓴다
        return None, "응답이 늦어지고 있습니다. 다시 시도해 주세요."
    except openai.APIConnectionError:           # 서버에 연결하지 못했다 (인터넷 끊김 등)
        return None, "네트워크 연결을 확인해 주세요."
    except openai.APIStatusError as e:          # 나머지 4xx, 5xx
        # 자세한 내용은 개발자만 보게 남기고, 사용자에게는 쉬운 말만 보여 준다
        # request_id는 OpenAI에 문의할 때 어떤 요청인지 알려 주는 번호다
        print(f"[개발자 로그] {e.status_code} request_id={e.request_id}")
        return None, "일시적인 오류가 발생했습니다."


# 이 파일을 직접 실행할 때만 동작한다. 다른 파일에서 import하면 실행되지 않는다
if __name__ == "__main__":
    # 일부러 틀린 키로 만든 클라이언트. 진짜 키는 .env에 그대로 있다
    wrong = get_client(api_key="sk-wrong-key")

    print("--- 1) 처리하지 않으면 어떤 에러가 나는가")
    try:
        ask("인사해", "안녕", wrong)
    except Exception as e:   # 어떤 에러가 나는지 보려고 모든 에러를 받는다
        # 에러 이름과 상태 코드를 출력한다. 상태 코드가 없는 에러면 None이 나온다
        print(type(e).__name__, "/", getattr(e, "status_code", None))

    print("\n--- 2) 처리하면 사용자는 무엇을 보는가")
    # 두 값을 묶은 튜플이라 괄호째 출력된다: (None, 안내 메시지)
    print(safe_ask("인사해", "안녕", wrong))

    print("\n--- 3) 올바른 키")
    # client를 넣지 않으면 .env의 키를 쓴다. 성공이라 (답변, None)이 출력된다
    print(safe_ask("한 문장으로 인사해", "안녕"))

# TODO: 와이파이를 끄고 실행해 어느 except로 들어가는지 확인한다
