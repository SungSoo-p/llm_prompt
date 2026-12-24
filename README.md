# LLM 프롬프트 실습

OpenAI API로 프롬프트 작성, 구조화 출력, 응답 검증, 에러 처리, 인젝션 방어를 단계별로 익히는 실습 프로젝트입니다.
완성한 기능은 Streamlit 웹 화면에서 바로 써 볼 수 있습니다.

## 준비

Python 3.12에서 확인했습니다. 아래 명령은 Windows PowerShell 기준이며, 프로젝트 폴더에서 실행합니다.

```powershell
# 1. 가상 환경 만들고 켜기
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. 패키지 설치
python -m pip install -r requirements.txt

# 3. 설정 파일 만들기 (.env가 이미 있으면 건너뛴다)
Copy-Item .env.example .env
```

`.env`를 열어 `OPENAI_API_KEY`에 본인의 API 키를 넣습니다. `.env`는 공유하거나 커밋하지 않습니다.

| 설정 | 설명 | 기본값 |
| --- | --- | --- |
| `OPENAI_API_KEY` | OpenAI API 키 (필수) | 없음 |
| `MODEL` | 사용할 모델 | `gpt-6-luna` |
| `PRICE_INPUT` | 입력 토큰 100만 개당 가격(달러) | `0.10` |
| `PRICE_OUTPUT` | 출력 토큰 100만 개당 가격(달러) | `0.50` |
| `MAX_CALLS` | 한 번 실행에서 허용할 API 호출 수 | `200` |

`hello_api.py`는 기본값을 쓰지 않으므로 `MODEL`도 `.env`에 있어야 합니다.
모델을 바꾸면 가격도 함께 바꿔야 예상 비용이 맞습니다.

## 웹 앱 실행

```powershell
python -m streamlit run app.py
```

브라우저에서 <http://localhost:8501>이 열립니다. 끝낼 때는 터미널에서 `Ctrl+C`를 누릅니다.

| 탭 | 기능 |
| --- | --- |
| 리뷰 분석 | 리뷰 한 건의 감정, 점수, 키워드, 요약, 재구매 의사를 추출 |
| CSV 일괄 분석 | 여러 리뷰를 분석하고 결과를 CSV로 내려받기 |
| 회의 메모 → 할 일 | 메모에서 할 일, 담당자, 기한을 추출 |

일괄 분석용 CSV는 UTF-8이어야 하고 `review` 열이 필요합니다. 정답이 담긴 `label` 열(긍정/부정/중립)이 있으면 일치율도 보여 줍니다.

> 분석할 때마다 API 요금이 발생합니다. 검증에 실패하면 다시 요청하므로 리뷰 한 건에 최대 3번 호출할 수 있습니다.

## 실습 스크립트

`python 01_system_prompt.py`처럼 하나씩 실행합니다. 실험 결과와 정리는 각 파일 아래쪽 주석에 있습니다.

| 파일 | 내용 |
| --- | --- |
| `hello_api.py` | API 첫 호출 |
| `01_system_prompt.py` | 시스템 프롬프트 3가지 버전 비교 |
| `02_few_shot.py` | Zero-shot과 Few-shot 비교 (API 68번 호출) |
| `03_structured.py` | 자유 텍스트와 구조화 출력 비교 |
| `validate.py` | 주제 4. 응답 검증과 재시도 |
| `05_errors.py` | API 에러 종류별 처리 |
| `06_injection.py` | 프롬프트 인젝션 공격과 방어 |
| `07_batch.py` | 리뷰 50건 분석 후 `output/review_result.xlsx`로 저장 (덮어씀) |
| `08_my_app.py` | 회의 메모에서 할 일 추출 |

`07_batch.py`는 `python 07_batch.py 5`처럼 건수를 붙이면 앞의 5건만 분석합니다.

## 공통 파일

| 파일 | 역할 |
| --- | --- |
| `app.py` | Streamlit 화면 |
| `llm.py` | API 호출, 호출 한도, 비용 계산 |
| `prompts.py` | 리뷰 분석 프롬프트와 버전 |
| `schemas.py` | 리뷰 분석 결과의 형식 |
| `data/reviews.csv` | 정답이 달린 예제 리뷰 50건 |

## 문제 해결

- **`Activate.ps1`을 실행할 수 없다고 나올 때**: `Set-ExecutionPolicy -Scope Process RemoteSigned`를 실행한 뒤 다시 시도합니다. 현재 터미널에만 적용됩니다.
- **`No module named streamlit`**: 가상 환경을 켜고 패키지를 다시 설치합니다.
- **8501 포트가 사용 중일 때**: `python -m streamlit run app.py --server.port 8502`로 실행합니다.
- **`.env`를 고쳤는데 반영되지 않을 때**: 앱을 끄고 다시 실행합니다.
- **호출 한도에 도달했을 때**: 앱을 다시 실행하면 횟수가 0부터 시작합니다. 한도는 `MAX_CALLS`로 바꿉니다.
