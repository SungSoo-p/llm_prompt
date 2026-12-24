"""Streamlit 화면: 지금까지 만든 기능을 웹 브라우저에서 쓴다
실행: python -m streamlit run app.py

화면만 여기서 만들고, 분석과 검증은 validate.py와 08_my_app.py의 함수를 그대로 부른다.
"""
import importlib
import os
from pathlib import Path

import openai
import pandas as pd
import streamlit as st

from llm import MAX_CALLS, MODEL, cost_usd, get_client, usage
from prompts import VERSION
from validate import AnalysisFailed, analyze

# 파일 이름이 숫자로 시작하면 import 문을 쓸 수 없어 import_module로 불러온다
my_app = importlib.import_module("08_my_app")
BASE = Path(__file__).parent   # 어느 폴더에서 실행해도 data를 찾을 수 있다


def error_message(e):
    """사용자에게 보여 줄 쉬운 말로 바꾼다. 구체적인 에러를 먼저 확인한다"""
    if isinstance(e, AnalysisFailed):
        return f"검증을 통과한 결과를 만들지 못했습니다. ({e})"
    if isinstance(e, (openai.AuthenticationError, openai.PermissionDeniedError)):
        return "API 키를 확인해 주세요."
    if isinstance(e, openai.RateLimitError):
        if e.code == "insufficient_quota":
            return "API 이용 한도를 초과했습니다. 잔액을 확인해 주세요."
        return "요청이 많습니다. 잠시 후 다시 시도해 주세요."
    if isinstance(e, openai.APIConnectionError):   # 시간 초과도 여기에 포함된다
        return "AI 서비스에 연결하지 못했습니다. 네트워크를 확인해 주세요."
    return "일시적인 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."


# llm.py는 한도를 넘으면 SystemExit을 낸다. 그때 화면에 보여 줄 문구다
LIMIT_TEXT = f"호출 한도 {MAX_CALLS}회에 도달했습니다. 앱을 껐다가 다시 실행해 주세요."


def review_tab():
    with st.form("review_form"):
        review = st.text_area("리뷰", "음질은 정말 좋은데 배터리가 반나절도 못 가요. 출퇴근용으로는 애매합니다.")
        submitted = st.form_submit_button("분석하기", type="primary")
    if not submitted:
        return
    if not review.strip():
        st.warning("리뷰를 입력해 주세요.")
        return
    try:
        with st.spinner("분석하는 중..."):
            r = analyze(review)
    except (AnalysisFailed, openai.APIError) as e:
        st.error(error_message(e))
        return
    except SystemExit:
        st.error(LIMIT_TEXT)
        return
    for col, (name, value) in zip(st.columns(3), [
            ("감정", r.sentiment), ("점수", f"{r.score} / 5"), ("재구매 의사", r.repurchase)]):
        col.metric(name, value)
    st.write("**요약**", r.summary)
    st.write("**키워드**", ", ".join(r.keywords))


def analyze_rows(df):
    """리뷰를 한 건씩 분석해 결과 표를 돌려준다. 한 건이 실패해도 계속한다"""
    client, rows = get_client(), []
    bar = st.progress(0.0, "분석 준비 중...")
    for i, row in enumerate(df.to_dict("records"), 1):
        out = dict(row)
        try:
            r = analyze(str(row["review"]), client=client)
            out |= {"감정": r.sentiment, "점수": r.score, "키워드": ", ".join(r.keywords),
                    "요약": r.summary, "재구매": r.repurchase, "상태": "성공"}
        except (openai.AuthenticationError, openai.PermissionDeniedError) as e:
            st.error(error_message(e))   # 다음 건도 모두 실패하므로 멈춘다
            break
        except SystemExit:
            st.error(LIMIT_TEXT + " 여기까지의 결과만 보여 줍니다.")
            break
        except (AnalysisFailed, openai.APIError) as e:
            out["상태"] = f"실패: {error_message(e)}"
        rows.append(out)
        bar.progress(i / len(df), f"{i} / {len(df)}건")
    bar.empty()
    return pd.DataFrame(rows)


def batch_tab():
    st.caption("review 열이 있는 CSV를 올립니다. 올리지 않으면 data/reviews.csv를 씁니다. "
               "label 열이 있으면 정답 일치율도 계산합니다.")
    file = st.file_uploader("CSV 파일", type="csv")
    try:
        df = pd.read_csv(file or BASE / "data/reviews.csv")
    except (ValueError, OSError):   # 인코딩 오류, 빈 파일, 잘못된 CSV
        st.error("CSV를 읽지 못했습니다. UTF-8로 저장한 CSV인지 확인해 주세요.")
        return
    if "review" not in df.columns:
        st.error("CSV에 review 열이 없습니다.")
        return
    df = df.dropna(subset=["review"])
    if df.empty:
        st.warning("분석할 리뷰가 없습니다.")
        return
    count = st.number_input("앞에서부터 분석할 건수", 1, len(df), min(5, len(df)))
    if st.button("일괄 분석", type="primary"):
        # 다운로드 버튼을 눌러도 화면이 다시 실행되므로 결과를 session_state에 남긴다
        st.session_state["batch"] = analyze_rows(df.head(count))
    result = st.session_state.get("batch")
    if result is None or result.empty:
        return
    ok = result[result["상태"] == "성공"]
    cols = st.columns(3)
    cols[0].metric("성공", f"{len(ok)} / {len(result)}건")
    if not ok.empty:
        cols[1].metric("평균 점수", f"{ok['점수'].mean():.1f}")
        if "label" in ok.columns:
            cols[2].metric("정답 일치율", f"{(ok['감정'] == ok['label']).mean():.0%}")
    st.dataframe(result, hide_index=True)
    # utf-8-sig: 엑셀에서 열어도 한글이 깨지지 않는다
    st.download_button("결과 CSV 내려받기", result.to_csv(index=False).encode("utf-8-sig"),
                       "review_result.csv", "text/csv")


def memo_tab():
    with st.form("memo_form"):
        text = st.text_area("회의 메모", "민수는 금요일까지 시안 제출. 결제 오류는 누가 볼지 다음에 정하기로 함.")
        submitted = st.form_submit_button("할 일 뽑기", type="primary")
    if not submitted:
        return
    if not text.strip():
        st.warning("회의 메모를 입력해 주세요.")
        return
    try:
        with st.spinner("할 일을 찾는 중..."):
            result, error = my_app.run(text)
    except SystemExit:
        st.error(LIMIT_TEXT)
        return
    if error:
        st.error(error)
    elif not result.tasks:
        st.info("메모에서 할 일을 찾지 못했습니다.")
    else:
        st.table(pd.DataFrame([{"할 일": t.title, "담당자": t.owner or "미정", "기한": t.due or "미정"}
                               for t in result.tasks]))


st.set_page_config(page_title="LLM 프롬프트 실습", page_icon="📝")
st.title("LLM 프롬프트 실습")

if not os.getenv("OPENAI_API_KEY"):
    st.error(".env 파일에 OPENAI_API_KEY를 적은 뒤 앱을 다시 실행해 주세요. (.env.example 참고)")
    st.stop()
if usage["calls"] >= MAX_CALLS:
    st.error(LIMIT_TEXT)

for tab, draw in zip(st.tabs(["리뷰 분석", "CSV 일괄 분석", "회의 메모 → 할 일"]),
                     [review_tab, batch_tab, memo_tab]):
    with tab:
        draw()

# 호출이 끝난 뒤의 값을 보여 주려고 맨 마지막에 그린다
with st.sidebar:
    st.write("**모델**", MODEL)
    st.write("**리뷰 프롬프트 버전**", VERSION)
    st.metric("API 호출", f"{usage['calls']} / {MAX_CALLS}회")
    st.metric("예상 비용", f"${cost_usd():.6f}")
    st.caption("앱을 켠 뒤의 누적값입니다. 접속한 모든 사람의 사용량이 합산됩니다.")
