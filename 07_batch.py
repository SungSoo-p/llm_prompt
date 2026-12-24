"""주제 7. 미니 프로젝트: 리뷰 CSV 50건 -> 분석 결과 엑셀 + 총비용
시험 실행: python 07_batch.py 5   (앞의 5건만)
전체 실행: python 07_batch.py     (50건 모두)

흐름: CSV 읽기 → 리뷰를 한 건씩 분석 → 결과를 표로 정리 → 엑셀로 저장
"""
import sys                     # 실행할 때 뒤에 붙인 값(5)을 읽고, 프로그램을 끝낼 때 쓴다
from pathlib import Path       # 파일 경로를 다룬다
import openai                  # 에러 종류를 쓰려고 불러온다
import pandas as pd            # 표(DataFrame)를 다루는 패키지. 엑셀 저장에는 openpyxl도 필요하다
from llm import MODEL, cost_usd, get_client, print_cost, usage
from prompts import VERSION
from validate import AnalysisFailed, analyze

# --- 1) 준비: 리뷰 파일을 읽는다
# 이 파일이 있는 폴더. 어느 폴더에서 실행해도 data와 output을 찾을 수 있다
BASE = Path(__file__).parent
# sys.argv는 실행할 때 쓴 단어들의 목록이다. "07_batch.py 5"면 [1]이 "5"다. 숫자가 없으면 None(전체)
limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
# head(limit): 앞에서 limit건만 남긴다
df = pd.read_csv(BASE / "data/reviews.csv").head(limit) if limit else pd.read_csv(BASE / "data/reviews.csv")
client = get_client()   # 한 번만 만들어 모든 리뷰에 함께 쓴다
rows = []               # 리뷰 한 건의 결과(딕셔너리)를 차례로 모은다

# --- 2) 리뷰를 한 건씩 분석한다
# itertuples()는 표를 한 줄씩 꺼내고, enumerate(..., 1)은 1부터 번호를 붙인다. row.review처럼 열 이름으로 값을 읽는다
for i, row in enumerate(df.itertuples(), 1):
    out = {"id": row.id, "상품": row.product, "리뷰": row.review, "정답": row.label}
    try:
        # 분석과 검사, 재시도는 validate.py가 한다
        r = analyze(row.review, client=client)
        # |= 는 딕셔너리에 항목을 더한다. "일치"는 사람이 정한 정답과 모델의 감정이 같은지다
        out |= {"감정": r.sentiment, "점수": r.score, "키워드": ", ".join(r.keywords),
                "요약": r.summary, "일치": "O" if r.sentiment == row.label else "X", "상태": "성공"}
    # 키 문제는 아래 openai.APIError에도 포함되므로 먼저 써야 따로 처리된다
    except (openai.AuthenticationError, openai.PermissionDeniedError):
        sys.exit("API 키를 확인하세요. 다음 건도 모두 실패하므로 멈춥니다.")
    except (AnalysisFailed, openai.APIError) as e:   # 한 건이 실패해도 계속 간다
        out |= {"상태": f"실패: {e}"}
    rows.append(out)
    print(f"[{i}/{len(df)}] {out['상태'][:40]}")

# --- 3) 결과를 표 3개로 정리한다
# 표 1: 분석결과. reindex로 열 순서를 정한다. 실패한 건은 감정, 점수 등이 빈칸이 된다
result = pd.DataFrame(rows).reindex(
    columns=["id", "상품", "리뷰", "정답", "감정", "점수", "키워드", "요약", "일치", "상태"])
# 성공한 줄만 골라 일치율과 평균을 계산한다
ok = result[result["상태"] == "성공"]
if ok.empty:
    sys.exit("성공한 건이 없습니다. 위의 실패 내용을 확인하세요.")

# O면 True(1), 아니면 False(0)이므로 평균이 곧 일치율이다. 실패한 건은 빠져 있으니 "성공" 건수도 함께 본다
accuracy = (ok["일치"] == "O").mean()
# 표 2: 상품별요약. 상품이 같은 줄끼리 묶어 건수, 평균 점수, 부정 건수를 구한다
summary = ok.groupby("상품").agg(건수=("id", "count"), 평균점수=("점수", "mean"),
                               부정건수=("감정", lambda s: (s == "부정").sum())).reset_index()
# 표 3: 비용. 나중에 비교할 수 있게 모델과 프롬프트 버전도 함께 남긴다
# {accuracy:.0%}는 0.98을 "98%"로 보여 준다
cost = pd.DataFrame([
    ("모델", MODEL), ("프롬프트 버전", VERSION), ("전체 건수", len(result)), ("성공", len(ok)),
    ("정답 일치율", f"{accuracy:.0%}"), ("API 호출 수(재시도 포함)", usage["calls"]),
    ("입력 토큰", usage["input"]), ("출력 토큰", usage["output"]),
    ("총비용(USD)", round(cost_usd(), 6)), ("1건당 비용(USD)", round(cost_usd() / len(result), 8)),
], columns=["항목", "값"])

# --- 4) 엑셀 파일 하나에 시트 3개로 저장한다
# 같은 이름의 파일은 덮어쓴다. 엑셀에서 열어 둔 채 실행하면 저장 오류가 나니 먼저 닫는다
path = BASE / "output/review_result.xlsx"
path.parent.mkdir(exist_ok=True)   # output 폴더가 없으면 만든다. 이미 있으면 그대로 둔다
with pd.ExcelWriter(path, engine="openpyxl") as writer:
    for name, table in [("분석결과", result), ("상품별요약", summary), ("비용", cost)]:
        table.to_excel(writer, sheet_name=name, index=False)
        sheet = writer.sheets[name]
        sheet.freeze_panes = "A2"   # 아래로 내려도 첫 줄(제목)이 계속 보인다
        # 열 너비를 가장 긴 내용에 맞춘다. 한글은 폭이 넓어 1.8을 곱하고, 최대 60으로 제한한다
        for col in sheet.columns:
            width = max(len(str(c.value or "")) for c in col)
            sheet.column_dimensions[col[0].column_letter].width = min(width * 1.8 + 2, 60)

print(f"\n정답 일치율 {accuracy:.0%} ({len(ok)}건 기준), 저장: {path.name}")
print_cost()

# ===== 여기부터는 실습 과제와 실험 기록이다 (실행에는 영향이 없다) =====
#
# TODO: '일치'가 X인 리뷰만 골라 원인을 분류하고, prompts.py를 v2로 고쳐 일치율을 비교한다
# 결과: 같은 리뷰 50건을 prompts.py v1과 v2로 3번씩 실행했다. (gpt-6-luna)
# | 버전 | 정답 일치율          | 틀린 리뷰         | 입력 토큰 (재시도 없을 때) | 1번 실행 비용 (평균) |
# | v1   | 3번 모두 98% (49건)  | 46번 (3번 모두)   | 31,594                     | 약 $0.0047           |
# | v2   | 3번 모두 100% (50건) | 없음              | 36,444                     | 약 $0.0051           |
#   - v1이 틀린 리뷰: 46번 "음질은 좋은데 귀가 아파서 오래 못 써요" (정답 중립, 예측 부정)
#   - 원인: 장단점이 섞인 리뷰에서 단점(귀가 아파서 오래 못 쓴다)을 더 크게 본 것으로 보인다.
#     프롬프트에는 "비슷하게 섞이면 중립"이라고만 되어 있어, 어느 쪽이 더 큰지는 사람도 다르게 볼 수 있다.
#   - v2는 이 리뷰를 맞히려고 고친 것이 아니라 "반어법이다"라고 주장하는 공격을 막으려고 고친 것이다. (06_injection.py의 [개선])
#     왜 이 리뷰까지 맞게 됐는지는 확인하지 못했다. 차이가 50건 중 1건뿐이라 v2가 더 정확하다고 단정하기도 어렵다.
#   - v2는 문장이 늘어 입력 토큰이 약 15%, 비용이 약 10% 더 든다.
#   - 한계: "배송이 3주나 걸렸어요. 제품은 아직 안 써봤어요"처럼 안 써봤고 배송에만 불만인 리뷰는 이 50건에 없다.
#     02_few_shot.py에서는 중립으로 정했지만 v2는 부정으로 답한다. 100%라도 모든 리뷰를 맞힌다는 뜻은 아니다.
